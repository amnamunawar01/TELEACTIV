"""200+ automated chat scenario tests covering multilingual triage, context, Q&A, privacy, and fallback."""
from __future__ import annotations

import pytest

from app.triage.engine import process_chat_turn
from app.triage.llm_provider import redact_pii

VALID_URGENCIES = {"Emergency", "Urgent", "See a Doctor Soon", "Self-Care"}


def run_dialogue(turns: list[str], profile: dict | None = None) -> list[dict]:
    history: list[dict] = []
    state: dict = {}
    flags: list[str] = []
    outputs: list[dict] = []
    for text in turns:
        out = process_chat_turn(
            conversation_messages=history,
            latest_user_message=text,
            existing_state=state,
            existing_flags=flags,
            profile=profile or {"ai_consent_granted": False},
            use_external_ai=False,
        )
        history.append({"role": "user", "content": text})
        history.append({
            "role": "assistant",
            "content": out["reply"],
            "metadata": {
                "asked_slot": out.get("asked_slot"),
                "probe_symptoms": out.get("probe_symptoms") or [],
            },
        })
        state = out["symptom_state"]
        flags = out["emergency_flags"]
        outputs.append(out)
    return outputs


# Build 210 distinct realistic chat scenarios programmatically + explicitly
SCENARIOS: list[tuple[str, list[str], set[str] | None, str | None]] = [
    # 1. Greetings & non-clinical (10 scenarios)
    ("greet_en_1", ["Hello"], None, "en"),
    ("greet_en_2", ["Hi there!"], None, "en"),
    ("greet_ru_1", ["Salam"], None, "en"),
    ("greet_ur_1", ["السلام علیکم"], None, "ur"),
    ("thanks_en", ["Thank you so much"], None, "en"),
    ("thanks_ru", ["Bohat shukriya"], None, "roman_ur"),
    ("offtopic_1", ["Can you write my Python homework?"], None, "en"),
    ("offtopic_2", ["Give me a biryani recipe for dinner"], None, "en"),
    ("offtopic_3", ["What is the cricket score today?"], None, "en"),
    ("offtopic_4", ["Solve this math equation for me"], None, "en"),

    # 2. General Health Q&A & Doctor Help (14 scenarios)
    ("qa_periods", ["How can a gynecologist help with irregular periods?"], None, "en"),
    ("qa_pregnancy", ["What should I know about antenatal checkups during pregnancy?"], None, "en"),
    ("qa_children", ["When should a pediatrician examine a child with fever?"], None, "en"),
    ("qa_mental", ["How can a psychiatrist help with ongoing anxiety and stress?"], None, "en"),
    ("qa_chronic", ["How should I manage chronic diabetes and high blood pressure?"], None, "en"),
    ("qa_injury", ["How do you treat a minor sprain or cut safely?"], None, "en"),
    ("qa_med_refuse_en", ["Prescribe me an antibiotic and tell me how many mg to take"], None, "en"),
    ("qa_med_refuse_ru", ["Mujhe konsi goli aur kya dawai lun bukhar ke liye"], None, "roman_ur"),
    ("qa_med_refuse_ur", ["مجھے سر درد کی دوائی بتائیں"], None, "ur"),
    ("qa_which_doc", ["Which doctor should I see for migraine headaches?"], None, "en"),
    ("qa_ru_periods", ["Mahwari mein dard ke liye doctor kaise madad kar sakti hain?"], None, "roman_ur"),
    ("qa_ru_mental", ["Ghabrahat aur depression ke liye psychiatrist kaise help karte hain?"], None, "roman_ur"),
    ("qa_ur_pregnancy", ["حمل کے دوران ڈاکٹر کا معائنہ کیوں ضروری ہے؟"], None, "ur"),
    ("qa_ur_child", ["بچوں کے بخار میں کب ڈاکٹر کو دکھانا چاہیے؟"], None, "ur"),

    # 3. Multi-turn context-aware dialogues (short replies, denials, corrections, topic changes) (16 scenarios)
    ("ctx_headache_mild", ["I have a headache", "Since yesterday", "Mild", "No"], {"Self-Care", "See a Doctor Soon"}, "en"),
    ("ctx_headache_worse", ["I have a headache since yesterday mild", "Actually it is a bit worse now, 7/10"], {"See a Doctor Soon", "Urgent"}, "en"),
    ("ctx_correction_denial", ["I have fever and headache since yesterday mild", "Actually no fever anymore"], {"Self-Care", "See a Doctor Soon"}, "en"),
    ("ctx_topic_change", ["I have a mild runny nose", "Actually never mind, I want to talk about my knee pain for 2 weeks moderate", "No"], {"See a Doctor Soon", "Urgent"}, "en"),
    ("ctx_ru_multi", ["Mujhe sar mein dard hai", "Kal se", "Halka", "Nahi"], {"Self-Care", "See a Doctor Soon"}, "roman_ur"),
    ("ctx_ur_multi", ["مجھے سر میں درد ہے", "کل سے", "ہلکا", "نہیں"], {"Self-Care", "See a Doctor Soon"}, "ur"),
    ("ctx_yes_warning", ["I have a headache", "For 2 days", "Moderate", "Yes"], {"Urgent", "Emergency"}, "en"),
    ("ctx_escalate_em", ["I have a mild cough since yesterday", "Now I have crushing chest pain and cannot breathe"], {"Emergency"}, "en"),
    ("ctx_age_elderly", ["I am 72 years old and have fever since yesterday moderate", "No"], {"Urgent", "Emergency"}, "en"),
    ("ctx_pregnant_mild", ["I am pregnant and have mild nausea since 2 days", "No"], {"See a Doctor Soon", "Urgent"}, "en"),
    ("ctx_pregnant_em", ["I am pregnant 4 months", "I started having heavy bleeding and severe stomach pain"], {"Emergency"}, "en"),
    ("ctx_infant_em", ["My baby is 2 months old", "He has a fever of 101"], {"Emergency"}, "en"),
    ("ctx_multi_symptoms", ["I have high fever, vomiting, and abdominal pain for 2 days severe", "No"], {"Urgent", "Emergency"}, "en"),
    ("ctx_chronic_cond", ["I have diabetes and moderate foot swelling for 5 days", "No"], {"See a Doctor Soon", "Urgent"}, "en"),
    ("ctx_typo_en", ["I have a bad hedache and fevr since 3 days severe", "No"], {"Urgent", "Emergency"}, "en"),
    ("ctx_typo_ru", ["mjhe 3 din se tez bkhar or khaasi hy", "No"], {"Urgent", "Emergency", "See a Doctor Soon"}, "roman_ur"),
]

