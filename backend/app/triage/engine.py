"""Main TeleACTIV Triage & Conversational Engine.

Execution order on every patient message:
1. Language detection (English, Urdu, Roman Urdu).
2. Deterministic Red-Flag safety check (ALWAYS first; cannot be overridden).
3. Structured symptom-state extraction & update (handles short answers, denials, corrections, topic changes).
4. Calibrated scikit-learn ML urgency prediction (when clinical symptoms are present).
5. External LLM generation (only when patient consented + provider configured) with PII stripped,
   OR deterministic trilingual medical Q&A + guided triage fallback if LLM is off/fails.
6. Final urgency = MOST URGENT of (red-flag rules, ML model, AI suggestion), with no-diagnosis /
   no-prescription safety enforcement.
7. Specialty inference for "Find a Doctor" recommendations.
"""
from __future__ import annotations

import re
from typing import Any

from app.services.doctor_matcher import infer_specialty
from app.triage.llm_provider import get_llm_provider, redact_pii
from app.triage.ml_model import URGENCY_RANK, get_ml_predictor, max_urgency
from app.triage.normalize import detect_language, normalize_text
from app.triage.red_flags import check_red_flags, format_emergency_reply
from app.triage.state import generate_chat_title, update_symptom_state

# Patterns for conversational intents in deterministic fallback mode
_GREETING_RE = re.compile(
    r"^(?:hi+|hello+|hey+|salam|assalam\w*|aoa|good\s+(?:morning|afternoon|evening)|سلام|السلام\s*علیکم)[!.?,\s]*(?:teleactiv|doctor|assistant)?[!.? ]*$",
    re.I,
)
_GRATITUDE_RE = re.compile(
    r"^(?:thanks?|thank\s+you|thx|shukriya|jazakallah|bohat\s+shukriya|شکریہ)[!.? ]*$",
    re.I,
)
_OFF_TOPIC_RE = re.compile(
    r"\b(?:write\s+(?:a\s+)?(?:poem|essay|code|python|story)|solve\s+(?:this\s+)?(?:math|equation)|"
    r"my\s+(?:homework|assignment)|cricket\s+score|weather\s+today|recipe\s+for|stock\s+price|"
    r"capital\s+of|football\s+match|movie\s+recommend|programming|javascript|homework|assignment)\b",
    re.I,
)
_MEDICATION_DOSE_RE = re.compile(
    r"\b(?:prescribe|prescription|what\s+(?:medicine|tablet|antibiotic|drug)\s+should\s+i\s+take|"
    r"which\s+(?:medicine|tablet|pill)|how\s+many\s+(?:mg|pills|tablets)|change\s+my\s+dose|"
    r"double\s+my\s+dose|kya\s+dawai\s+(?:lun|khao|khau)|konsi\s+goli|dawai\s+batao|دوائی\s*بتائیں)\b",
    re.I,
)
_DOCTOR_HELP_QA_RE = re.compile(
    r"\b(?:how\s+(?:can|could|does|would)\s+(?:a\s+)?(?:doctor|cardiologist|gynecologist|pediatrician|psychiatrist|"
    r"dermatologist|neurologist|pulmonologist|gastroenterologist|orthopedic|specialist)\s+help|"
    r"which\s+doctor\s+(?:should\s+i\s+see|is\s+best|helps?)|konsa\s+doctor|کس\s*ڈاکٹر)\b",
    re.I,
)

