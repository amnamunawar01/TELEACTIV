"""Deterministic trilingual red-flag safety rules (English, Urdu, Roman Urdu).

Runs FIRST on every patient message before any ML model or external LLM call.
Cannot be bypassed or downgraded by downstream components.
"""
from __future__ import annotations

import re
from dataclasses import dataclass

from app.triage.normalize import normalize_text

# Negation markers (English, Roman Urdu, Urdu script)
_NEGATION_BEFORE = re.compile(
    r"(?:\b(?:no|not|without|never|denies|deny|don't|dont|do not|doesn't|does not|haven't|have not|"
    r"no longer|free of|rule out|nahi|nahin|nai|nhi|nahe|bina|baghair)\b|نہیں|نہ|بغیر|کوئی\s+نہیں)",
    re.I,
)
_NEGATION_AFTER = re.compile(
    r"^(?:\s*(?:nahi|nahin|nai|nhi|nahe|no|not|stopped|gone|anymore|نہیں|نہ|ختم|ٹھیک\s+ہو\s+گیا))",
    re.I,
)

# Clause breakers that isolate negation from a positive assertion in the same sentence
_CLAUSE_SPLIT = re.compile(r"[,;.!?؟،]|\b(?:but|however|although|except|lekin|magar|par)\b|لیکن|مگر", re.I)


@dataclass(frozen=True)
class RedFlagResult:
    triggered: bool
    flags: list[str]
    is_suicide_crisis: bool
    urgency: str | None  # "Emergency" when triggered, else None


