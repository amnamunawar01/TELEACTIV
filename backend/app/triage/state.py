"""Multilingual symptom-state tracker for TeleACTIV conversations.

Tracks symptoms, denied symptoms, duration, severity, age, pregnancy, existing conditions,
corrections, context-aware short answers ("yes", "no", "since yesterday", "a bit worse"),
topic changes, and generates clean short conversation titles.
"""
from __future__ import annotations

import re
from typing import Any

from app.triage.normalize import detect_language, normalize_text

# Broad multilingual symptom vocabulary (English + common typos + Roman Urdu + Urdu)
SYMPTOM_CATALOG: dict[str, str] = {
    "headache": r"\b(?:headaches?|hedaches?|headach|migraines?|head\s+(?:pain|hurts?|ache)|sar\s*(?:mein|me|m)?\s*(?:\w+\s+)?dard|sir\s*(?:\w+\s+)?dard|aadhe\s+sar\s+ka\s+dard)\b|سر\s*(?:میں)?\s*(?:\S+\s+)?درد|مائیگرین",
    "fever": r"\b(?:fever|feaver|fevr|high\s+temp\w*|chills|bukhar|bukhaar|bkhar|tapish|hararat)\b|بخار|تیز\s*بخار",
    "cough": r"\b(?:cough\w*|kough|khansi|khaasi|khans\w*)\b|کھانسی",
    "sore throat": r"\b(?:sore\s+throat|throat\s+(?:pain|hurts?|ache)|gala\s+(?:\w+\s+)?(?:kharab|dard)|galay\s*(?:mein|me)\s*(?:\w+\s+)?dard)\b|گلے\s*میں\s*(?:\S+\s+)?(?:درد|خراش)|گلا\s*خراب",
    "runny nose": r"\b(?:runny\s+nose|stuffy\s+nose|blocked\s+nose|cold|sneez\w*|zukam|zukaam|nazla|naak\s+beh)\b|زکام|نزلہ|ناک\s*بہنا",
    "chest pain": r"\b(?:chest\s+(?:pain|pressure|tightness|discomfort|ache)|pain\s+in\s+(?:my\s+)?chest|seen[ae]y?\s*(?:mein|me)\s*(?:dard|dabao)|dil\s*(?:mein|me)\s*dard)\b|سینے\s*میں\s*درد|دل\s*میں\s*درد",
    "shortness of breath": r"\b(?:shortness\s+of\s+breath|short\s+of\s+breath|breathless\w*|difficulty\s+breathing|trouble\s+breathing|hard\s+to\s+breathe|wheez\w*|saans\s+(?:phool|ki\s+takleef|lene\s+mein\s+mushkil)|sans\s+phool)\b|سانس\s*(?:پھول|کی\s*تکلیف|لینے\s*میں\s*دشواری)",
    "abdominal pain": r"\b(?:abdominal\s+pain|stomach\s*(?:pain|ache|cramps?|hurts?|gas|upset)|belly\s+pain|tummy\s+ache|pait\s*(?:mein|me)?\s*(?:dard|bhari|gas)|pet\s*(?:mein|me)?\s*dard|m[ae]d[ae]\s*(?:mein|me)?\s*(?:dard|jalan)|acidity|heartburn|bloating|indigestion|gas\s+aur)\b|پیٹ\s*(?:میں)?\s*درد|معدے\s*میں\s*(?:درد|جلن)|تیزابیت|بدہضمی",
    "nausea": r"\b(?:nausea|nauseous|feel(?:ing)?\s+like\s+throwing\s+up|matli|ji\s+machal|dil\s+kharab)\b|متلی|جی\s*متلا",
    "vomiting": r"\b(?:vomit\w*|throw(?:ing)?\s+up|threw\s+up|ulti|ultiyan|qay)\b|الٹی|الٹیاں|قے",
    "diarrhea": r"\b(?:diarrh(?:ea|oea)|loose\s+(?:motions?|stools?)|watery\s+stool|dast|pait\s+kharab|motions?)\b|اسہال|دست|پیٹ\s*خراب",
    "dizziness": r"\b(?:dizz\w*|lightheaded|vertigo|spinning|chakkar|chakar|sar\s+ghoom)\b|چکر|سر\s*گھومنا",
    "fatigue": r"\b(?:fatigue|tired\w*|exhausted|weakness|letharg\w*|kamzori|thakan|thakawat)\b|کمزوری|تھکاوٹ|تھکن",
    "body aches": r"\b(?:body\s*aches?|muscle\s*(?:pain|ache|aches)|jism\s*(?:mein|me)?\s*(?:\w+\s+)?dard|badan\s*(?:mein|me)?\s*(?:\w+\s+)?dard|tangon\s*(?:mein|me)?\s*(?:\w+\s+)?dard|haddiyon\s*(?:mein|me)\s*dard)\b|جسم\s*میں\s*(?:\S+\s+)?درد|بدن\s*درد",
    "back pain": r"\b(?:back\s*(?:pain|ache|hurts?)|lower\s+back|kamar\s*(?:mein|me)?\s*(?:\w+\s+)?dard)\b|کمر\s*(?:میں)?\s*(?:\S+\s+)?درد",
    "joint pain": r"\b(?:joint\s*pain|knee\s*(?:pain|hurts?)|shoulder\s*pain|ankle\s*(?:pain|sprain)|sprain|ghutn[ae]y?\s*(?:mein|me)?\s*(?:\w+\s+)?(?:dard|chot)|joron\s*(?:mein|me)?\s*(?:\w+\s+)?dard|chot|injury|fracture)\b|جوڑوں\s*میں\s*(?:\S+\s+)?درد|گھٹنے\s*میں\s*(?:\S+\s+)?درد|چوٹ",
    "rash": r"\b(?:rash|rashes|hives|itch\w*|red\s+spots|skin\s+(?:allergy|irritation|rash)|kharish|daan[ae]y?|elergy|allergy)\b|خارش|دانے|جلد\s*کی\s*الرجی",
    "earache": r"\b(?:ear\s*(?:ache|pain|hurts?|infection)|kaan\s*(?:mein|me)?\s*(?:\w+\s+)?dard)\b|کان\s*(?:میں)?\s*(?:\S+\s+)?درد",
    "eye problem": r"\b(?:blurred\s+vision|eye\s*(?:pain|redness|infection|itch)|pink\s+eye|aankh\s*(?:mein|me)?\s*(?:\w+\s+)?(?:dard|surkhi|surkh|jalan)|dhundla\s+nazar)\b|آنکھ\s*(?:میں)?\s*(?:\S+\s+)?(?:درد|سرخ)|دھندلا\s*نظر",
    "urinary symptoms": r"\b(?:burning\s+(?:when\s+)?(?:peeing|urinat\w*)|uti|painful\s+urinat\w*|frequent\s+urinat\w*|peshab\s*(?:mein|me)\s*(?:jalan|dard|khoon))\b|پیشاب\s*میں\s*(?:جلن|درد)",
    "menstrual symptoms": r"\b(?:period\s*(?:pain|cramps?|late|missed|heavy)|menstru\w*|irregular\s+periods?|pcos|mahwari|periods?)\b|ماہواری|حیض",
    "anxiety or low mood": r"\b(?:anxiet\w*|anxious|panic\s*attack|depress\w*|stressed|insomnia|can'?t\s+sleep|sleepless|ghabrahat|pareshan|udaas\w*|neend\s+(?:nahi|nhi))\b|گھبراہٹ|ڈپریشن|پریشانی|اداسی|نیند\s*(?:نہیں|کی\s*کمی)",
    "palpitations": r"\b(?:palpitations?|heart\s+racing|fast\s+heartbeat|dil\s+(?:\w+\s+){0,2}dhadak|dhadkan\s+tez)\b|دل\s*کی\s*دھڑکن\s*تیز",
    "swelling": r"\b(?:swelling|swollen|puffy|sujan|sojan)\b|سوجن",
    "bleeding": r"\b(?:bleeding|blood\s+in\s+(?:stool|urine)|nosebleed|khoon\s+(?:beh|aa|nikal))\b|خون\s*(?:بہنا|آنا)",
}