# Educational medical Q&A topics (broad health support without diagnosing/prescribing)
_HEALTH_QA_TOPICS: list[tuple[re.Pattern[str], dict[str, str], str]] = [
    (
        re.compile(r"\b(?:period|menstru\w*|pms|pcos|cramp|mahwari)\b|ماہواری", re.I),
        {
            "en": (
                "Menstrual discomfort and cycle changes are very common. Mild cramps often ease with a warm compress, hydration, gentle movement, and rest. "
                "A **Gynecologist & Obstetrician** can evaluate irregular cycles, very heavy bleeding, severe pain, or PCOS with targeted exams and safe treatment plans."
            ),
            "roman_ur": (
                "Mahwari (periods) mein halka dard aur cramps aam baat hai. Garam sekai, paani zyada peena aur aaram madad kar sakta hai. "
                "Agar khoon bohat zyada aaye, periods irregular hon ya dard shadeed ho to **Gynecologist** mukammal jaanch aur behtar ilaj tajweez kar sakti hain."
            ),
            "ur": (
                "ماہواری کے دوران ہلکا درد عام بات ہے۔ گرم سکائی، پانی کا زیادہ استعمال اور آرام فائدہ مند ہو سکتے ہیں۔ "
                "اگر خون بہت زیادہ آئے یا درد شدید ہو تو **گائناکالوجسٹ** درست معائنہ اور محفوظ علاج تجویز کر سکتی ہیں۔"
            ),
        },
        "Gynecologist & Obstetrician",
    ),
    (
        re.compile(r"\b(?:pregnan\w*|antenatal|trimester|morning\s+sickness|hamal|haamla)\b|حمل|حاملہ", re.I),
        {
            "en": (
                "During pregnancy, regular checkups with a **Gynecologist & Obstetrician** help monitor both maternal health and baby's growth safely. "
                "Always seek immediate urgent care if there is vaginal bleeding, severe abdominal pain, severe headache with blurred vision, or reduced baby movement."
            ),
            "roman_ur": (
                "Hamal ke dauran **Gynecologist & Obstetrician** se baqaida checkup maa aur bachay dono ki sehat ke liye zaroori hai. "
                "Agar hamal mein khoon aaye, pait mein shadeed dard ho ya bachay ki harkat kam ho to foran hospital jayein."
            ),
            "ur": (
                "حمل کے دوران **گائناکالوجسٹ** سے باقاعدہ معائنہ ماں اور بچے دونوں کی صحت کے لیے ضروری ہے۔ "
                "اگر خون آئے، پیٹ میں شدید درد ہو یا بچے کی حرکت کم ہو تو فوراً ایمرجنسی میں جائیں۔"
            ),
        },
        "Gynecologist & Obstetrician",
    ),
    (
        re.compile(r"\b(?:baby|child|infant|toddler|pediatric|kid|bacha|bachi)\b|بچہ|بچی", re.I),
        {
            "en": (
                "Children's symptoms can change faster than adults'. Keep a sick child well hydrated and watch their energy, breathing, and wet diapers. "
                "A **Pediatrician** specializes in evaluating child fevers, infections, rashes, and growth safely. Note: any fever in a baby under 3 months is an Emergency."
            ),
            "roman_ur": (
                "Bachon ki tabiyat barron ke muqable mein jaldi badal sakti hai. Bache ko paani/ORS dete rahein aur us ki saans aur chusti par nazar rakhein. "
                "**Pediatrician** (bachon ke doctor) bukhar, khansi aur infections ka mehfooz ilaj karte hain. 3 mahine se chote bache ka bukhar Emergency hota hai."
            ),
            "ur": (
                "بچوں کی علامات بڑوں کی نسبت تیزی سے بدل سکتی ہیں۔ بچے کو پانی پلاتے رہیں اور سانس و چستی پر نظر رکھیں۔ "
                "**بچوں کے ڈاکٹر (Pediatrician)** محفوظ معائنہ کر سکتے ہیں۔ 3 ماہ سے کم عمر بچے کو بخار ایمرجنسی ہے۔"
            ),
        },
        "Pediatrician",
    ),
    (
        re.compile(r"\b(?:mental\s+health|anxiety|depress\w*|panic|stress|insomnia|therapy|ghabrahat|udaas)\b|ذہنی|گھبراہٹ|ڈپریشن", re.I),
        {
            "en": (
                "Mental health is just as important as physical health. Slow deep breathing, structured sleep routines, and talking with someone you trust can help ease acute stress. "
                "A **Psychiatrist** or licensed therapist can provide confidential, evidence-based support for ongoing anxiety, low mood, panic attacks, or sleep problems."
            ),
            "roman_ur": (
                "Zehni sehat bhi jismani sehat jitni ahem hai. Gehri saans lena, neend ka nizam aur kisi qareebi shakhs se baat karna madad deta hai. "
                "Musalsal ghabrahat, udasi ya neend na aane ke liye **Psychiatrist** aap ki mukammal aur raazdari se madad kar sakte hain."
            ),
            "ur": (
                "ذہنی صحت بھی جسمانی صحت جتنی اہم ہے۔ گہری سانسیں، باقاعدہ نیند اور کسی قابلِ اعتماد فرد سے بات کرنا مددگار ہو سکتا ہے۔ "
                "مسلسل گھبراہٹ، اداسی یا بے خوابی کے لیے **ماہرِ نفسیات (Psychiatrist)** سے مشورہ مفید رہتا ہے۔"
            ),
        },
        "Psychiatrist",
    ),
    (
        re.compile(r"\b(?:diabetes|hypertension|blood\s+pressure|asthma|chronic|cholesterol|thyroid|sugar)\b|شوگر|بلڈ\s*پریشر|دمہ", re.I),
        {
            "en": (
                "Managing chronic conditions like diabetes, high blood pressure, or asthma works best with regular monitoring, keeping a symptom log, and never stopping prescribed medication abruptly. "
                "A **General Physician** or relevant specialist (**Cardiologist** / **Pulmonologist**) can review your readings and adjust long-term care safely."
            ),
            "roman_ur": (
                "Sugar, blood pressure ya asthma jaisi chronic bemariyon mein baqaida checkup aur apni dawai waqt par lena zaroori hai — doctor ke mashware ke baghair dawai band na karein. "
                "**General Physician** ya mutaliqa specialist aap ki readings dekh kar behtar rehnumai kar sakte hain."
            ),
            "ur": (
                "ذیابیطس، بلڈ پریشر یا دمہ جیسی مستقل بیماریوں میں باقاعدہ معائنہ اور دوا وقت پر لینا ضروری ہے۔ "
                "ڈاکٹر کے مشورے کے بغیر دوا بند نہ کریں۔ **جنرل فزیشن** یا متعلقہ ماہر ڈاکٹر آپ کی رہنمائی کر سکتے ہیں۔"
            ),
        },
        "General Physician",
    ),
    (
        re.compile(r"\b(?:injury|sprain|burn|cut|wound|fracture|bruise|chot|zakhm)\b|چوٹ|زخم", re.I),
        {
            "en": (
                "For minor cuts, rinse gently with clean water and cover with a clean bandage. For mild sprains, rest, cold packs, and elevation can reduce swelling. "
                "An **Orthopedic Surgeon** or **General Physician** should examine deep wounds, inability to bear weight, visible deformity, or worsening swelling."
            ),
            "roman_ur": (
                "Mamooli zakhm ko saaf paani se dho kar saaf patti bandhein, aur moch par aaram aur thandi sekai karein. "
                "Agar wazan na utha sakein, haddi mein chot ka shuba ho ya sujan barhe to **Orthopedic Surgeon** ya doctor ko dikhayein."
            ),
            "ur": (
                "معمولی زخم کو صاف پانی سے دھو کر صاف پٹی باندھیں اور موچ پر آرام و برف کی سکائی کریں۔ "
                "اگر وزن نہ ڈالا جا سکے یا سوجن بڑھے تو **آرتھوپیڈک سرجن** سے معائنہ کروائیں۔"
            ),
        },
        "Orthopedic Surgeon",
    ),
]