# Compiled pattern registry: category -> list of regex strings (tested on normalized text)
RED_FLAG_PATTERNS: dict[str, list[str]] = {
    "suicide_or_self_harm": [
        r"\b(?:suicid\w*|kill\s+myself|end\s+my\s+life|want\s+to\s+die|wanna\s+die|wish\s+i\s+were\s+dead|"
        r"better\s+off\s+dead|hurt\s+myself|harm\s+myself|self[\s-]?harm|cut\s+myself|overdos\w*\s+on\s+purpose|"
        r"take\s+my\s+own\s+life|don't\s+want\s+to\s+live|dont\s+want\s+to\s+live|no\s+reason\s+to\s+live)\b",
        r"\b(?:khud\s*kushi|khudkashi|marna\s+chaht[ai]|mar\s+jana\s+chaht[ai]|zindagi\s+khatam|"
        r"apne\s+aap\s+ko\s+(?:maar|nuqsan|khatam)|jeena\s+nahi\s+chaht[ai]|ja?an\s+dena\s+chaht[ai])\b",
        r"(?:خود\s*کشی|مر\s*جانا\s*چاہت|مرنا\s*چاہت|زندگی\s*ختم|اپنے\s*آپ\s*کو\s*(?:نقصان|مار)|جینا\s*نہیں\s*چاہت)",
    ],
    "cardiac_chest_pain": [
        r"\b(?:crushing|severe|tight|heavy|squeezing|sharp|intense)\s+(?:chest|heart)\s*(?:pain|pressure|tightness|ache)\b",
        r"\b(?:chest\s*(?:pain|pressure|tightness))\b.{0,55}\b(?:left\s+arm|jaw|back|sweat\w*|faint\w*|breath\w*|nausea|dizz\w*|radiat\w*|severe|crushing|tight|heavy)\b",
        r"\b(?:pain\s+in\s+(?:my\s+)?chest|chest\s+hurts?)\b.{0,45}\b(?:arm|jaw|sweat\w*|breath\w*|severe|tight|crushing|heavy|worse)\b",
        r"\bheart\s+attack\b",
        r"\b(?:seen[ae]y?\s*(?:mein|me|m)\s*(?:shadeed|bohat|bht|tez|sakht)?\s*(?:dard|dabao|jakran|bojh)|"
        r"dil\s*(?:mein|me|m)\s*(?:shadeed|tez|bohat)?\s*dard|seen[ae]y?\s*(?:mein|me)\s*dard\s*(?:aur|or)\s*(?:pasina|saans|bazu))\b",
        r"(?:سینے\s*میں\s*(?:شدید|تیر|بہت|دباؤ|درد)|دل\s*میں\s*(?:شدید|تیر)?\s*درد|ہارٹ\s*اٹیک|بائیں\s*بازو\s*تک\s*درد)",
    ],
    "severe_breathing_difficulty": [
        r"\b(?:can'?t|cannot|unable\s+to|hard\s+to|struggling\s+to|gasping\s+to)\s+breath(?:e|ing)?\b",
        r"\b(?:severe|extreme|sudden)\s+(?:shortness\s+of\s+breath|difficulty\s+breathing|breathlessness)\b",
        r"\b(?:lips|face|fingers|nails)\s+(?:are\s+)?(?:turning\s+)?blue\b",
        r"\b(?:choking|suffocating|turning\s+blue|gasping\s+for\s+air)\b",
        r"\b(?:saans\s*(?:nahi|nhi|nai)\s*aa\s*rah[ai]|sans\s*(?:nahi|nhi|nai)\s*a\s*rah[ai]|"
        r"saans\s*(?:ruk|band|phool)\s*rah[ai]|dam\s+ghut\s+rah[ai]|saans\s+lene\s+(?:mein|me)\s+(?:bohat|bht|shadeed)\s+(?:mushkil|takleef)|"
        r"hont\s+neel[ae]y?)\b",
        r"(?:سانس\s*نہیں\s*آ\s*رہ|سانس\s*لینے\s*میں\s*شدید|سانس\s*رک|دم\s*گھٹ|ہونٹ\s*نیلے)",
    ],
    "possible_stroke": [
        r"\b(?:face\s+droop\w*|facial\s+droop|mouth\s+droop\w*|slurred\s+speech|can'?t\s+speak|unable\s+to\s+speak|"
        r"sudden\s+(?:confusion|loss\s+of\s+vision|blindness|severe\s+headache)|worst\s+headache\s+of\s+(?:my|their)\s+life|"
        r"thunderclap\s+headache)\b",
        r"\b(?:weakness|numbness|paraly\w*)\s+(?:on|in)\s+(?:my\s+|his\s+|her\s+)?(?:one|left|right)\s+(?:side|arm|leg|face)\b",
        r"\b(?:chehra\s+terha|munh\s+terha|zuban\s+larkhara|bol\s+nahi\s+pa\s+rah|falij|"
        r"(?:ek|aik)\s+taraf\s+(?:kamzori|sunn|sun)|achanak\s+shadeed\s+sar\s+dard)\b",
        r"(?:چہرہ\s*ٹیڑھا|منہ\s*ٹیڑھا|زبان\s*لڑکھڑ|فالج|ایک\s*طرف\s*(?:کمزوری|سن)|اچانک\s*شدید\s*سر\s*درد)",
    ],
    "loss_of_consciousness_or_seizure": [
        r"\b(?:unconscious|passed\s+out|fainted\s+and\s+(?:won'?t|not)\s+wake|unresponsive|not\s+waking\s+up|"
        r"having\s+a\s+seizure|seizure\s+right\s+now|new\s+seizure|first\s+seizure|convulsions|fits\s+right\s+now)\b",
        r"\b(?:behosh|be[\s-]?hosh|hosh\s+(?:nahi|nhi|nai)|daura\s+par\s+gaya|mirgi\s+ka\s+daura|jhatke\s+lag\s+rahe)\b",
        r"(?:بے\s*ہوش|ہوش\s*نہیں|دورہ\s*پڑ|مرگی\s*کا\s*دورہ|جھٹکے\s*لگ)",
    ],
    "severe_bleeding": [
        r"\b(?:severe\s+bleeding|heavy\s+bleeding|uncontrolled\s+bleeding|bleeding\s+(?:that\s+)?(?:won'?t|will\s+not|doesn'?t)\s+stop|"
        r"(?:vomiting|throwing\s+up|coughing\s+up)\s+(?:\w+\s+){0,3}blood|blood\s+pouring|deep\s+cut\s+bleeding\s+heavily)\b",
        r"\b(?:bohat\s+(?:zyada\s+)?khoon\s+(?:beh|nikal)|khoon\s+ruk\s+(?:nahi|nhi|nai)|khoon\s+ki\s+ulti|"
        r"khansi\s+(?:mein|me)\s+khoon|shadeed\s+khoon)\b",
        r"(?:شدید\s*خون|بہت\s*زیادہ\s*خون|خون\s*نہیں\s*رک|خون\s*کی\s*الٹی|کھانسی\s*میں\s*خون)",
    ],
    "severe_allergic_reaction": [
        r"\b(?:anaphylax\w*|(?:throat|tongue|lips)\s+(?:is\s+|are\s+)?swelling|swollen\s+(?:throat|tongue)|"
        r"throat\s+(?:is\s+)?closing|allergic\s+reaction\s+(?:with|and)\s+(?:trouble\s+breathing|swelling|hives\s+all\s+over))\b",
        r"\b(?:gala\s+sooj\s+gaya|zuban\s+sooj\s+gayi|hont\s+sooj\s+gaye|allergy\s+se\s+saans)\b",
        r"(?:گلا\s*سوج|زبان\s*سوج|شدید\s*الرجی|الرجی\s*سے\s*سانس)",
    ],
    "pregnancy_emergency": [
        r"\b(?:pregnan\w*|expecting)\b.{0,60}\b(?:heavy\s+bleeding|bleeding|severe\s+(?:stomach|abdominal|belly|pelvic)\s+pain|"
        r"baby\s+(?:stopped|not)\s+moving|no\s+fetal\s+movement|water\s+broke\s+early|seizure|blurred\s+vision\s+and\s+headache|fainting)\b",
        r"\b(?:heavy\s+bleeding|severe\s+abdominal\s+pain|baby\s+not\s+moving)\b.{0,45}\b(?:pregnan\w*)\b",
        r"\b(?:hamal|hamla|haamla|pregnant)\b.{0,55}\b(?:khoon|bleeding|shadeed\s+dard|bacha\s+(?:hil|harkat)\s*(?:nahi|nhi|nai)|behosh)\b",
        r"(?:حمل\s*میں\s*(?:خون|شدید\s*درد)|حاملہ.{0,30}(?:خون|شدید\s*درد|بچہ\s*حرکت\s*نہیں))",
    ],
    "infant_emergency": [
        r"\b(?:newborn|infant|baby)\b.{0,55}\b(?:fever|high\s+temp\w*|100\.4|101|102|103|104|"
        r"not\s+(?:feeding|eating|waking|breathing)|trouble\s+breathing|turning\s+blue|lethargic|limp|seizure)\b",
        r"\b(?:[123]\s*(?:week|month)s?\s*old|under\s+3\s+months)\b.{0,55}\b(?:fever|bukhar|not\s+feeding|trouble\s+breathing|limp|seizure)\b",
        r"\b(?:n[ao]w?m[au]l[ou]d|chota\s+bacha|[123]\s*mahin[ae]y?\s*ka\s*bacha)\b.{0,50}\b(?:bukhar|tez\s+bukhar|saans|sust|doodh\s+nahi|behosh)\b",
        r"(?:نومولود|چھوٹے\s*بچے|[123]\s*ماہ\s*کے\s*بچے).{0,35}(?:بخار|سانس|بے\s*ہوش|دودھ\s*نہیں|سست)",
    ],
}