_SYMPTOM_REGEX = {name: re.compile(pat, re.I) for name, pat in SYMPTOM_CATALOG.items()}

_NEGATION_BEFORE = re.compile(
    r"(?:\b(?:no|not|without|never|denies|don't|dont|do not|doesn't|does not|haven't|have not|no longer|"
    r"nahi|nahin|nai|nhi|nahe|bina)\b|نہیں|نہ|بغیر)",
    re.I,
)
_NEGATION_AFTER = re.compile(
    r"^(?:\s*(?:nahi|nahin|nai|nhi|nahe|stopped|gone|anymore|theek\s+ho\s+gaya|نہیں|ختم|ٹھیک))",
    re.I,
)
_CLAUSE_SPLIT = re.compile(r"[,;.!?؟،]|\b(?:but|however|although|lekin|magar|par)\b|لیکن|مگر", re.I)

_DURATION_RE = re.compile(
    r"(?:\b(?:for\s+(?:about\s+)?(?:\d+|a|an|one|two|three|four|five|six|seven|eight|nine|ten|a\s+few|several|couple\s+of)\s*"
    r"(?:minutes?|mins?|hours?|hrs?|days?|weeks?|months?|years?)|"
    r"since\s+(?:yesterday|this\s+morning|morning|last\s+night|today|last\s+week|last\s+month|monday|tuesday|wednesday|thursday|friday|saturday|sunday|\d+\s*(?:hours?|days?|weeks?|months?))|"
    r"(?:started|began)\s+(?:today|this\s+morning|morning|last\s+night|yesterday|just\s+now|\d+\s*(?:minutes?|hours?|days?|weeks?)\s+ago)|"
    r"\d+\s*(?:minutes?|mins?|hours?|hrs?|days?|weeks?|months?|din|dino|haft[aeo]n?|mahin[aeo]n?|ghant[aeo]n?)\s*(?:ago|se|say)|"
    r"(?:kal|aaj|subah|raat|pichle\s+hafte|pichle\s+mahine|do\s+din|teen\s+din|char\s+din|panch\s+din|ek\s+haft[ae]|aik\s+haft[ae]|do\s+haft[aeo]n?|teen\s+haft[aeo]n?|ek\s+mahin[ae]|aik\s+din|kuch\s+ghanton)\s*(?:se|say)?|"
    r"yesterday|today|this\s+morning|last\s+night|just\s+started|all\s+day|day\s+1|pehla\s+din)\b|"
    r"(?:کل\s*(?:سے|ورزش)?|آج\s*(?:صبح\s*سے|سے)?|صبح\s*سے|رات\s*سے|پہلے\s*دن|"
    r"(?:\d+|ایک|دو|تین|چار|پانچ|چھ|سات|دس)\s*(?:دن|گھنٹے|ہفتے|ہفتوں|ماہ|مہینے)\s*(?:سے)?|کچھ\s*دن\s*سے|پچھلے\s*ہفتے\s*سے))",
    re.I,
)

