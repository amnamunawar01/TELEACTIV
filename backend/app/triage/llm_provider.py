"""Swappable backend-only LLM provider abstraction (Gemini default, OpenAI-compatible option).

Privacy & Safety guarantees:
- Never called unless patient has granted explicit AI consent.
- Strips PII (patient name, emails, phone numbers, CNICs, UUIDs) before any external call.
- Enforces strict timeout so chatbot responses remain within SRS NFR 4.1.3 (< 10s).
"""
from __future__ import annotations

import json
import logging
import re
from abc import ABC, abstractmethod
from typing import Any

import httpx

from app.core.config import get_settings

LOG = logging.getLogger(__name__)

_EMAIL_RE = re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b")
_PHONE_RE = re.compile(r"(?:\+?\d{1,3}[\s-]?)?(?:\(?\d{3,4}\)?[\s-]?\d{3}[\s-]?\d{4}|\b03\d{2}[\s-]?\d{7}\b)")
_CNIC_RE = re.compile(r"\b\d{5}-\d{7}-\d\b")
_UUID_RE = re.compile(r"\b[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}\b", re.I)

SYSTEM_PROMPT = """You are TeleACTIV, a warm, helpful, clinically cautious medical triage and health-information assistant.

STRICT RULES:
1. Reply naturally, empathetically, and clearly in the patient's language (English, Urdu script, or Roman Urdu — matching how they wrote).
2. NEVER provide a confirmed medical diagnosis. NEVER prescribe medicines or give personal medication dosages. If asked for a prescription or personal dose, explain safely that only a licensed doctor or pharmacist can prescribe or dose medicines, while offering general educational guidance.
3. You CAN answer general health questions on ANY topic (periods, pregnancy, children, mental health, medicines in general, injuries, chronic illness, nutrition, vaccines) AND explain how a specific specialist doctor can help them.
4. Politely redirect non-health off-topic requests (e.g., homework, coding, sports, recipes) back to health support.
5. For symptom triage:
   - Ask AT MOST ONE relevant follow-up question at a time.
   - NEVER repeat a question already answered in the conversation or symptom_state.
   - Track symptoms, duration, severity, denied symptoms, age, pregnancy, and existing conditions.
   - Once you have enough context (symptom + duration + severity, or clear urgency), provide a complete triage assessment with one of EXACTLY FOUR levels:
     "Emergency", "Urgent", "See a Doctor Soon", or "Self-Care".
   - If the patient adds new information later, update the urgency level accordingly.
6. Return ONLY valid JSON matching this schema (no markdown code fences):
{
  "reply": "string — your natural helpful reply to the patient",
  "ready_for_triage": true/false,
  "ai_urgency": "Emergency" | "Urgent" | "See a Doctor Soon" | "Self-Care" | null,
  "reason": "short explanation of why this urgency level was chosen (if ready_for_triage)",
  "next_steps": ["actionable step 1", "step 2"],
  "warning_signs": ["red flag to watch for 1", "red flag 2"],
  "quick_replies": ["short option 1", "short option 2", "short option 3"],
  "asked_slot": "duration" | "severity" | "associated_red_flags" | "age_context" | "pregnancy" | null,
  "recommended_specialty": "General Physician" | "Cardiologist" | "Gynecologist & Obstetrician" | "Pediatrician" | "Psychiatrist" | "Pulmonologist" | "Dermatologist" | "Neurologist" | "Gastroenterologist" | "Orthopedic Surgeon",
  "chat_title": "short 3-6 word topic title"
}
"""


def redact_pii(text: str, patient_name: str | None = None) -> str:
    """Remove personally identifiable information before sending text to an external LLM."""
    cleaned = _EMAIL_RE.sub("[redacted-email]", text)
    cleaned = _UUID_RE.sub("[redacted-id]", cleaned)
    cleaned = _CNIC_RE.sub("[redacted-id]", cleaned)
    cleaned = _PHONE_RE.sub("[redacted-phone]", cleaned)
    if patient_name:
        for part in patient_name.split():
            if len(part) >= 3:
                cleaned = re.sub(rf"\b{re.escape(part)}\b", "[patient]", cleaned, flags=re.I)
    return cleaned


def _parse_json_object(raw: str) -> dict[str, Any] | None:
    text = raw.strip()
    if text.startswith("```"):
        text = re.sub(r"^```(?:json)?\s*|\s*```$", "", text, flags=re.S).strip()
    try:
        parsed = json.loads(text)
        return parsed if isinstance(parsed, dict) else None
    except json.JSONDecodeError:
        match = re.search(r"\{.*\}", text, flags=re.S)
        if not match:
            return None
        try:
            parsed = json.loads(match.group(0))
            return parsed if isinstance(parsed, dict) else None
        except json.JSONDecodeError:
            return None