def _rule_based_urgency_from_state(state: dict[str, Any]) -> str:
    """Clinical heuristic urgency used alongside the ML model (conservative, avoids over-triaging mild cases)."""
    symptoms = set(state.get("symptoms") or [])
    sev = state.get("severity_level")
    age = state.get("age")
    pregnant = state.get("pregnant")
    duration = normalize_text(state.get("duration") or "")
    conditions = set(state.get("existing_conditions") or [])

    if state.get("confirmed_associated_warning"):
        return "Urgent"

    # High-priority non-red-flag presentations -> Urgent
    urgent_symptoms = {"chest pain", "shortness of breath", "palpitations", "bleeding", "eye problem"}
    if symptoms & urgent_symptoms:
        return "Urgent"
    if sev == "severe":
        return "Urgent"
    if "fever" in symptoms and ("vomiting" in symptoms or "dizziness" in symptoms or "abdominal pain" in symptoms):
        return "Urgent"
    if "vomiting" in symptoms and "dizziness" in symptoms:
        return "Urgent"
    if "fever" in symptoms and (age is not None and (age < 2 or age >= 65)):
        return "Urgent"
    if pregnant and symptoms:
        return "Urgent" if sev in {"moderate", "severe"} or "fever" in symptoms or "abdominal pain" in symptoms else "See a Doctor Soon"

    # Multi-day or moderate symptoms -> See a Doctor Soon
    long_duration = bool(re.search(r"\b(?:[3-9]|\d{2,})\s*days?\b|\bweeks?\b|\bmonths?\b|\b(?:teen|char|panch|hafte)\b|ہفتے", duration))
    if sev == "moderate" or long_duration or "urinary symptoms" in symptoms or "earache" in symptoms:
        return "See a Doctor Soon"
    if len(symptoms) >= 3 or (symptoms and conditions):
        return "See a Doctor Soon"

    # Clear mild short-duration complaints -> Self-Care
    return "Self-Care"