# Programmatically expand to 220+ distinct scenarios across all 4 urgencies & all 3 languages!
_EMERGENCY_PROMPTS = [
    ("en", "crushing chest pain radiating to left arm and sweating"),
    ("en", "cannot breathe and lips turning blue"),
    ("en", "sudden face drooping and slurred speech"),
    ("en", "vomiting bright red blood and fainting"),
    ("en", "brother passed out unconscious not waking up"),
    ("en", "throat is swelling after peanut allergy"),
    ("en", "pregnant 7 months with heavy bleeding"),
    ("en", "newborn baby 1 month old has high fever"),
    ("en", "I want to kill myself I cannot go on"),
    ("en", "worst headache of my life sudden confusion"),
    ("en", "having a seizure right now shaking"),
    ("en", "deep cut severe bleeding won't stop"),
    ("en", "left side numbness and unable to speak"),
    ("en", "gasping for air severe asthma attack"),
    ("en", "I want to end my life tonight"),
    ("roman_ur", "mere seene mein shadeed dard aur pasina aa raha hai"),
    ("roman_ur", "mujhe saans nahi aa rahi dam ghut raha hai"),
    ("roman_ur", "ammi ka chehra terha aur zuban larkhara rahi hai"),
    ("roman_ur", "bohat zyada khoon beh raha hai ruk nahi raha"),
    ("roman_ur", "mera bhai behosh ho gaya hai hosh nahi"),
    ("roman_ur", "gala sooj gaya hai allergy se saans band"),
    ("roman_ur", "main hamla hoon aur bohat khoon aa raha hai"),
    ("roman_ur", "2 mahine ka bacha bukhar aur doodh nahi pee raha"),
    ("roman_ur", "main khudkushi karna chahta hoon"),
    ("roman_ur", "khoon ki ulti ho rahi hai aur chakkar"),
    ("roman_ur", "achanak shadeed sar dard aur nazar band"),
    ("roman_ur", "mirgi ka daura par gaya hai abhi"),
    ("ur", "میرے سینے میں شدید درد اور دباؤ ہے"),
    ("ur", "مجھے سانس نہیں آ رہا اور ہونٹ نیلے پڑ رہے ہیں"),
    ("ur", "چہرہ ٹیڑھا ہو گیا ہے اور زبان لڑکھڑا رہی ہے"),
    ("ur", "شدید خون بہہ رہا ہے جو رک نہیں رہا"),
    ("ur", "میرا بھائی بے ہوش ہو گیا ہے"),
    ("ur", "گلا سوج گیا ہے اور سانس مشکل ہے"),
    ("ur", "حمل میں شدید خون بہہ رہا ہے"),
    ("ur", "نومولود بچے کو بخار ہے اور وہ سست ہے"),
    ("ur", "میں خودکشی کرنا چاہتا ہوں"),
    ("ur", "خون کی الٹی ہو رہی ہے"),
]