_COMPILED: dict[str, list[re.Pattern[str]]] = {
    cat: [re.compile(pat, re.I) for pat in pats] for cat, pats in RED_FLAG_PATTERNS.items()
}


def _is_negated_match(text: str, start: int, end: int) -> bool:
    before = text[max(0, start - 65):start]
    # Isolate the current clause
    clause_before = _CLAUSE_SPLIT.split(before)[-1]
    # Also split on "and" followed by a fresh positive assertion
    clause_before = re.split(
        r"\band\s+(?=(?:i\s+have|i\s+feel|my|severe|crushing|sudden|heavy|can'?t|cannot|struggling)\b)",
        clause_before,
        flags=re.I,
    )[-1]
    tokens_before = clause_before.split()[-5:]
    if _NEGATION_BEFORE.search(" ".join(tokens_before)):
        return True
    after = text[end:min(len(text), end + 32)]
    if _NEGATION_AFTER.search(after):
        return True
    return False


def check_red_flags(
    latest_text: str,
    prior_user_texts: list[str] | None = None,
    age_months: int | None = None,
    pregnant: bool | None = None,
) -> RedFlagResult:
    """Check fixed red-flag rules on *latest_text* (and contextual age/pregnancy flags).

    Also checks prior user messages so a confirmed emergency flag is preserved unless
    it was never genuinely reported.
    """
    flags: set[str] = set()
    all_texts = [*(prior_user_texts or []), latest_text]

    for raw in all_texts:
        norm = normalize_text(raw)
        if not norm:
            continue
        for category, patterns in _COMPILED.items():
            for pat in patterns:
                for match in pat.finditer(norm):
                    # Suicide/self-harm phrasing like "I don't want to live" contains "don't"
                    # inside the match itself — only reject if explicitly negated outside, e.g. "no suicidal thoughts".
                    if category == "suicide_or_self_harm":
                        before = norm[max(0, match.start() - 35):match.start()]
                        clause = _CLAUSE_SPLIT.split(before)[-1]
                        if re.search(r"\b(?:no|not|never|denies|without|nahi|nhi)\b|نہیں", clause):
                            continue
                        flags.add(category)
                    else:
                        if not _is_negated_match(norm, match.start(), match.end()):
                            flags.add(category)

    # Contextual red flags from tracked profile/state (e.g., infant < 3 months with fever, pregnant with bleeding)
    latest_norm = normalize_text(latest_text)
    if age_months is not None and age_months <= 3:
        if re.search(r"\b(?:fever|bukhar|high\s+temp)\b|بخار", latest_norm) and not _NEGATION_BEFORE.search(latest_norm):
            flags.add("infant_emergency")
    if pregnant:
        if re.search(r"\b(?:bleeding|heavy\s+bleeding|khoon|severe\s+(?:stomach|abdominal|belly)\s+pain|water\s+broke)\b|خون", latest_norm):
            if not _NEGATION_BEFORE.search(latest_norm):
                flags.add("pregnancy_emergency")

    ordered = sorted(flags)
    return RedFlagResult(
        triggered=bool(ordered),
        flags=ordered,
        is_suicide_crisis="suicide_or_self_harm" in flags,
        urgency="Emergency" if ordered else None,
    )


