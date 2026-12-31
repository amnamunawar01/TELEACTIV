"""Doctor recommendation & transparent ranking engine.

Matches a patient's symptoms, recommended specialty, urgency, and language against
approved doctors in the database and explains why each doctor was matched.
"""
from __future__ import annotations

from typing import Any

# Symptom / topic -> primary & secondary specialties
SPECIALTY_KEYWORDS: list[tuple[tuple[str, ...], str, list[str]]] = [
    (
        (
            "chest", "heart", "palpitation", "blood pressure", "hypertension", "bp",
            "dil", "seena", "سینہ", "دل", "دھڑکن",
        ),
        "Cardiologist",
        ["General Physician"],
    ),
    (
        (
            "period", "menstru", "pregnan", "bleeding during pregnancy", "pcos", "cramp",
            "miscarriage", "gynae", "ovary", "mahwari", "hamal", "حمل", "ماہواری",
        ),
        "Gynecologist & Obstetrician",
        ["General Physician"],
    ),
    (
        (
            "baby", "infant", "child", "toddler", "newborn", "son", "daughter",
            "bacha", "bachi", "beta", "beti", "بچہ", "بچی",
        ),
        "Pediatrician",
        ["General Physician"],
    ),
    (
        (
            "anxiety", "depress", "panic", "stress", "insomnia", "sleep", "mental",
            "suicide", "self-harm", "hopeless", "udaas", "ghabrahat", "pareshan",
            "ذہنی", "ڈپریشن", "گھبراہٹ", "اداسی",
        ),
        "Psychiatrist",
        ["General Physician"],
    ),
    (
        (
            "asthma", "wheez", "shortness of breath", "breath", "bronchitis",
            "persistent cough", "saans", "khansi", "سانس", "دمہ", "کھانسی",
        ),
        "Pulmonologist",
        ["General Physician"],
    ),
    (
        (
            "rash", "itch", "acne", "eczema", "skin", "hives", "fungal", "allergy",
            "kharish", "daane", "جلد", "خارش",
        ),
        "Dermatologist",
        ["General Physician"],
    ),
    (
        (
            "migraine", "vertigo", "dizziness", "numbness", "seizure", "tremor",
            "severe headache", "nerve", "chakkar", "چکر", "دماغ",
        ),
        "Neurologist",
        ["General Physician"],
    ),
    (
        (
            "stomach", "abdom", "vomit", "diarrhea", "diarrhoea", "acidity", "reflux",
            "ulcer", "constipation", "nausea", "pait", "ulti", "معدہ", "پیٹ", "الٹی",
        ),
        "Gastroenterologist",
        ["General Physician"],
    ),
    (
        (
            "joint", "knee", "back pain", "sprain", "fracture", "bone", "shoulder",
            "neck pain", "arthritis", "kamar", "ghutna", "کمر", "جوڑ", "ہڈی",
        ),
        "Orthopedic Surgeon",
        ["General Physician"],
    ),
]


def infer_specialty(
    symptoms: list[str],
    free_text: str = "",
    age: int | None = None,
    pregnant: bool | None = None,
) -> tuple[str, list[str]]:
    """Return ``(primary_specialty, secondary_specialties)``."""
    if pregnant:
        return "Gynecologist & Obstetrician", ["General Physician"]
    if age is not None and age < 15:
        return "Pediatrician", ["General Physician"]

    combined = (" ".join(symptoms) + " " + free_text).lower()
    for keywords, primary, secondary in SPECIALTY_KEYWORDS:
        if any(kw in combined for kw in keywords):
            return primary, secondary
    return "General Physician", []


def rank_doctors(
    doctors: list[dict[str, Any]],
    *,
    primary_specialty: str,
    secondary_specialties: list[str] | None = None,
    patient_language: str = "en",
    symptoms: list[str] | None = None,
) -> list[dict[str, Any]]:
    """Score and sort approved doctors, tagging the top available match as ``is_best_match``."""
    secondary = set(secondary_specialties or [])
    lang_label = "Urdu" if patient_language in {"ur", "roman_ur"} else "English"
    symptom_words = {s.lower() for s in (symptoms or [])}

    ranked: list[dict[str, Any]] = []
    for doc in doctors:
        score = 0.0
        reasons: list[str] = []

        spec = doc["specialization"]
        sub_specs = [s.lower() for s in (doc.get("sub_specialties") or [])]

        if spec.lower() == primary_specialty.lower():
            score += 55
            reasons.append(f"Specializes in {spec}, matching your reported concern")
        elif spec in secondary:
            score += 32
            reasons.append(f"{spec} can evaluate and guide initial care for these symptoms")
        elif spec.lower() == "general physician":
            score += 24
            reasons.append("General Physician suitable for broad initial assessment and referrals")
        else:
            score += 8

        # Sub-specialty overlap with reported symptoms
        matched_sub = [
            s for s in (doc.get("sub_specialties") or [])
            if any(w in s.lower() or s.lower() in w for w in symptom_words)
        ]
        if matched_sub:
            score += 12
            reasons.append(f"Focuses on {', '.join(matched_sub[:2])}")

        # Availability boost
        if doc.get("is_available"):
            score += 20
            reasons.append("Currently available for consultation requests")
        else:
            reasons.append("Currently offline (may respond later)")

        # Language match
        doc_langs = doc.get("languages") or []
        if any(lang_label.lower() == l.lower() for l in doc_langs):
            score += 10
            reasons.append(f"Speaks {lang_label}")

        # Experience tie-breaker (up to 8 points)
        exp = int(doc.get("experience_years") or 0)
        score += min(exp * 0.6, 8.0)
        if exp >= 8:
            reasons.append(f"{exp} years of clinical experience")

        item = dict(doc)
        item["user_id"] = str(doc["user_id"])
        item["match_score"] = round(score, 1)
        item["match_reasons"] = reasons[:3]
        item["is_best_match"] = False
        ranked.append(item)

    ranked.sort(
        key=lambda d: (
            -d["match_score"],
            not bool(d.get("is_available")),
            int(d.get("consultation_fee_pkr") or 999999),
            -int(d.get("experience_years") or 0),
        )
    )
    if ranked:
        ranked[0]["is_best_match"] = True
    return ranked