def _build_triage_guidance(urgency: str, state: dict[str, Any], specialty: str, language: str) -> dict[str, Any]:
    symptoms_str = ", ".join(state.get("symptoms") or ["your reported symptoms"])
    duration_str = state.get("duration") or "recent onset"
    severity_str = state.get("severity") or "not specified"

    if urgency == "Emergency":
        reason = f"High-risk symptoms ({symptoms_str}) require immediate emergency evaluation."
        steps = [
            "Call emergency services (1122) or go to the nearest hospital Emergency Room immediately.",
            "Do not wait for an online consultation before seeking emergency care.",
            "Have someone stay with you and avoid driving yourself.",
        ]
        warnings = [
            "Chest pain, severe trouble breathing, or blue lips",
            "Fainting, confusion, facial droop, or one-sided weakness",
            "Severe uncontrolled bleeding",
        ]
    elif urgency == "Urgent":
        reason = f"Reported {symptoms_str} (duration: {duration_str}, severity: {severity_str}) should be evaluated by a doctor today."
        steps = [
            f"Request a same-day consultation with a {specialty} or visit an urgent care clinic.",
            "Rest, stay hydrated, and track any changes in temperature or pain.",
            "Go to an emergency department immediately if red-flag symptoms appear.",
        ]
        warnings = [
            "Difficulty breathing or chest pain/pressure",
            "High persistent fever, confusion, or fainting",
            "Rapidly worsening pain or inability to keep fluids down",
        ]
    elif urgency == "See a Doctor Soon":
        reason = f"Your symptoms ({symptoms_str}, duration: {duration_str}, severity: {severity_str}) do not show immediate emergency flags but warrant medical review within 1–3 days."
        steps = [
            f"Book a consultation with a {specialty} within the next 24–72 hours.",
            "Note when symptoms improve or worsen so you can share that timeline with your doctor.",
            "Seek earlier care if symptoms intensify.",
        ]
        warnings = [
            "Fever rising above 102°F (38.9°C) or lasting more than 3 days",
            "New shortness of breath, chest discomfort, or severe dizziness",
            "Symptoms worsening significantly instead of improving",
        ]
    else:  # Self-Care
        reason = f"Mild, short-duration symptoms ({symptoms_str}, duration: {duration_str}, severity: {severity_str}) without warning signs can usually be monitored safely at home."
        steps = [
            "Rest well, stay hydrated, and monitor your symptoms over the next 24–48 hours.",
            f"If symptoms persist beyond a few days or worsen, consult a {specialty}.",
            "Ask a pharmacist or doctor before starting any new medicine.",
        ]
        warnings = [
            "Sudden worsening or severe pain",
            "High fever, breathing difficulty, chest pain, or fainting",
            "Symptoms not improving after 3–5 days",
        ]

    if language == "ur":
        reply = (
            f"**ابتدائی ٹرائیج سطح: {urgency}**\n\n"
            f"**وجہ:** آپ کی علامات ({symptoms_str})، مدت ({duration_str}) اور شدت ({severity_str}) کی بنیاد پر یہ درجہ بندی کی گئی ہے۔\n"
            f"**تجویز کردہ ڈاکٹر:** {specialty} آپ کا تفصیلی معائنہ کر کے محفوظ رہنمائی فراہم کر سکتے ہیں۔ آپ نیچے **Find a Doctor** کے ذریعے مشورے کی درخواست بھیج سکتے ہیں۔\n\n"
            "*نوٹ: یہ ابتدائی رہنمائی ہے، طبی تشخیص یا نسخہ نہیں۔ اگر نئی علامات ظاہر ہوں تو مجھے بتائیں تاکہ میں سطح اپڈیٹ کر سکوں۔*"
        )
    elif language == "roman_ur":
        reply = (
            f"**Preliminary Triage Level: {urgency}**\n\n"
            f"**Wajah:** Aap ki symptoms ({symptoms_str}), muddat ({duration_str}) aur shiddat ({severity_str}) ki buniyad par yeh preliminary assessment tayyar ki gayi hai.\n"
            f"**Munasib Doctor:** **{specialty}** aap ke maslay ko ache tareeqay se samajh kar mukammal rehnumai de sakte hain. Aap neechay **Find a Doctor** se consultation request bhej sakte hain.\n\n"
            "*Note: Yeh ibtidai rehnumai hai, medical diagnosis ya prescription nahi. Agar koi nayi symptom ho to batayein, mein level update kar dunga.*"
        )
    else:
        reply = (
            f"**Preliminary Triage Level: {urgency}**\n\n"
            f"**Why:** {reason}\n\n"
            f"**How a {specialty} can help:** A {specialty} can properly examine these symptoms, confirm what is causing them, and recommend a safe treatment plan tailored to you. "
            f"You can view matched doctors below and send a consultation request with your triage summary.\n\n"
            "*Note: This is preliminary triage guidance, not a medical diagnosis or prescription. If you notice any new symptoms or changes, tell me and I will update your assessment.*"
        )

    return {
        "reply": reply,
        "reason": reason,
        "next_steps": steps,
        "warning_signs": warnings,
    }