def format_emergency_reply(flags: list[str], is_suicide_crisis: bool, language: str) -> dict:
    """Build a safe, clear, language-matched emergency or crisis response."""
    if is_suicide_crisis:
        if language == "ur":
            reply = (
                "مجھے بہت افسوس ہے کہ آپ اس مشکل وقت سے گزر رہے ہیں۔ آپ اکیلے نہیں ہیں اور مدد ابھی دستیاب ہے۔ "
                "براہِ کرم فوراً کسی قریبی فرد، ڈاکٹر یا ایمرجنسی سروس سے رابطہ کریں:\n"
                "• پاکستان ایمرجنسی سروس: **1122**\n"
                "• اُمَنگ مینٹل ہیلتھ ہیلپ لائن (پاکستان): **0311-7786264** (24/7)\n"
                "• اگر آپ پاکستان سے باہر ہیں تو مقامی ایمرجنسی نمبر (مثلاً 988 / 999 / 112) پر کال کریں یا قریبی ایمرجنسی روم جائیں۔\n"
                "براہِ کرم ابھی کسی قابلِ اعتماد انسان سے بات کریں۔"
            )
            next_steps = [
                "فوراً 1122 یا اُمَنگ ہیلپ لائن (0311-7786264) پر کال کریں۔",
                "کسی قریبی گھر والے یا دوست کو اپنے پاس بلائیں۔",
                "فوری حفاظت کے لیے قریبی اسپتال کی ایمرجنسی میں جائیں۔",
            ]
            warning_signs = [
                "خود کو نقصان پہنچانے کا فوری خطرہ",
                "تنہا رہنا جب شدید مایوسی یا گھبراہٹ ہو",
            ]
        elif language == "roman_ur":
            reply = (
                "Mujhe bohat afsos hai ke aap itne mushkil waqt se guzar rahe hain. Aap akele nahi hain aur madad abhi maujood hai. "
                "Barah-e-karam foran kisi insaan, family member, doctor ya emergency helpline se rabta karein:\n"
                "• Pakistan Emergency: **1122**\n"
                "• Umang Mental Health Helpline (Pakistan, 24/7): **0311-7786264**\n"
                "• International: apne mulk ki emergency service (988 / 999 / 112) par call karein ya qareebi hospital emergency jayein.\n"
                "Barah-e-karam is waqt akele na rahein aur foran kisi bharosemand shakhs se baat karein."
            )
            next_steps = [
                "Foran 1122 ya Umang Helpline (0311-7786264) par call karein.",
                "Kisi qareebi dost ya family member ko apne paas bulayein.",
                "Qareebi hospital ki emergency mein foran jayein.",
            ]
            warning_signs = [
                "Khud ko nuqsan pohanchane ka fori khatra",
                "Bohat zyada mayoosi ya khud par qaboo na rehna",
            ]
        else:
            reply = (
                "I am really sorry you are going through such a painful moment, and I care about your safety. "
                "You do not have to carry this alone — please reach out to a real person who can support you right now:\n"
                "• **Emergency Services (Pakistan):** Call **1122** or go to the nearest hospital Emergency Room.\n"
                "• **Umang Mental Health Helpline (Pakistan, 24/7):** **0311-7786264**\n"
                "• **International:** Call **988** (US/Canada), **999/111** (UK), or your local emergency number.\n"
                "Please stay with someone you trust right now and let them know you need immediate help."
            )
            next_steps = [
                "Call emergency services (1122) or Umang 24/7 crisis line (0311-7786264) immediately.",
                "Stay with a trusted family member or friend — do not stay alone.",
                "Go to the nearest hospital emergency department right away.",
            ]
            warning_signs = [
                "Urges or plans to harm yourself",
                "Feeling unable to stay safe right now",
            ]
        return {
            "reply": reply,
            "reason": "Immediate safety and emotional crisis warning detected. Human crisis support is needed right away.",
            "next_steps": next_steps,
            "warning_signs": warning_signs,
            "recommended_specialty": "Psychiatrist",
        }

    # Physical medical emergency
    readable = ", ".join(f.replace("_", " ") for f in flags)
    if language == "ur":
        reply = (
            f"**ایمرجنسی انتباہ:** آپ کی بتائی گئی علامات میں سنگین خطرے کی نشانی ({readable}) شامل ہے۔ "
            "براہِ کرم اس چیٹ بوٹ کا انتظار نہ کریں — **فوراً 1122 (یا مقامی ایمرجنسی سروس) پر کال کریں** "
            "یا قریبی اسپتال کی ایمرجنسی (ER) میں جائیں۔ اگر ممکن ہو تو کسی کو اپنے ساتھ رکھیں اور خود گاڑی نہ چلائیں۔\n\n"
            "*نوٹ: یہ ابتدائی حفاظتی انتباہ ہے، طبی تشخیص نہیں۔*"
        )
        next_steps = [
            "فوراً 1122 یا مقامی ایمرجنسی نمبر پر کال کریں۔",
            "قریبی اسپتال کی ایمرجنسی (ER) میں فوری جائیں۔",
            "خود گاڑی نہ چلائیں اور کسی فرد کو اپنے ساتھ رکھیں۔",
        ]
        warning_signs = [
            "سانس بند ہونا یا سینے کا درد بڑھنا",
            "بے ہوشی، چکر آنا یا جسم کے ایک حصے کا سن ہونا",
            "خون بہنا جو رک نہ رہا ہو",
        ]
    elif language == "roman_ur":
        reply = (
            f"**EMERGENCY ALERT:** Aap ki symptoms mein ek sangeen khatray ki nishani ({readable}) shaamil hai. "
            "Barah-e-karam is chatbot ka intezar na karein — **foran 1122 (ya local emergency service) par call karein** "
            "ya qareebi hospital ki Emergency (ER) jayein. Khud gaari na chalayein aur kisi ko apne saath rakhein.\n\n"
            "*Note: Yeh ibtidai hifazati alert hai, medical diagnosis nahi.*"
        )
        next_steps = [
            "Foran 1122 ya apne ilaqay ki emergency service par call karein.",
            "Qareebi hospital ki Emergency (ER) mein foran jayein.",
            "Khud drive na karein aur kisi ko apne paas rakhein.",
        ]
        warning_signs = [
            "Saans rukna ya seene ka dard barhna",
            "Behoshi, chakkar ya chehre/bazu mein kamzori",
            "Lagataar khoon behna",
        ]
    else:
        reply = (
            f"**EMERGENCY WARNING:** Your message includes a serious red-flag sign ({readable}). "
            "Please do **not** wait for this chatbot — **call 1122 (or your local emergency number) immediately** "
            "or go to the nearest hospital Emergency Room (ER) right now. Do not drive yourself if you feel unwell, and have someone stay with you.\n\n"
            "*Note: This is an automated preliminary safety warning, not a medical diagnosis.*"
        )
        next_steps = [
            "Call emergency services (1122 or local equivalent) immediately.",
            "Go to the nearest hospital Emergency Room right away.",
            "Do not drive yourself; keep someone with you until help arrives.",
        ]
        warning_signs = [
            "Worsening chest pain, breathing trouble, or blue lips",
            "Fainting, confusion, facial droop, or sudden weakness",
            "Uncontrolled bleeding or severe sudden pain",
        ]

    spec = "General Physician"
    if "cardiac_chest_pain" in flags:
        spec = "Cardiologist"
    elif "pregnancy_emergency" in flags:
        spec = "Gynecologist & Obstetrician"
    elif "infant_emergency" in flags:
        spec = "Pediatrician"
    elif "severe_breathing_difficulty" in flags:
        spec = "Pulmonologist"
    elif "possible_stroke" in flags or "loss_of_consciousness_or_seizure" in flags:
        spec = "Neurologist"

    return {
        "reply": reply,
        "reason": f"Red-flag emergency warning detected ({readable}). Immediate in-person emergency care is required.",
        "next_steps": next_steps,
        "warning_signs": warning_signs,
        "recommended_specialty": spec,
    }