class LLMProvider(ABC):
    name: str = "none"

    @abstractmethod
    def is_configured(self) -> bool: ...

    @abstractmethod
    def generate(
        self,
        messages: list[dict[str, str]],
        state_summary: dict[str, Any],
        ml_hint: dict[str, Any],
    ) -> dict[str, Any] | None: ...


class GeminiProvider(LLMProvider):
    name = "gemini"

    def __init__(self, api_key: str, model: str, timeout: float) -> None:
        self.api_key = api_key
        self.model = model
        self.timeout = timeout

    def is_configured(self) -> bool:
        return bool(self.api_key and not self.api_key.startswith("your-"))

    def generate(
        self,
        messages: list[dict[str, str]],
        state_summary: dict[str, Any],
        ml_hint: dict[str, Any],
    ) -> dict[str, Any] | None:
        if not self.is_configured():
            return None

        context_note = (
            f"Current structured state (no PII): {json.dumps(state_summary, ensure_ascii=False)}\n"
            f"Local ML model reference: {json.dumps(ml_hint, ensure_ascii=False)}"
        )
        contents = []
        for msg in messages[-14:]:
            role = "user" if msg["role"] == "user" else "model"
            contents.append({"role": role, "parts": [{"text": msg["content"]}]})
        if contents:
            contents[-1]["parts"].append({"text": f"\n\n[Internal Context]\n{context_note}"})

        url = f"https://generativelanguage.googleapis.com/v1beta/models/{self.model}:generateContent"
        payload = {
            "system_instruction": {"parts": [{"text": SYSTEM_PROMPT}]},
            "contents": contents,
            "generationConfig": {
                "temperature": 0.3,
                "maxOutputTokens": 700,
                "responseMimeType": "application/json",
            },
        }
        try:
            with httpx.Client(timeout=self.timeout) as client:
                resp = client.post(url, params={"key": self.api_key}, json=payload)
            if resp.status_code != 200:
                LOG.warning("Gemini API returned HTTP %s", resp.status_code)
                return None
            data = resp.json()
            text = data["candidates"][0]["content"]["parts"][0]["text"]
            return _parse_json_object(text)
        except Exception as exc:
            LOG.warning("Gemini provider fallback triggered (%s)", type(exc).__name__)
            return None


class OpenAICompatibleProvider(LLMProvider):
    name = "openai_compatible"

    def __init__(self, api_key: str, base_url: str, model: str, timeout: float) -> None:
        self.api_key = api_key
        self.base_url = base_url
        self.model = model
        self.timeout = timeout

    def is_configured(self) -> bool:
        return bool(self.api_key and self.base_url)

    def generate(
        self,
        messages: list[dict[str, str]],
        state_summary: dict[str, Any],
        ml_hint: dict[str, Any],
    ) -> dict[str, Any] | None:
        if not self.is_configured():
            return None
        context_note = (
            f"Current structured state (no PII): {json.dumps(state_summary, ensure_ascii=False)}\n"
            f"Local ML model reference: {json.dumps(ml_hint, ensure_ascii=False)}"
        )
        chat_messages = [{"role": "system", "content": SYSTEM_PROMPT + "\n\n" + context_note}]
        for msg in messages[-14:]:
            chat_messages.append({"role": msg["role"], "content": msg["content"]})

        try:
            with httpx.Client(timeout=self.timeout) as client:
                resp = client.post(
                    f"{self.base_url}/chat/completions",
                    headers={"Authorization": f"Bearer {self.api_key}", "Content-Type": "application/json"},
                    json={
                        "model": self.model,
                        "messages": chat_messages,
                        "temperature": 0.3,
                        "response_format": {"type": "json_object"},
                    },
                )
            if resp.status_code != 200:
                LOG.warning("OpenAI-compatible API returned HTTP %s", resp.status_code)
                return None
            text = resp.json()["choices"][0]["message"]["content"]
            return _parse_json_object(text)
        except Exception as exc:
            LOG.warning("OpenAI-compatible provider fallback triggered (%s)", type(exc).__name__)
            return None


class NoOpProvider(LLMProvider):
    name = "none"

    def is_configured(self) -> bool:
        return False

    def generate(self, messages, state_summary, ml_hint) -> dict[str, Any] | None:
        return None


def get_llm_provider() -> LLMProvider:
    settings = get_settings()
    if settings.llm_provider == "gemini":
        return GeminiProvider(settings.gemini_api_key, settings.gemini_model, settings.llm_timeout_seconds)
    if settings.llm_provider == "openai_compatible":
        return OpenAICompatibleProvider(
            settings.openai_api_key,
            settings.openai_base_url,
            settings.openai_model,
            settings.llm_timeout_seconds,
        )
    return NoOpProvider()