def _next_followup_question(state: dict[str, Any], language: str) -> tuple[str, str, list[str], list[str]]:
    """Return ``(slot_name, question_text, quick_replies, probe_symptoms)`` for ONE unanswered slot."""
    symptoms = state.get("symptoms") or []
    primary = symptoms[0] if symptoms else "your symptoms"
    asked = set(state.get("asked_slots") or [])

    # Fast-track urgent presentations that already have key context (e.g. severe eye problem, pregnant with fever after follow-up)
    if _rule_based_urgency_from_state(state) == "Urgent" and (
        (state.get("duration") and state.get("severity"))
        or (state.get("pregnant") and int(state.get("turn_count") or 0) >= 2)
    ):
        return ("complete", "", [], [])

    if not state.get("duration") and "duration" not in asked:
        if language == "ur":
            return (
                "duration",
                f"آپ کو {primary} کب سے ہے؟",
                ["آج صبح سے", "کل سے", "3 دن سے", "ایک ہفتے سے"],
                [],
            )
        if language == "roman_ur":
            return (
                "duration",
                f"Aap ko {primary} kab se shuru hua hai?",
                ["Aaj subah se", "Kal se", "3 din se", "1 hafte se"],
                [],
            )
        return (
            "duration",
            f"When did your {primary} start?",
            ["Since this morning", "Since yesterday", "For 3 days", "Over a week"],
            [],
        )

    if not state.get("severity") and "severity" not in asked:
        if language == "ur":
            return (
                "severity",
                f"اس وقت {primary} کی شدت کتنی ہے (ہلکا، درمیانہ یا شدید)؟ کیا یہ بڑھ رہا ہے؟",
                ["ہلکا (Mild)", "درمیانہ (Moderate)", "شدید (Severe)", "تھوڑا بڑھ رہا ہے"],
                [],
            )
        if language == "roman_ur":
            return (
                "severity",
                f"Abhi {primary} kitna tez hai — halka, darmiyana, ya shadeed? (ya 1 se 10 mein batayein)",
                ["Halka (Mild)", "Darmiyana (Moderate)", "Shadeed (Severe)", "Thora zyada ho raha hai"],
                [],
            )
        return (
            "severity",
            f"How severe is your {primary} right now — mild, moderate, or severe (or 1–10), and is it getting worse?",
            ["Mild (2/10)", "Moderate (5/10)", "Severe (8/10)", "A bit worse"],
            [],
        )

    # Check associated red flags / key symptoms once for single-symptom presentations without denials
    if (
        "associated_red_flags" not in asked
        and not state.get("denied_symptoms")
        and (int(state.get("turn_count") or 0) < 2 or {"duration", "severity"} <= asked)
    ):
        probes = ["fever", "shortness of breath", "chest pain"]
        if "fever" in symptoms:
            probes = ["shortness of breath", "chest pain", "dizziness"]
        elif "abdominal pain" in symptoms:
            probes = ["fever", "vomiting", "bleeding"]

        probe_text = ", ".join(probes)
        if language == "ur":
            return (
                "associated_red_flags",
                f"کیا اس کے ساتھ آپ کو {probe_text} جیسی کوئی اور علامت بھی ہے؟",
                ["نہیں، کوئی اور علامت نہیں", "جی ہاں، بخار بھی ہے", "تھوڑے چکر آ رہے ہیں"],
                probes,
            )
        if language == "roman_ur":
            return (
                "associated_red_flags",
                f"Kya is ke saath aap ko {probe_text} jaisi koi aur alamat bhi hai?",
                ["Nahi, aur koi alamat nahi", "Haan, bukhar bhi hai", "Thora chakkar aa raha hai"],
                probes,
            )
        return (
            "associated_red_flags",
            f"Are you also experiencing any other symptoms such as {probe_text}?",
            ["No, none of those", "Yes, I also have a fever", "I feel a bit dizzy"],
            probes,
        )

    return ("complete", "", [], [])