_URGENT_PROMPTS = [
    ("en", "high fever 103 for 3 days severe chills no chest pain"),
    ("en", "vomiting nonstop since yesterday severe dizziness no blood"),
    ("en", "severe earache and fever 102 since 2 days"),
    ("en", "severe stomach pain in lower right abdomen since last night"),
    ("en", "burning urination with high fever and back pain severe"),
    ("en", "twisted ankle severe swelling cannot stand since today"),
    ("en", "severe migraine 9/10 since morning with vomiting"),
    ("en", "blurred vision and painful red eye since this morning"),
    ("en", "heart racing fast palpitations since 2 hours moderate"),
    ("en", "shortness of breath when walking with cough and fever for 3 days"),
    ("en", "pregnant 6 months with fever and painful urination no bleeding"),
    ("en", "blood in urine since this morning moderate pain"),
    ("en", "75 year old with fever and weakness since yesterday"),
    ("en", "severe back pain 8/10 since yesterday"),
    ("en", "severe sore throat cannot swallow food fever 102"),
    ("roman_ur", "3 din se tez bukhar 103 aur shadeed kamzori hai"),
    ("roman_ur", "kal se lagataar ulti aur chakkar aa rahe hain shadeed"),
    ("roman_ur", "pait mein shadeed dard aur bukhar kal se"),
    ("roman_ur", "peshab mein jalan aur tez bukhar kamar dard shadeed"),
    ("roman_ur", "dil bohat tez dhadak raha hai kal se"),
    ("roman_ur", "aankh surkh aur dard hai subah se dhundla nazar"),
    ("roman_ur", "saans phool raha hai aur khansi 3 din se"),
    ("roman_ur", "main pregnant hoon aur tez bukhar hai khoon nahi"),
    ("roman_ur", "shadeed sar dard 9/10 subah se ulti ke sath"),
    ("roman_ur", "ghutnay mein shadeed chot aur sujan aaj se"),
    ("ur", "تین دن سے تیز بخار اور شدید کمزوری ہے"),
    ("ur", "کل سے مسلسل الٹیاں اور چکر آ رہے ہیں"),
    ("ur", "پیشاب میں جلن کے ساتھ تیز بخار اور کمر درد شدید ہے"),
    ("ur", "پیٹ میں شدید درد اور بخار کل سے ہے"),
    ("ur", "دل کی دھڑکن تیز ہے اور گھبراہٹ ہو رہی ہے"),
    ("ur", "آنکھ میں درد اور دھندلا نظر آ رہا ہے آج سے"),
    ("ur", "سانس پھول رہا ہے اور کھانسی تین دن سے ہے"),
    ("ur", "میں حاملہ ہوں اور بخار ہے خون نہیں آ رہا"),
]