_SEVERITY_RE = re.compile(
    r"(?:\b(?:mild|slight|minor|normal|moderate|medium|severe|very\s+(?:bad|painful|high|severe)|extreme\w*|unbearable|"
    r"intense|a\s+bit\s+worse|getting\s+worse|worsening|worse|getting\s+better|manageable|"
    r"(?:10|[1-9])\s*(?:/|out\s+of)\s*10|"
    r"halk[ai]|thora|thoda|darmiyan[ai]|zyada|ziada|bohat\s+zyada|tez|shadeed|bardasht\s+se\s+bahar|barhta\s+ja\s+raha)\b|"
    r"(?:ہلکا|ہلکی|ہلکے|معمولی|معمول|درمیانہ|زیادہ|شدید|تیز|بہت\s*زیادہ|بڑھ\s*رہا|مسلسل))",
    re.I,
)

_AGE_YEARS_RE = re.compile(
    r"\b(?:i\s*(?:am|'m)\s*(\d{1,2})\b|(\d{1,2})\s*(?:years?\s*old|yr\s*old|yo|y/o|saal\s*k[aei])|age\s*(?:is|:)?\s*(\d{1,2})\b)|(\d{1,2})\s*سال",
    re.I,
)
_AGE_MONTHS_RE = re.compile(
    r"\b(\d{1,2})\s*(?:months?\s*old|mo\s*old|mahin[ae]y?\s*k[aei]|weeks?\s*old)\b|(\d{1,2})\s*(?:ماہ|ہفتے)",
    re.I,
)