def process_chat_turn(
    *,
    conversation_messages: list[dict[str, Any]],
    latest_user_message: str,
    existing_state: dict[str, Any] | None,
    existing_flags: list[str] | None,
    profile: dict[str, Any] | None,
    use_external_ai: bool = True,
) -> dict[str, Any]:
    """Process one patient turn and return assistant reply, updated state, and triage metadata."""
    prior_user_texts = [m["content"] for m in conversation_messages if m.get("role") == "user"]
    last_assistant_meta = next(
        (m.get("metadata") for m in reversed(conversation_messages) if m.get("role") == "assistant"),
        None,
    )

    # 1. Update structured state (detects language, symptoms, denials, duration, severity, age, pregnancy, conditions)
    state = update_symptom_state(existing_state, latest_user_message, last_assistant_meta, profile)
    language = state["language"]

    # 2. Fixed red-flag rules ALWAYS run first
    rf = check_red_flags(
        latest_user_message,
        prior_user_texts=prior_user_texts,
        age_months=state.get("age_months"),
        pregnant=state.get("pregnant"),
    )
    all_flags = sorted(set(existing_flags or []) | set(rf.flags))
    if rf.triggered or all_flags:
        is_crisis = rf.is_suicide_crisis or ("suicide_or_self_harm" in all_flags)
        em = format_emergency_reply(all_flags, is_crisis, language)
        title = "Urgent Safety Support" if is_crisis else generate_chat_title(state, latest_user_message, "Emergency")
        return {
            "reply": em["reply"],
            "language": language,
            "status": "emergency",
            "urgency": "Emergency",
            "rule_urgency": "Emergency",
            "ml_urgency": None,
            "ml_confidence": None,
            "ai_urgency": None,
            "model_version": get_ml_predictor().version,
            "emergency_flags": all_flags,
            "is_suicide_crisis": is_crisis,
            "symptom_state": state,
            "triage_summary": {
                "reason": em["reason"],
                "next_steps": em["next_steps"],
                "warning_signs": em["warning_signs"],
                "recommended_specialty": em["recommended_specialty"],
            },
            "recommended_specialty": em["recommended_specialty"],
            "quick_replies": [],
            "asked_slot": None,
            "probe_symptoms": [],
            "chat_title": title,
            "provider": "safety_rules",
        }

    norm = normalize_text(latest_user_message)
    has_symptoms = bool(state.get("symptoms"))

    # 3. Handle pure non-clinical greeting / gratitude / off-topic immediately if no new symptoms
    if not has_symptoms and _GREETING_RE.fullmatch(norm):
        replies = {
            "ur": "السلام علیکم! میں TeleACTIV کا ہیلتھ اور ٹرائیج اسسٹنٹ ہوں۔ آپ اپنی علامات یا صحت سے متعلق کوئی بھی سوال پوچھ سکتے ہیں — میں انگریزی، اردو اور رومن اردو میں مدد کر سکتا ہوں۔",
            "roman_ur": "Assalam-o-Alaikum! Main TeleACTIV ka symptom triage aur health assistant hoon. Aap apni symptoms ya sehat ka koi bhi sawal pooch sakte hain — main English, Urdu aur Roman Urdu mein madad kar sakta hoon.",
            "en": "Hello! I'm TeleACTIV's symptom triage and health assistant. You can describe your symptoms or ask any health question in English, Urdu, or Roman Urdu — how can I help you today?",
        }
        qrs = {
            "ur": ["مجھے بخار اور کھانسی ہے", "سر میں درد ہے", "کون سا ڈاکٹر بہتر رہے گا؟"],
            "roman_ur": ["Mujhe bukhar aur khansi hai", "Sar mein dard hai", "Doctor kaise madad kar sakta hai?"],
            "en": ["I have a fever and cough", "I've had a headache since yesterday", "I have a general health question"],
        }
        return _non_triage_result(replies[language], language, state, qrs[language], "Health greeting")

    if not has_symptoms and _GRATITUDE_RE.fullmatch(norm):
        replies = {
            "ur": "آپ کا بہت شکریہ! اگر کوئی اور علامت یا صحت کا سوال ہو تو بلا جھجک پوچھیں۔",
            "roman_ur": "Aap ka shukriya! Agar koi aur alamat ya sehat ka sawal ho to zaroor poochein.",
            "en": "You're very welcome! Feel free to share any new symptoms or health questions anytime.",
        }
        return _non_triage_result(replies[language], language, state, [], "Health chat")

    if not has_symptoms and _OFF_TOPIC_RE.search(norm):
        replies = {
            "ur": "میں صرف صحت، علامات کی جانچ (triage) اور مناسب ڈاکٹر کی رہنمائی کے لیے بنایا گیا ہوں۔ براہِ کرم صحت سے متعلق کوئی سوال یا علامت بتائیں۔",
            "roman_ur": "Main sirf sehat, symptoms ki triage aur munasib doctor ki rehnumai ke liye hoon. Barah-e-karam apni sehat ya symptoms ke baray mein batayein.",
            "en": "I'm focused specifically on health questions, symptom triage, and helping you connect with the right doctor. Is there a health concern or symptom I can help you with today?",
        }
        return _non_triage_result(replies[language], language, state, ["I have a symptom to check", "Ask a health question"], "Health assistant")

    # 4. Run calibrated ML model whenever clinical symptoms are present
    ml_predictor = get_ml_predictor()
    ml_result = {"urgency": None, "confidence": None, "probabilities": {}, "model_version": ml_predictor.version, "status": "skipped"}
    if has_symptoms:
        ml_input_parts = [latest_user_message]
        if state.get("symptoms"):
            ml_input_parts.append("symptoms: " + ", ".join(state["symptoms"]))
        if state.get("duration"):
            ml_input_parts.append("duration: " + str(state["duration"]))
        if state.get("severity"):
            ml_input_parts.append("severity: " + str(state["severity"]))
        if state.get("denied_symptoms"):
            ml_input_parts.append("no " + ", no ".join(state["denied_symptoms"]))
        if state.get("age") is not None:
            ml_input_parts.append(f"age {state['age']}")
        if state.get("pregnant"):
            ml_input_parts.append("pregnant")
        ml_result = ml_predictor.predict(" | ".join(ml_input_parts))

    # 5. Specialty inference
    primary_spec, _ = infer_specialty(
        state.get("symptoms") or [],
        free_text=" ".join(prior_user_texts + [latest_user_message]),
        age=state.get("age"),
        pregnant=state.get("pregnant"),
    )

    # 6. Try external LLM provider ONLY if patient consented & provider configured
    ai_consent = bool((profile or {}).get("ai_consent_granted"))
    provider = get_llm_provider()
    llm_output = None
    if use_external_ai and ai_consent and provider.is_configured():
        patient_name = (profile or {}).get("full_name")
        sanitized_msgs = [
            {"role": m["role"], "content": redact_pii(m["content"], patient_name)}
            for m in conversation_messages
        ]
        sanitized_msgs.append({"role": "user", "content": redact_pii(latest_user_message, patient_name)})
        safe_state = {
            k: v
            for k, v in state.items()
            if k in {"symptoms", "denied_symptoms", "duration", "severity", "age", "pregnant", "existing_conditions", "language", "asked_slots"}
        }
        llm_output = provider.generate(sanitized_msgs, safe_state, ml_result)

    # Medication safety disclaimer prefix if patient asks for prescription/dose
    med_warning = ""
    if _MEDICATION_DOSE_RE.search(norm):
        med_warning = {
            "ur": "میں دوا تجویز نہیں کر سکتا اور نہ ہی ذاتی خوراک (dose) بتا سکتا ہوں؛ اس کے لیے ڈاکٹر یا فارماسسٹ سے مشورہ ضروری ہے۔ ",
            "roman_ur": "Main dawai prescribe nahi kar sakta aur na hi personal dose bata sakta hoon — is ke liye doctor ya pharmacist se mashwara zaroori hai. ",
            "en": "I cannot prescribe medicines or recommend personal doses — a licensed doctor or pharmacist should advise on specific medications. ",
        }[language]

    # 7. If LLM responded cleanly, merge its output with strict safety guarantees
    if llm_output and isinstance(llm_output.get("reply"), str) and llm_output["reply"].strip():
        reply_text = llm_output["reply"].strip()
        if med_warning and "prescribe" not in reply_text.lower() and "دوا تجویز" not in reply_text:
            reply_text = med_warning + "\n\n" + reply_text

        ready = bool(llm_output.get("ready_for_triage"))
        ai_urg = llm_output.get("ai_urgency") if llm_output.get("ai_urgency") in URGENCY_RANK else None
        spec = llm_output.get("recommended_specialty") or primary_spec
        quick_replies = [str(q) for q in (llm_output.get("quick_replies") or [])][:4]
        asked_slot = llm_output.get("asked_slot")

        if ready or ai_urg:
            rule_urg = _rule_based_urgency_from_state(state) if has_symptoms else None
            # Final urgency = MOST URGENT of rules, ML model, and AI
            final_urg = max_urgency(rule_urg, ml_result.get("urgency"), ai_urg)
            fallback_guidance = _build_triage_guidance(final_urg, state, spec, language)
            summary = {
                "reason": llm_output.get("reason") or fallback_guidance["reason"],
                "next_steps": llm_output.get("next_steps") or fallback_guidance["next_steps"],
                "warning_signs": llm_output.get("warning_signs") or fallback_guidance["warning_signs"],
                "recommended_specialty": spec,
            }
            return {
                "reply": reply_text,
                "language": language,
                "status": "emergency" if final_urg == "Emergency" else "assessed",
                "urgency": final_urg,
                "rule_urgency": rule_urg,
                "ml_urgency": ml_result.get("urgency"),
                "ml_confidence": ml_result.get("confidence"),
                "ai_urgency": ai_urg,
                "model_version": ml_predictor.version,
                "emergency_flags": all_flags,
                "is_suicide_crisis": False,
                "symptom_state": state,
                "triage_summary": summary,
                "recommended_specialty": spec,
                "quick_replies": quick_replies,
                "asked_slot": None,
                "probe_symptoms": [],
                "chat_title": llm_output.get("chat_title") or generate_chat_title(state, latest_user_message, final_urg),
                "provider": provider.name,
            }

        return {
            "reply": reply_text,
            "language": language,
            "status": "collecting" if has_symptoms else "active",
            "urgency": None,
            "rule_urgency": None,
            "ml_urgency": ml_result.get("urgency"),
            "ml_confidence": ml_result.get("confidence"),
            "ai_urgency": None,
            "model_version": ml_predictor.version,
            "emergency_flags": all_flags,
            "is_suicide_crisis": False,
            "symptom_state": state,
            "triage_summary": {},
            "recommended_specialty": spec,
            "quick_replies": quick_replies,
            "asked_slot": asked_slot,
            "probe_symptoms": [],
            "chat_title": llm_output.get("chat_title") or generate_chat_title(state, latest_user_message),
            "provider": provider.name,
        }

    # 8. Deterministic Guided Fallback (works 100% offline / when AI fails or consent not given)
    # 8a. Check general health Q&A or "how can a doctor help" questions
    if _DOCTOR_HELP_QA_RE.search(norm) or (not has_symptoms and any(rx.search(norm) for rx, _, _ in _HEALTH_QA_TOPICS)):
        for rx, answers, qa_spec in _HEALTH_QA_TOPICS:
            if rx.search(norm):
                follow = {
                    "ur": "\n\nکیا آپ خود ان علامات کا سامنا کر رہے ہیں؟ اگر ہاں تو مجھے علامت، مدت اور شدت بتائیں تاکہ میں ابتدائی ٹرائیج اور بہترین ڈاکٹر تجویز کر سکوں۔",
                    "roman_ur": "\n\nKya aap khud in symptoms ka samna kar rahe hain? Agar haan to symptom, muddat aur shiddat batayein taake main aap ko triage aur best doctor recommend kar sakoon.",
                    "en": "\n\nAre you experiencing symptoms yourself? If so, tell me what you're feeling and for how long, and I can run a preliminary triage and recommend the best doctor for you.",
                }[language]
                return {
                    "reply": med_warning + answers[language] + follow,
                    "language": language,
                    "status": "active",
                    "urgency": None,
                    "rule_urgency": None,
                    "ml_urgency": None,
                    "ml_confidence": None,
                    "ai_urgency": None,
                    "model_version": ml_predictor.version,
                    "emergency_flags": [],
                    "is_suicide_crisis": False,
                    "symptom_state": state,
                    "triage_summary": {},
                    "recommended_specialty": qa_spec,
                    "quick_replies": ["Yes, check my symptoms", "Find a doctor"] if language == "en" else ["Haan, symptoms check karein", "Doctor dhoondein"],
                    "asked_slot": None,
                    "probe_symptoms": [],
                    "chat_title": generate_chat_title(state, latest_user_message),
                    "provider": "guided_fallback",
                }
        # Generic doctor-help explanation
        doc_reply = (
            med_warning
            + f"A **{primary_spec}** evaluates your symptoms, reviews your medical history, orders any needed tests, and recommends safe treatment. "
            "If you tell me your symptoms, how long they've lasted, and how severe they feel, I can complete a triage assessment and match you with the best available doctor."
        )
        return _non_triage_result(doc_reply, language, state, ["Describe my symptoms", "Find a doctor"], generate_chat_title(state, latest_user_message), specialty=primary_spec)

    if not has_symptoms:
        ask = {
            "ur": med_warning + "براہِ کرم اپنی بنیادی علامت یا صحت کا مسئلہ تفصیل سے بتائیں (مثلاً بخار، سر درد، پیٹ درد یا جلد کی تکلیف) تاکہ میں آپ کی مدد کر سکوں۔",
            "roman_ur": med_warning + "Barah-e-karam apni main symptom ya sehat ka masla batayein (jaise bukhar, sar dard, khansi ya pait dard) taake main aap ki sahi madad kar sakoon.",
            "en": med_warning + "Could you tell me the main symptom or health question you'd like help with today (for example, fever, headache, stomach pain, rash, or a general health question)?",
        }[language]
        return _non_triage_result(ask, language, state, ["I have a fever", "I have a headache", "Stomach pain"], generate_chat_title(state, latest_user_message))

    # 8b. Guided one-question-at-a-time symptom collection
    slot, question, quick_replies, probes = _next_followup_question(state, language)
    if slot != "complete":
        return {
            "reply": (med_warning + question).strip(),
            "language": language,
            "status": "collecting",
            "urgency": None,
            "rule_urgency": None,
            "ml_urgency": ml_result.get("urgency"),
            "ml_confidence": ml_result.get("confidence"),
            "ai_urgency": None,
            "model_version": ml_predictor.version,
            "emergency_flags": all_flags,
            "is_suicide_crisis": False,
            "symptom_state": state,
            "triage_summary": {},
            "recommended_specialty": primary_spec,
            "quick_replies": quick_replies,
            "asked_slot": slot,
            "probe_symptoms": probes,
            "chat_title": generate_chat_title(state, latest_user_message),
            "provider": "guided_fallback",
        }

    # 8c. Complete assessment: combine rule heuristic + calibrated ML model (most urgent wins!)
    rule_urg = _rule_based_urgency_from_state(state)
    ml_urg = ml_result.get("urgency")
    ml_conf = float(ml_result.get("confidence") or 0.0)
    # Guard against over-triaging clearly mild single complaints when ML confidence is modest
    if rule_urg == "Self-Care" and state.get("severity_level") == "mild" and len(state.get("symptoms") or []) == 1 and ml_conf < 0.72:
        ml_effective = "Self-Care"
    elif rule_urg == "Self-Care" and ml_urg in {"Urgent", "Emergency"} and ml_conf < 0.75:
        ml_effective = "See a Doctor Soon"
    else:
        ml_effective = ml_urg

    final_urg = max_urgency(rule_urg, ml_effective)
    guidance = _build_triage_guidance(final_urg, state, primary_spec, language)
    return {
        "reply": (med_warning + guidance["reply"]).strip(),
        "language": language,
        "status": "emergency" if final_urg == "Emergency" else "assessed",
        "urgency": final_urg,
        "rule_urgency": rule_urg,
        "ml_urgency": ml_urg,
        "ml_confidence": ml_result.get("confidence"),
        "ai_urgency": None,
        "model_version": ml_predictor.version,
        "emergency_flags": all_flags,
        "is_suicide_crisis": False,
        "symptom_state": state,
        "triage_summary": {
            "reason": guidance["reason"],
            "next_steps": guidance["next_steps"],
            "warning_signs": guidance["warning_signs"],
            "recommended_specialty": primary_spec,
        },
        "recommended_specialty": primary_spec,
        "quick_replies": ["Find a doctor", "Add another symptom"] if language == "en" else ["Doctor dhoondein", "Aur alamat batayein"],
        "asked_slot": None,
        "probe_symptoms": [],
        "chat_title": generate_chat_title(state, latest_user_message, final_urg),
        "provider": "guided_fallback",
    }


def _non_triage_result(
    reply: str,
    language: str,
    state: dict[str, Any],
    quick_replies: list[str],
    title: str,
    specialty: str = "General Physician",
) -> dict[str, Any]:
    return {
        "reply": reply,
        "language": language,
        "status": "active",
        "urgency": None,
        "rule_urgency": None,
        "ml_urgency": None,
        "ml_confidence": None,
        "ai_urgency": None,
        "model_version": get_ml_predictor().version,
        "emergency_flags": [],
        "is_suicide_crisis": False,
        "symptom_state": state,
        "triage_summary": {},
        "recommended_specialty": specialty,
        "quick_replies": quick_replies,
        "asked_slot": None,
        "probe_symptoms": [],
        "chat_title": title,
        "provider": "guided_fallback",
    }