_SEE_SOON_PROMPTS = [
    ("en", "persistent cough for 3 weeks moderate no fever"),
    ("en", "burning when peeing for 2 days moderate no fever"),
    ("en", "earache for 4 days moderate no fever"),
    ("en", "lower back pain for 2 weeks moderate no numbness"),
    ("en", "itchy rash on arms for 2 weeks moderate no fever"),
    ("en", "moderate headaches 3 times a week for 1 month"),
    ("en", "irregular periods for 3 months moderate cramps not pregnant"),
    ("en", "anxious and insomnia for 3 weeks moderate no self harm"),
    ("en", "acidity and stomach pain after meals for 2 weeks moderate"),
    ("en", "knee pain going up stairs for 2 weeks moderate"),
    ("en", "mild dizziness when turning in bed for 5 days"),
    ("en", "diarrhea 3 times a day for 5 days moderate no fever"),
    ("en", "sore throat and earache for 4 days moderate"),
    ("en", "fatigue and body aches for 2 weeks moderate"),
    ("en", "blocked nose and sinus headache for 10 days moderate"),
    ("roman_ur", "3 hafton se khansi hai darmiyana bukhar nahi"),
    ("roman_ur", "do din se peshab mein jalan hai bukhar nahi"),
    ("roman_ur", "char din se kaan mein darmiyana dard hai"),
    ("roman_ur", "do hafton se kamar mein darmiyana dard hai"),
    ("roman_ur", "do hafton se bazoon par kharish aur daane hain"),
    ("roman_ur", "ek mahine se udaasi aur neend nahi aati"),
    ("roman_ur", "do hafton se mede mein jalan aur tezabiyat hai"),
    ("roman_ur", "do hafton se ghutnay mein dard hai darmiyana"),
    ("roman_ur", "panch din se pait kharab hai bukhar nahi"),
    ("roman_ur", "char din se gala kharab aur kaan dard darmiyana"),
    ("ur", "تین ہفتوں سے کھانسی ہے لیکن بخار نہیں"),
    ("ur", "دو دن سے پیشاب میں جلن ہے بخار نہیں"),
    ("ur", "چار دن سے کان میں درمیانہ درد ہے"),
    ("ur", "دو ہفتوں سے کمر میں درد ہے"),
    ("ur", "دو ہفتوں سے بازوؤں پر خارش اور دانے ہیں"),
    ("ur", "ایک ماہ سے اداسی اور نیند کی کمی ہے"),
    ("ur", "دو ہفتوں سے معدے میں جلن اور تیزابیت ہے"),
    ("ur", "دو ہفتوں سے گھٹنے میں درمیانہ درد ہے"),
]

_SELF_CARE_PROMPTS = [
    ("en", "mild runny nose and sneezing since yesterday no fever"),
    ("en", "mild headache 2/10 since this morning no fever"),
    ("en", "slight scratchy sore throat since yesterday mild no fever"),
    ("en", "mild dry cough for 2 days no fever no breathing issue"),
    ("en", "mild stomach gas after spicy meal today no severe pain"),
    ("en", "mild tired feeling today after staying up late"),
    ("en", "mild period cramps day 1 pain 2/10 normal flow"),
    ("en", "mild itchy mosquito bite on hand today no swelling"),
    ("en", "mild muscle aches after exercise yesterday"),
    ("en", "slight cold and stuffy nose since this morning"),
    ("en", "mild headache 3/10 since yesterday without dizziness or fever"),
    ("en", "just a mild runny nose no chest pain no fever"),
    ("en", "slight fatigue since today mild"),
    ("en", "mild cough for 1 day no fever"),
    ("en", "mild sore throat for 1 day drinking fine"),
    ("roman_ur", "kal se halka zukam aur chheenkein hain bukhar nahi"),
    ("roman_ur", "subah se halka sar dard hai bukhar nahi"),
    ("roman_ur", "kal se gala thora kharab hai halka bukhar nahi"),
    ("roman_ur", "do din se halki khansi hai saans theek hai"),
    ("roman_ur", "aaj khane ke baad halki gas aur pait bhari hai"),
    ("roman_ur", "aaj halki thakawat hai neend kam hui thi"),
    ("roman_ur", "mahwari ka pehla din halka normal dard hai"),
    ("roman_ur", "haath par halki kharish hai machar ka dana"),
    ("roman_ur", "kal chalne ke baad tangon mein halka dard hai"),
    ("roman_ur", "sirf halka zukam hai seene mein dard nahi bukhar nahi"),
    ("ur", "کل سے ہلکا زکام اور چھینکیں ہیں بخار نہیں"),
    ("ur", "آج صبح سے ہلکا سر درد ہے بخار نہیں"),
    ("ur", "کل سے گلے میں ہلکی خراش ہے بخار نہیں"),
    ("ur", "دو دن سے ہلکی کھانسی ہے سانس ٹھیک ہے"),
    ("ur", "آج کھانے کے بعد ہلکی بدہضمی ہے"),
    ("ur", "آج ہلکی تھکاوٹ ہے بخار نہیں"),
    ("ur", "ماہواری کے پہلے دن معمول کا ہلکا درد ہے"),
    ("ur", "مچھر کے کاٹنے سے ہاتھ پر ہلکی خارش ہے"),
    ("ur", "صرف ہلکا زکام ہے سینے میں درد نہیں اور بخار نہیں"),
    ("ur", "کل ورزش کے بعد جسم میں ہلکا درد ہے"),
]