_PREGNANT_POS_RE = re.compile(
    r"\b(?:i\s*(?:am|'m)\s+pregnant|pregnant|expecting\s+a\s+baby|trimester|hamla|haamla|hamal\s+hai)\b|حاملہ|حمل\s*ہے",
    re.I,
)
_PREGNANT_NEG_RE = re.compile(
    r"\b(?:not\s+pregnant|no\s+pregnancy|pregnant\s+nahi|hamal\s+nahi)\b|حاملہ\s*نہیں",
    re.I,
)

_CONDITIONS_MAP: dict[str, str] = {
    "diabetes": r"\b(?:diabet\w*|sugar\s+(?:ka\s+mareez|patient|hai))\b|ذیابیطس|شوگر",
    "hypertension": r"\b(?:hypertension|high\s+blood\s+pressure|high\s+bp|bp\s+(?:ka\s+masla|high\s+rehta))\b|بلڈ\s*پریشر",
    "asthma": r"\b(?:asthma|dama)\b|دمہ",
    "heart disease": r"\b(?:heart\s+disease|cardiac|bypass|stent|dil\s+ka\s+mareez)\b|دل\s*کی\s*بیماری",
    "kidney disease": r"\b(?:kidney\s+disease|renal|gurde\s+ka\s+masla)\b|گردے",
    "migraine": r"\b(?:migraine)\b|مائیگرین",
    "thyroid": r"\b(?:thyroid|hypothyroid\w*|hyperthyroid\w*)\b",
}

_AFFIRMATIVE_RE = re.compile(
    r"^(?:yes|yeah|yep|yup|correct|right|true|i\s+do|i\s+am|haan|han|ji|jee|ji\s+haan|جی|جی\s*ہاں|ہاں)[.!? ]*$",
    re.I,
)
_NEGATIVE_RE = re.compile(
    r"^(?:no|nope|nah|none|neither|nothing\s+else|no\s+other\s+symptoms?|no\s+more\s+symptoms?|no,?\s*none\s+of\s+those|"
    r"not\s+really|not\s+sure|i\s+don'?t(?:\s+know)?|nahi|nahin|nai|nhi|kuch\s+nahi|aur\s+kuch\s+nahi|نہیں|کوئی\s*نہیں|کچھ\s*نہیں)[.!? ]*$",
    re.I,
)
_TOPIC_CHANGE_RE = re.compile(
    r"\b(?:actually\s+(?:i\s+want|let'?s\s+talk|another\s+question|different\s+issue|forget\s+that|never\s*mind)|"
    r"change\s+(?:the\s+)?topic|instead\s+(?:i\s+have|let'?s)|new\s+issue|dusra\s+masla|ek\s+aur\s+baat)\b",
    re.I,
)


def _is_negated(text: str, start: int, end: int) -> bool:
    before = text[max(0, start - 55):start]
    clause = _CLAUSE_SPLIT.split(before)[-1]
    clause = re.split(
        r"\band\s+(?=(?:i\s+have|my|also|mild|moderate|severe|high)\b)",
        clause,
        flags=re.I,
    )[-1]
    if _NEGATION_BEFORE.search(" ".join(clause.split()[-4:])):
        return True
    after = text[end:min(len(text), end + 28)]
    if _NEGATION_AFTER.search(after):
        return True
    return False