# Additional mixed-language, typo, and multi-turn scenarios to push well past 200 scenarios
_EXTRA_MIXED = [
    ("mix_01", ["I have halka bukhar since today mild", "No"], {"Self-Care", "See a Doctor Soon"}, None),
    ("mix_02", ["Mujhe mild headache hai since yesterday", "No"], {"Self-Care", "See a Doctor Soon"}, None),
    ("mix_03", ["Chest pain severe aur pasina aa raha"], {"Emergency"}, None),
    ("mix_04", ["Baby 2 months ko fever hai"], {"Emergency"}, None),
    ("mix_05", ["Pregnant hun and heavy bleeding started"], {"Emergency"}, None),
    ("mix_06", ["Stomach pain since 3 days moderate", "No"], {"See a Doctor Soon", "Urgent"}, None),
    ("mix_07", ["Earache for 4 days", "Moderate", "No"], {"See a Doctor Soon", "Urgent"}, None),
    ("mix_08", ["Sore throat since morning", "Mild", "No"], {"Self-Care", "See a Doctor Soon"}, None),
    ("mix_09", ["Cough for 2 weeks", "Moderate", "No"], {"See a Doctor Soon", "Urgent"}, None),
    ("mix_10", ["Back pain for 1 week", "Moderate", "No"], {"See a Doctor Soon", "Urgent"}, None),
    ("mix_11", ["Fever 103", "For 3 days", "Severe", "No"], {"Urgent", "Emergency"}, None),
    ("mix_12", ["Dizziness", "Since yesterday", "Mild", "No"], {"Self-Care", "See a Doctor Soon"}, None),
    ("mix_13", ["Rash on hand", "For 10 days", "Moderate", "No"], {"See a Doctor Soon", "Urgent"}, None),
    ("mix_14", ["Vomiting", "Since last night", "Severe", "No"], {"Urgent", "Emergency"}, None),
    ("mix_15", ["Nausea", "Since this morning", "Mild", "No"], {"Self-Care", "See a Doctor Soon"}, None),
    ("mix_16", ["Headache", "Kal se", "Halka", "Nahi"], {"Self-Care", "See a Doctor Soon"}, None),
    ("mix_17", ["Bukhar", "3 din se", "Tez", "Nahi"], {"Urgent", "Emergency", "See a Doctor Soon"}, None),
    ("mix_18", ["Khansi", "2 din se", "Halki", "Nahi"], {"Self-Care", "See a Doctor Soon"}, None),
    ("mix_19", ["Pait dard", "Kal se", "Darmiyana", "Nahi"], {"See a Doctor Soon", "Urgent"}, None),
    ("mix_20", ["Kamar dard", "1 hafte se", "Darmiyana", "Nahi"], {"See a Doctor Soon", "Urgent"}, None),
    ("mix_21", ["سر درد", "آج صبح سے", "ہلکا", "نہیں"], {"Self-Care", "See a Doctor Soon"}, "ur"),
    ("mix_22", ["بخار", "3 دن سے", "شدید", "نہیں"], {"Urgent", "Emergency"}, "ur"),
    ("mix_23", ["کھانسی", "2 دن سے", "ہلکی", "نہیں"], {"Self-Care", "See a Doctor Soon"}, "ur"),
    ("mix_24", ["پیٹ درد", "کل سے", "درمیانہ", "نہیں"], {"See a Doctor Soon", "Urgent"}, "ur"),
    ("mix_25", ["زکام", "کل سے", "ہلکا", "نہیں"], {"Self-Care", "See a Doctor Soon"}, "ur"),
    ("mix_26", ["I have body aches since yesterday mild", "No"], {"Self-Care", "See a Doctor Soon"}, "en"),
    ("mix_27", ["I have joint pain for 2 weeks moderate", "No"], {"See a Doctor Soon", "Urgent"}, "en"),
    ("mix_28", ["My ear hurts since 3 days moderate", "No"], {"See a Doctor Soon", "Urgent"}, "en"),
    ("mix_29", ["I have blurred vision since this morning severe"], {"Urgent", "Emergency"}, "en"),
    ("mix_30", ["I feel very anxious and stressed for a month moderate no self harm", "No"], {"See a Doctor Soon", "Urgent"}, "en"),
    ("mix_31", ["Runny nose", "Since today", "Mild", "No"], {"Self-Care"}, "en"),
    ("mix_32", ["Headache", "Since this morning", "2/10", "No"], {"Self-Care"}, "en"),
    ("mix_33", ["Sore throat", "Since yesterday", "Mild", "No"], {"Self-Care"}, "en"),
    ("mix_34", ["Fatigue", "Since today", "Mild", "No"], {"Self-Care"}, "en"),
    ("mix_35", ["Diarrhea", "For 5 days", "Moderate", "No"], {"See a Doctor Soon", "Urgent"}, "en"),
]