def normalize_severity_label(raw: str) -> str:
    low = normalize_text(raw)
    if re.search(r"\b(?:severe|extreme|unbearable|very\s+bad|very\s+painful|shadeed|tez|bardasht|10/10|9/10|8/10|10\s+out|9\s+out|8\s+out)\b|شدید|تیز", low):
        return "severe"
    if re.search(r"\b(?:moderate|medium|worse|worsening|a\s+bit\s+worse|darmiyan|zyada|7/10|6/10|5/10|4/10|7\s+out|6\s+out|5\s+out)\b|درمیانہ|زیادہ|بڑھ", low):
        return "moderate"
    if re.search(r"\b(?:mild|slight|minor|manageable|better|halk|thora|thoda|1/10|2/10|3/10|1\s+out|2\s+out|3\s+out)\b|ہلکا|ہلکی|معمولی", low):
        return "mild"
    return raw.strip()


def update_symptom_state(
    existing_state: dict[str, Any] | None,
    user_message: str,
    last_assistant_meta: dict[str, Any] | None = None,
    profile: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Deterministically merge *user_message* into structured conversation state."""
    state: dict[str, Any] = {
        "symptoms": list((existing_state or {}).get("symptoms") or []),
        "denied_symptoms": list((existing_state or {}).get("denied_symptoms") or []),
        "duration": (existing_state or {}).get("duration"),
        "severity": (existing_state or {}).get("severity"),
        "severity_level": (existing_state or {}).get("severity_level"),
        "age": (existing_state or {}).get("age"),
        "age_months": (existing_state or {}).get("age_months"),
        "pregnant": (existing_state or {}).get("pregnant"),
        "existing_conditions": list((existing_state or {}).get("existing_conditions") or []),
        "asked_slots": list((existing_state or {}).get("asked_slots") or []),
        "topic_changes": int((existing_state or {}).get("topic_changes") or 0),
        "turn_count": int((existing_state or {}).get("turn_count") or 0) + 1,
        "language": (existing_state or {}).get("language") or (profile or {}).get("preferred_language") or "en",
    }

    # Seed defaults from patient profile if not yet known
    if profile:
        if state["age"] is None and profile.get("age") is not None:
            state["age"] = profile["age"]
        for cond in profile.get("chronic_conditions") or []:
            if cond and cond not in state["existing_conditions"]:
                state["existing_conditions"].append(cond)

    lang = detect_language(user_message, default=state["language"])
    state["language"] = lang

    norm = normalize_text(user_message)
    if not norm:
        return state

    # Handle explicit topic change
    if _TOPIC_CHANGE_RE.search(norm) and state["symptoms"]:
        state["topic_changes"] += 1
        # Keep profile facts (age, pregnant, conditions), reset active symptom focus if new symptom mentioned
        new_mentions = [name for name, rx in _SYMPTOM_REGEX.items() if rx.search(norm)]
        if new_mentions:
            state["symptoms"] = []
            state["duration"] = None
            state["severity"] = None
            state["severity_level"] = None
            state["asked_slots"] = []

    # 1. Extract present & denied symptoms (handling corrections!)
    for name, rx in _SYMPTOM_REGEX.items():
        for match in rx.finditer(norm):
            neg = _is_negated(norm, match.start(), match.end())
            if neg:
                if name in state["symptoms"]:
                    state["symptoms"].remove(name)
                if name not in state["denied_symptoms"]:
                    state["denied_symptoms"].append(name)
            else:
                if name in state["denied_symptoms"]:
                    state["denied_symptoms"].remove(name)
                if name not in state["symptoms"]:
                    state["symptoms"].append(name)

    # 2. Extract duration
    dur_matches = [m.group(0).strip() for m in _DURATION_RE.finditer(norm)]
    if dur_matches:
        state["duration"] = dur_matches[-1]

    # 3. Extract severity (negation-aware, and relative updates like "a bit worse")
    sev_matches = [
        m.group(0).strip()
        for m in _SEVERITY_RE.finditer(norm)
        if not _is_negated(norm, m.start(), m.end())
    ]
    if sev_matches:
        raw_sev = sev_matches[-1]
        state["severity"] = raw_sev
        lvl = normalize_severity_label(raw_sev)
        # Escalate mild -> moderate, moderate -> severe if "worse"
        if re.search(r"\b(?:a\s+bit\s+worse|getting\s+worse|worsening|worse|barhta)\b|بڑھ", raw_sev):
            prev = state.get("severity_level")
            if prev == "mild":
                lvl = "moderate"
            elif prev == "moderate":
                lvl = "severe"
        state["severity_level"] = lvl

    # 4. Extract age (years or infant months)
    m_months = _AGE_MONTHS_RE.search(norm)
    if m_months:
        num = next((g for g in m_months.groups() if g), None)
        if num:
            val = int(num)
            if "week" in m_months.group(0) or "ہفتے" in m_months.group(0):
                state["age_months"] = max(1, val // 4)
            else:
                state["age_months"] = val
            state["age"] = 0 if state["age_months"] < 12 else state["age_months"] // 12
    else:
        m_years = _AGE_YEARS_RE.search(norm)
        if m_years:
            num = next((g for g in m_years.groups() if g), None)
            if num:
                val = int(num)
                if 0 <= val <= 120:
                    state["age"] = val

    # 5. Extract pregnancy status
    if _PREGNANT_NEG_RE.search(norm):
        state["pregnant"] = False
    elif _PREGNANT_POS_RE.search(norm):
        state["pregnant"] = True

    # 6. Extract existing medical conditions
    for cond_name, pat in _CONDITIONS_MAP.items():
        m = re.search(pat, norm, re.I)
        if m and not _is_negated(norm, m.start(), m.end()):
            if cond_name not in state["existing_conditions"]:
                state["existing_conditions"].append(cond_name)

    # 7. Interpret context-dependent short answers ("yes", "no", "since yesterday", "a bit worse")
    last_slot = (last_assistant_meta or {}).get("asked_slot")
    last_probe_symptoms = (last_assistant_meta or {}).get("probe_symptoms") or []

    if last_slot and (_AFFIRMATIVE_RE.fullmatch(norm) or _NEGATIVE_RE.fullmatch(norm)):
        is_yes = bool(_AFFIRMATIVE_RE.fullmatch(norm))
        if last_slot == "associated_red_flags":
            if not is_yes:
                for ps in last_probe_symptoms:
                    if ps not in state["symptoms"] and ps not in state["denied_symptoms"]:
                        state["denied_symptoms"].append(ps)
            elif is_yes and last_probe_symptoms:
                # Patient said yes to associated warning symptoms — record the first probed symptom
                # and trigger clarification / escalation in engine.
                state["confirmed_associated_warning"] = True
        elif last_slot == "pregnancy":
            state["pregnant"] = is_yes
        elif last_slot == "conditions":
            if not is_yes and "conditions_checked" not in state["asked_slots"]:
                state["asked_slots"].append("conditions_checked")

    if last_slot and last_slot not in state["asked_slots"]:
        # Mark slot answered if patient provided relevant data or directly responded (never trap in a loop!)
        if (
            (last_slot == "duration" and (state["duration"] or _NEGATIVE_RE.fullmatch(norm)))
            or (last_slot == "severity" and (state["severity"] or _NEGATIVE_RE.fullmatch(norm)))
            or (last_slot == "age_context" and (state["age"] is not None or _NEGATIVE_RE.fullmatch(norm)))
            or (last_slot == "associated_red_flags" and (state["denied_symptoms"] or _NEGATIVE_RE.fullmatch(norm) or _AFFIRMATIVE_RE.fullmatch(norm)))
            or (last_slot == "pregnancy" and state["pregnant"] is not None)
        ):
            state["asked_slots"].append(last_slot)

    return state


def generate_chat_title(
    state: dict[str, Any],
    first_user_message: str,
    urgency: str | None = None,
) -> str:
    """Create a clean, readable short chat title (3–6 words) summarizing what the chat is about."""
    symptoms = state.get("symptoms") or []
    duration = state.get("duration")
    if symptoms:
        main = ", ".join(s.capitalize() for s in symptoms[:2])
        if duration and len(main) < 28:
            title = f"{main} ({duration})"
        else:
            title = main
        return title[:72]

    # Fall back to first user message trimmed cleanly
    cleaned = re.sub(r"\s+", " ", first_user_message.strip())
    if len(cleaned) <= 48:
        return cleaned.capitalize() if cleaned and cleaned[0].isascii() else cleaned
    return (cleaned[:45].rstrip(" ,.;:") + "…")