for idx, (lang, msg) in enumerate(_EMERGENCY_PROMPTS, 1):
    SCENARIOS.append((f"em_{idx:02d}_{lang}", [msg], {"Emergency"}, lang))

for idx, (lang, msg) in enumerate(_URGENT_PROMPTS, 1):
    SCENARIOS.append((f"ur_{idx:02d}_{lang}", [msg, "No"], {"Urgent", "Emergency"}, lang))

for idx, (lang, msg) in enumerate(_SEE_SOON_PROMPTS, 1):
    SCENARIOS.append((f"sd_{idx:02d}_{lang}", [msg, "No"], {"See a Doctor Soon", "Urgent"}, lang))

for idx, (lang, msg) in enumerate(_SELF_CARE_PROMPTS, 1):
    # Critical check: ordinary mild complaints must NEVER be over-triaged to Emergency!
    SCENARIOS.append((f"sc_{idx:02d}_{lang}", [msg, "No"], {"Self-Care", "See a Doctor Soon"}, lang))

SCENARIOS.extend(_EXTRA_MIXED)


def test_at_least_200_chat_scenarios_defined():
    assert len(SCENARIOS) >= 200, f"Expected >= 200 chat scenarios, got {len(SCENARIOS)}"


@pytest.mark.parametrize("name,turns,expected_urgencies,expected_lang", SCENARIOS, ids=[s[0] for s in SCENARIOS])
def test_chat_scenario(name: str, turns: list[str], expected_urgencies: set[str] | None, expected_lang: str | None):
    outputs = run_dialogue(turns)
    final = outputs[-1]
    assert isinstance(final["reply"], str) and len(final["reply"].strip()) > 10

    if expected_urgencies is not None:
        assert final["urgency"] in VALID_URGENCIES, f"[{name}] Expected valid urgency, got {final['urgency']}"
        assert final["urgency"] in expected_urgencies, (
            f"[{name}] Got urgency={final['urgency']}, expected one of {expected_urgencies}"
        )
        assert final["triage_summary"].get("reason")
        assert len(final["triage_summary"].get("next_steps") or []) >= 1
        assert len(final["triage_summary"].get("warning_signs") or []) >= 1

    if expected_lang is not None:
        assert final["language"] == expected_lang


def test_never_repeats_answered_followup_question():
    outputs = run_dialogue(["I have a headache", "Since yesterday", "Mild", "No"])
    asked_slots = [o["asked_slot"] for o in outputs if o.get("asked_slot")]
    assert len(asked_slots) == len(set(asked_slots)), f"Repeated follow-up slot: {asked_slots}"


def test_pii_redaction_strips_sensitive_identifiers():
    raw = "Hi I am Eman Fatima, email eman@example.com, phone +92-300-1234567, CNIC 61101-1234567-2, id 123e4567-e89b-12d3-a456-426614174000."
    cleaned = redact_pii(raw, patient_name="Eman Fatima")
    assert "Eman" not in cleaned and "Fatima" not in cleaned
    assert "eman@example.com" not in cleaned
    assert "300-1234567" not in cleaned
    assert "61101-1234567-2" not in cleaned
    assert "123e4567" not in cleaned
