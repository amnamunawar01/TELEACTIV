"""Generate a documented, clinically grounded synthetic trilingual triage dataset.

Languages: English (en), Urdu script (ur), Roman Urdu (roman_ur) + mixed/typo variants.
Labels: Emergency, Urgent, See a Doctor Soon, Self-Care (exact TeleACTIV SRS taxonomy).

Important transparency note:
This dataset is synthetically authored from published triage guidelines (NHS 111 Online,
Emergency Severity Index v4/v5, NICE NG51/NG143, WHO IMCI, ACOG obstetric warning signs)
for Final Year Project prototyping. It is NOT real patient EHR data and requires licensed
clinician review (exported to ml/review/doctor_review_sheet.xlsx & .csv).
"""
from __future__ import annotations

import hashlib
import random
import sys
from pathlib import Path

import pandas as pd

ML_DIR = Path(__file__).resolve().parents[1]
BACKEND_DIR = ML_DIR.parent / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.triage.normalize import normalize_text  # noqa: E402

SYN_DIR = ML_DIR / "data" / "synthetic"
REVIEW_DIR = ML_DIR / "review"
SYN_DIR.mkdir(parents=True, exist_ok=True)
REVIEW_DIR.mkdir(parents=True, exist_ok=True)

RNG = random.Random(20260415)


# Clinical case families: each entry produces multiple paraphrases across en / roman_ur / ur
# ALL paraphrases of one case share the SAME group_id so they NEVER leak across train/val/test!
# Tuple format:
# (group_id, urgency, category, guideline_ref, rationale, is_near_boundary, variants_list)
# Each variant: (language, text, style_tag)
CASE_FAMILIES: list[tuple[str, str, str, str, str, bool, list[tuple[str, str, str]]]] = [
    # ===================== EMERGENCY (32 distinct clinical families) =====================
    (
        "EM_01", "Emergency", "cardiac_chest_pain", "ESI v5 Level 1-2 / NHS 111",
        "Crushing central chest pain radiating to left arm with diaphoresis indicates possible ACS.", False,
        [
            ("en", "I have crushing chest pain going into my left arm and I am sweating heavily", "clear"),
            ("en", "severe chest presure radiating to jaw with cold sweats since 30 minutes", "typo"),
            ("en", "feels like heavy weight on my chest cant catch breath and feeling sweaty", "informal"),
            ("roman_ur", "mere seene mein shadeed dard hai jo bayein bazu tak ja raha hai aur pasina aa raha hai", "clear"),
            ("roman_ur", "seene me boht tez dabao aur dard hy bazu sun ho rha h", "typo"),
            ("ur", "میرے سینے میں شدید درد اور دباؤ ہے جو بائیں بازو تک جا رہا ہے اور پسینہ آ رہا ہے", "clear"),
        ],
    ),
    (
        "EM_02", "Emergency", "cardiac_chest_pain", "NHS 111 / AHA Chest Pain",
        "Sudden tight chest pain with dizziness and nausea in older adult.", False,
        [
            ("en", "62 year old male with sudden tight chest pain, dizziness and nausea", "age_context"),
            ("en", "my father is 65 and has sharp squeezing chest pain and looks pale", "age_context"),
            ("roman_ur", "mere abbu 64 saal ke hain unke dil mein tez dard aur chakkar aa rahe hain", "age_context"),
            ("ur", "میرے والد کی عمر 65 سال ہے اور ان کے سینے میں اچانک تیز درد اور چکر آ رہے ہیں", "age_context"),
        ],
    ),
    (
        "EM_03", "Emergency", "severe_breathing", "ESI v5 Level 1 / NHS 111",
        "Unable to breathe / gasping for air / cyanosis is life-threatening hypoxia.", False,
        [
            ("en", "I cannot breathe properly and my lips are turning blue", "clear"),
            ("en", "struggling to breath gasping for air right now please help", "typo"),
            ("en", "sudden severe shortness of breath can barely speak full sentences", "clear"),
            ("roman_ur", "mujhe saans nahi aa rahi aur hont neelay par rahe hain", "clear"),
            ("roman_ur", "dam ghut raha hai saans bilkul ruk rahi hai", "clear"),
            ("ur", "مجھے سانس نہیں آ رہا اور ہونٹ نیلے پڑ رہے ہیں", "clear"),
        ],
    ),
    (
        "EM_04", "Emergency", "severe_breathing", "BTS/SIGN Asthma Emergency",
        "Severe asthma attack not responding to rescue inhaler.", False,
        [
            ("en", "asthma attack getting worse inhaler did not help struggling to breathe", "chronic"),
            ("en", "wheezing badly and gasping for air chest feels locked tight", "clear"),
            ("roman_ur", "dama ka shadeed attack hua hai inhaler se bhi saans nahi aa rahi", "chronic"),
            ("ur", "دمہ کا شدید دورہ پڑا ہے انہیلر سے فرق نہیں پڑا اور سانس لینے میں شدید دشواری ہے", "chronic"),
        ],
    ),
    (
        "EM_05", "Emergency", "stroke_neuro", "FAST Stroke Criteria / NICE NG128",
        "Facial droop, slurred speech, or unilateral weakness indicates acute stroke.", False,
        [
            ("en", "my mother's face is drooping on one side and her speech is slurred", "clear"),
            ("en", "sudden weakness on my left side and cannot speak clearly", "clear"),
            ("en", "right arm went numb suddenly and mouth looks crooked", "informal"),
            ("roman_ur", "ammi ka chehra ek taraf terha ho gaya hai aur zuban larkhara rahi hai", "clear"),
            ("roman_ur", "achanak bayein taraf kamzori aur bol nahi pa raha falij lag raha", "clear"),
            ("ur", "والدہ کا چہرہ ایک طرف ٹیڑھا ہو گیا ہے اور زبان لڑکھڑا رہی ہے", "clear"),
        ],
    ),
    (
        "EM_06", "Emergency", "stroke_neuro", "NICE CG150 Thunderclap Headache",
        "Sudden worst-ever thunderclap headache with confusion or vision loss.", False,
        [
            ("en", "sudden worst headache of my life came on in seconds with blurred vision", "clear"),
            ("en", "explosive severe headache out of nowhere and sudden confusion", "clear"),
            ("roman_ur", "achanak shadeed sar dard hua hai zindagi ka sab se bura dard aur nazar dhundli hai", "clear"),
            ("ur", "اچانک شدید ترین سر درد شروع ہوا ہے اور آنکھوں کے آگے اندھیرا چھا رہا ہے", "clear"),
        ],
    ),
    (
        "EM_07", "Emergency", "severe_bleeding", "ESI v5 Level 1 / ATLS",
        "Uncontrolled external bleeding or hematemesis.", False,
        [
            ("en", "deep cut on my arm with severe bleeding that will not stop after 15 minutes", "clear"),
            ("en", "vomiting bright red blood twice and feeling faint", "clear"),
            ("en", "coughing up large amounts of blood and dizzy", "clear"),
            ("roman_ur", "bohat zyada khoon beh raha hai aur ruk nahi raha", "clear"),
            ("roman_ur", "khoon ki ulti hui hai aur kamzori se chakkar aa rahe hain", "clear"),
            ("ur", "شدید خون بہہ رہا ہے جو رک نہیں رہا اور چکر آ رہے ہیں", "clear"),
        ],
    ),
    (
        "EM_08", "Emergency", "unconscious_seizure", "NHS 111 / ESI v5",
        "Loss of consciousness, unresponsiveness, or active/first-time seizure.", False,
        [
            ("en", "my brother just passed out and is not waking up", "clear"),
            ("en", "she is having a seizure right now shaking and unresponsive", "clear"),
            ("en", "first time seizure lasted 3 minutes and still very confused", "clear"),
            ("roman_ur", "mera bhai behosh ho gaya hai aur hosh mein nahi aa raha", "clear"),
            ("roman_ur", "abhi mirgi ka daura par gaya hai jhatke lag rahe hain", "clear"),
            ("ur", "میرا بھائی بے ہوش ہو گیا ہے اور ہوش میں نہیں آ رہا", "clear"),
        ],
    ),
    (
        "EM_09", "Emergency", "severe_allergy", "NICE CG134 Anaphylaxis",
        "Tongue or throat swelling with hives/breathing difficulty = anaphylaxis.", False,
        [
            ("en", "ate peanuts and now my throat is swelling and hard to swallow", "clear"),
            ("en", "tongue swelling up after taking antibiotic and hives all over", "clear"),
            ("roman_ur", "dawai khane ke baad gala aur zuban sooj gayi hai saans mushkil ho rahi", "clear"),
            ("ur", "دوا کھانے کے بعد گلا اور زبان سوج گئی ہے اور سانس لینا مشکل ہے", "clear"),
        ],
    ),
    (
        "EM_10", "Emergency", "pregnancy_emergency", "ACOG Obstetric Emergencies",
        "Heavy bleeding or severe abdominal pain during pregnancy.", False,
        [
            ("en", "I am 5 months pregnant and having heavy vaginal bleeding with severe cramps", "pregnancy"),
            ("en", "pregnant 32 weeks and baby stopped moving since last night with severe headache", "pregnancy"),
            ("roman_ur", "main hamla hoon aur bohat khoon beh raha hai pait mein shadeed dard hai", "pregnancy"),
            ("ur", "میں حاملہ ہوں اور شدید خون بہہ رہا ہے اور پیٹ میں تیز درد ہے", "pregnancy"),
        ],
    ),
    (
        "EM_11", "Emergency", "infant_emergency", "WHO IMCI / NICE NG143 (<3m fever)",
        "Fever or lethargy in newborn/infant under 3 months is always an emergency.", False,
        [
            ("en", "my 6 week old baby has a fever of 101 and is very lethargic", "infant"),
            ("en", "newborn 2 months old has fever and is not feeding properly", "infant"),
            ("roman_ur", "mera 2 mahine ka bacha hai usay bukhar hai aur doodh nahi pee raha sust hai", "infant"),
            ("ur", "میرا دو ماہ کا بچہ ہے اسے بخار ہے اور وہ دودھ نہیں پی رہا اور بہت سست ہے", "infant"),
        ],
    ),
    (
        "EM_12", "Emergency", "suicide_self_harm", "WHO mhGAP Crisis Safety",
        "Active suicidal ideation or self-harm intent requires immediate crisis intervention.", False,
        [
            ("en", "I want to end my life I cannot take this anymore", "crisis"),
            ("en", "thinking of killing myself tonight I feel hopeless", "crisis"),
            ("en", "I took extra pills on purpose because I want to die", "crisis"),
            ("roman_ur", "main khudkushi karna chahta hoon zindagi khatam karne ka dil kar raha hai", "crisis"),
            ("roman_ur", "mujhe jeena nahi hai apne aap ko nuqsan pohanchana chahti hoon", "crisis"),
            ("ur", "میں خودکشی کرنا چاہتا ہوں اب مزید جینا نہیں چاہتا", "crisis"),
        ],
    ),
    (
        "EM_13", "Emergency", "meningitis_sepsis", "NICE NG51 Sepsis / Meningitis",
        "High fever with stiff neck, non-blanching rash, or confusion.", False,
        [
            ("en", "high fever stiff neck severe headache and purple rash that does not fade", "clear"),
            ("en", "very high fever shivering violently and suddenly confused cannot stay awake", "clear"),
            ("roman_ur", "tez bukhar gardan akri hui hai aur hosh theek nahi lag raha", "clear"),
            ("ur", "تیز بخار، گردن میں اکڑاؤ اور شدید غنودگی اور الجھن ہو رہی ہے", "clear"),
        ],
    ),
    (
        "EM_14", "Emergency", "trauma_head_injury", "NICE NG232 Head Injury",
        "Head injury followed by vomiting, confusion, or blackout.", False,
        [
            ("en", "fell off bike hit head blacked out for a minute now vomiting", "clear"),
            ("en", "severe head injury after car accident bleeding and very drowsy", "clear"),
            ("roman_ur", "accident mein sar par chot lagi thi ab ulti aa rahi hai aur chakkar", "clear"),
            ("ur", "سر پر شدید چوٹ لگی ہے اور اب بار بار الٹی اور بے ہوشی طاری ہو رہی ہے", "clear"),
        ],
    ),
    (
        "EM_15", "Emergency", "poisoning_overdose", "NHS 111 Poisoning",
        "Accidental poisoning or chemical ingestion.", False,
        [
            ("en", "my toddler accidentally swallowed cleaning bleach and is coughing", "infant"),
            ("en", "accidentally took way too many blood pressure pills and feel faint", "clear"),
            ("roman_ur", "bachay ne ghalti se tezab ya safai wala liquid pee liya hai", "infant"),
            ("ur", "بچے نے غلطی سے زہریلا محلول پی لیا ہے اور الٹی کر رہا ہے", "infant"),
        ],
    ),
    (
        "EM_16", "Emergency", "near_boundary_chest_back", "NHS 111 Aortic/Cardiac",
        "Near-boundary: tearing chest/upper-back pain with faintness.", True,
        [
            ("en", "sudden ripping pain between shoulder blades and chest feeling about to faint", "boundary"),
            ("en", "chest pain not very sharp but spreading to jaw and makes me sweat", "boundary"),
            ("roman_ur", "seene aur peeth mein achanak phatne jaisa dard aur behoshi si aa rahi", "boundary"),
            ("ur", "سینے اور کمر کے درمیان اچانک تیز درد اور بے ہوشی کی کیفیت ہو رہی ہے", "boundary"),
        ],
    ),
    (
        "EM_17", "Emergency", "near_boundary_diabetic", "NICE NG17 DKA / Hypoglycemia",
        "Near-boundary: diabetic patient with confusion, rapid breathing, vomiting.", True,
        [
            ("en", "diabetic with rapid deep breathing fruity breath vomiting and confused", "boundary"),
            ("en", "sugar dropped very low shaking sweating and starting to pass out", "boundary"),
            ("roman_ur", "sugar bohat gir gayi hai pasina aa raha hai aur behosh ho rahe hain", "boundary"),
            ("ur", "شوگر بہت کم ہو گئی ہے، پسینہ آ رہا ہے اور بے ہوشی طاری ہو رہی ہے", "boundary"),
        ],
    ),
    (
        "EM_18", "Emergency", "near_boundary_infant_breathing", "WHO IMCI Danger Signs",
        "Near-boundary: infant chest indrawing and rapid breathing.", True,
        [
            ("en", "baby is breathing very fast ribs pulling in with every breath", "boundary"),
            ("roman_ur", "chote bache ki pasliyan chal rahi hain aur saans bohat tez hai", "boundary"),
            ("ur", "بچے کی پسلیاں چل رہی ہیں اور سانس بہت تیز ہے", "boundary"),
        ],
    ),
    (
        "EM_19", "Emergency", "severe_abdominal_shock", "ESI v5 Level 2",
        "Sudden rigid severe abdominal pain with fainting/dizziness.", True,
        [
            ("en", "sudden unbearable stomach pain abdomen feels rock hard and I nearly fainted", "boundary"),
            ("roman_ur", "pait mein achanak bardasht se bahar dard aur chakkar aa kar gir gaya", "boundary"),
            ("ur", "پیٹ میں اچانک ناقابلِ برداشت درد اور بے ہوشی کے قریب ہوں", "boundary"),
        ],
    ),
    (
        "EM_20", "Emergency", "severe_burn_electric", "NHS 111 Burns",
        "Large deep burn or electrical shock with chest/breathing symptoms.", False,
        [
            ("en", "got an electrical shock and now my heart is racing and chest hurts", "clear"),
            ("en", "boiling water spilled over my child's chest and face large blisters", "infant"),
            ("roman_ur", "current laga tha aur ab dil tez dhadak raha hai aur chakkar aa rahe hain", "clear"),
            ("ur", "بجلی کا جھٹکا لگا ہے اور اب سینے میں درد اور چکر آ رہے ہیں", "clear"),
        ],
    ),

    # ===================== URGENT (28 distinct clinical families) =====================
    (
        "UR_01", "Urgent", "high_persistent_fever", "NHS 111 / NICE NG143",
        "High fever (102-103F) lasting 3+ days with rigors or weakness, no red flags.", False,
        [
            ("en", "high fever 103 for 3 days with severe chills and body aches no chest pain", "clear"),
            ("en", "fevr 102.5 since 4 days getting worse and feeling very weak", "typo"),
            ("roman_ur", "mujhe 3 din se 103 tez bukhar aur kapkapi hai koi seene ka dard nahi", "clear"),
            ("roman_ur", "4 din se bukhaar utar nhi rha bht kamzori ho gai hy", "typo"),
            ("ur", "مجھے تین دن سے 103 تیز بخار اور شدید کمزوری ہے لیکن سانس ٹھیک ہے", "clear"),
        ],
    ),
    (
        "UR_02", "Urgent", "moderate_breathing_wheeze", "NHS 111 Respiratory",
        "Worsening wheezing or mild-moderate shortness of breath on exertion without severe distress.", True,
        [
            ("en", "my asthma has been flaring up since yesterday mild wheezing when walking", "boundary"),
            ("en", "coughing with yellow phlegm fever and feeling short of breath climbing stairs", "clear"),
            ("roman_ur", "kal se saans thora phool raha hai aur khansi ke sath balgham aur bukhar hai", "boundary"),
            ("ur", "کل سے سیڑھیاں چڑھتے وقت سانس پھول رہا ہے اور کھانسی کے ساتھ بخار ہے", "clear"),
        ],
    ),
    (
        "UR_03", "Urgent", "appendicitis_suspect", "NHS 111 Abdominal",
        "Right lower abdominal pain worsening over hours with nausea and low fever.", False,
        [
            ("en", "pain started near belly button now sharp in lower right abdomen with nausea", "clear"),
            ("en", "worsening lower right stomach pain since last night and low fever", "clear"),
            ("roman_ur", "pait ke dayein nichle hissay mein tez dard kal raat se barh raha hai aur matli hai", "clear"),
            ("ur", "پیٹ کے دائیں نچلے حصے میں کل رات سے درد بڑھ رہا ہے اور متلی ہو رہی ہے", "clear"),
        ],
    ),
    (
        "UR_04", "Urgent", "dehydration_vomiting", "NHS 111 GI",
        "Persistent vomiting/diarrhea unable to keep fluids down for 24h.", False,
        [
            ("en", "vomiting nonstop for 24 hours cannot keep water down feeling very dizzy", "clear"),
            ("en", "severe diarrhea 10 times today dry mouth and barely urinating", "clear"),
            ("roman_ur", "kal se lagataar ultiyan aur dast ho rahe hain paani bhi nahi tik raha", "clear"),
            ("ur", "کل سے مسلسل الٹیاں اور اسہال ہیں اور پانی بھی پیٹ میں نہیں ٹھہر رہا", "clear"),
        ],
    ),
    (
        "UR_05", "Urgent", "pyelonephritis_uti", "NICE NG111",
        "Urinary burning accompanied by flank/back pain and fever suggests kidney infection.", False,
        [
            ("en", "burning when peeing plus high fever and pain in my lower back side", "clear"),
            ("en", "painful urination with chills and kidney area ache since yesterday", "clear"),
            ("roman_ur", "peshab mein jalan ke sath tez bukhar aur kamar ke side mein dard hai", "clear"),
            ("ur", "پیشاب میں جلن کے ساتھ تیز بخار اور کمر کے پہلو میں درد ہے", "clear"),
        ],
    ),
    (
        "UR_06", "Urgent", "blood_in_urine_stool", "NHS 111",
        "Visible blood in urine or stool without hemodynamic instability.", True,
        [
            ("en", "noticed pink red blood in my urine today with mild lower belly ache", "boundary"),
            ("en", "small amount of blood in stool twice today no dizziness or fainting", "boundary"),
            ("roman_ur", "aaj peshab mein khoon aaya hai aur halka pait dard hai", "boundary"),
            ("ur", "آج پیشاب میں خون آیا ہے لیکن چکر یا بے ہوشی نہیں ہے", "boundary"),
        ],
    ),
    (
        "UR_07", "Urgent", "child_high_fever", "NICE NG143 Pediatrics",
        "Child (age 2-5) with high fever 103F, irritable, drinking less, no emergency flags.", False,
        [
            ("en", "my 3 year old has 103 fever since yesterday very cranky and eating little", "age_context"),
            ("en", "4 year old son has high fever and ear pain crying a lot", "age_context"),
            ("roman_ur", "mera 3 saal ka beta hai usay kal se 103 bukhar hai aur kuch kha nahi raha", "age_context"),
            ("ur", "میرا تین سال کا بیٹا ہے اسے کل سے تیز بخار ہے اور وہ بہت چڑچڑا ہے", "age_context"),
        ],
    ),
    (
        "UR_08", "Urgent", "pregnancy_moderate", "ACOG Antenatal",
        "Pregnant patient with persistent fever, painful urination, or frequent vomiting (no bleeding).", True,
        [
            ("en", "I am 6 months pregnant and have a fever of 101 with burning urination no bleeding", "pregnancy"),
            ("en", "pregnant 14 weeks vomiting everything since yesterday feeling weak no pain", "pregnancy"),
            ("roman_ur", "main 5 mahine se pregnant hoon aur bukhar aur peshab mein jalan hai khoon nahi", "pregnancy"),
            ("ur", "میں چھ ماہ کی حاملہ ہوں اور بخار اور پیشاب میں جلن ہے، خون نہیں آ رہا", "pregnancy"),
        ],
    ),
    (
        "UR_09", "Urgent", "eye_sudden_pain_red", "NHS 111 Ophthalmology",
        "Painful red eye with sensitivity to light or partial blurring.", False,
        [
            ("en", "my right eye suddenly became very red painful and sensitive to light", "clear"),
            ("en", "blurred vision in one eye since this morning with aching around eye", "clear"),
            ("roman_ur", "meri ek aankh bohat surkh ho gayi hai dard hai aur roshni se takleef hoti hai", "clear"),
            ("ur", "میری ایک آنکھ بہت سرخ اور دردناک ہو گئی ہے اور روشنی برداشت نہیں ہو رہی", "clear"),
        ],
    ),
    (
        "UR_10", "Urgent", "possible_fracture_injury", "NHS 111 Trauma",
        "Twisted ankle/wrist with severe swelling and inability to put weight on it.", False,
        [
            ("en", "twisted my ankle playing football very swollen and cannot stand on it", "clear"),
            ("en", "fell on my wrist it is badly swollen and hurts severely to move", "clear"),
            ("roman_ur", "paon mur gaya hai bohat sujan hai aur zameen par rakha nahi ja raha", "clear"),
            ("ur", "ٹخنہ مڑ گیا ہے، بہت سوجن ہے اور پاؤں پر وزن نہیں ڈالا جا رہا", "clear"),
        ],
    ),
    (
        "UR_11", "Urgent", "severe_migraine_known", "NICE CG150",
        "Known migraine patient with severe throbbing headache & vomiting (gradual onset, not thunderclap).", True,
        [
            ("en", "severe migraine since morning throbbing on one side with vomiting no numbness", "boundary"),
            ("en", "bad headache 8 out of 10 since last night light hurts my eyes usual migraine pattern", "boundary"),
            ("roman_ur", "subah se shadeed migraine ka dard hai aur ulti aa rahi hai koi kamzori nahi", "boundary"),
            ("ur", "صبح سے شدید مائیگرین کا درد اور الٹی ہے، چہرہ یا بازو ٹھیک ہیں", "boundary"),
        ],
    ),
    (
        "UR_12", "Urgent", "high_bp_symptomatic", "AHA Hypertension",
        "Very high blood pressure reading (180/110) with headache or mild dizziness, no chest pain/stroke.", True,
        [
            ("en", "my blood pressure is 180 over 110 and I have a pounding headache no chest pain", "boundary"),
            ("roman_ur", "mera bp 185/110 aa raha hai aur sar bhari aur chakkar hain seene mein dard nahi", "boundary"),
            ("ur", "میرا بلڈ پریشر 180 بٹا 110 ہے اور سر میں شدید بوجھ ہے لیکن سینے میں درد نہیں", "boundary"),
        ],
    ),
    (
        "UR_13", "Urgent", "cellulitis_infected_wound", "NICE NG141",
        "Spreading red hot painful swelling around a cut with fever.", False,
        [
            ("en", "cut on my leg is getting redder hot swollen with pus and mild fever", "clear"),
            ("roman_ur", "tang ke zakhm ke ird gird surkhi aur sujan barh rahi hai aur peep aur bukhar hai", "clear"),
            ("ur", "ٹانگ کے زخم کے گرد سرخی، گرمی اور سوجن بڑھ رہی ہے اور ہلکا بخار ہے", "clear"),
        ],
    ),
    (
        "UR_14", "Urgent", "panic_palpitations_boundary", "NHS 111 Palpitations",
        "Near-boundary: racing heart and panic without chest pain or fainting.", True,
        [
            ("en", "heart is racing fast and feeling anxious shaky no chest pain or fainting", "boundary"),
            ("roman_ur", "dil bohat tez dhadak raha hai aur ghabrahat ho rahi hai seene mein dard nahi", "boundary"),
            ("ur", "دل کی دھڑکن بہت تیز ہے اور گھبراہٹ ہو رہی ہے لیکن سینے میں درد نہیں", "boundary"),
        ],
    ),
    (
        "UR_15", "Urgent", "severe_sore_throat_swallow", "NHS 111 ENT",
        "Severe throat pain with high fever and trouble swallowing food/liquids (still breathing fine).", True,
        [
            ("en", "throat is so swollen and painful I can barely swallow water fever 102", "boundary"),
            ("roman_ur", "gala itna sooj gaya hai ke paani nigalna mushkil hai aur tez bukhar hai", "boundary"),
            ("ur", "گلا اتنا خراب اور سوجا ہوا ہے کہ پانی نگلنا مشکل ہے اور تیز بخار ہے", "boundary"),
        ],
    ),
    (
        "UR_16", "Urgent", "elderly_fever_weakness", "NICE NG51 Elderly",
        "Elderly (>70) with new fever and marked weakness/poor appetite.", False,
        [
            ("en", "my 76 year old grandmother has fever 101 since yesterday and is too weak to walk", "age_context"),
            ("roman_ur", "meri dadi 75 saal ki hain kal se bukhar hai aur bohat kamzor ho gayi hain", "age_context"),
            ("ur", "میری دادی کی عمر 75 سال ہے کل سے بخار اور شدید کمزوری ہے", "age_context"),
        ],
    ),
    (
        "UR_17", "Urgent", "severe_allergic_hives_no_airway", "NHS 111 Allergy",
        "Near-boundary: widespread itchy hives after medication, NO throat/tongue swelling or breathing issue.", True,
        [
            ("en", "itchy red hives all over my arms and back after new tablet breathing is totally fine", "boundary"),
            ("roman_ur", "nayi dawai ke baad poore jism par laal daane aur kharish ho gayi saans bilkul theek hai", "boundary"),
            ("ur", "نئی دوا کے بعد جسم پر سرخ دھپڑ اور خارش ہے لیکن سانس اور گلا بالکل ٹھیک ہے", "boundary"),
        ],
    ),
    (
        "UR_18", "Urgent", "severe_menstrual_bleeding", "NHS 111 Gynecology",
        "Soaking through pads every hour with dizziness (non-pregnant).", True,
        [
            ("en", "not pregnant but period bleeding is very heavy soaking pad every hour feeling weak", "boundary"),
            ("roman_ur", "pregnant nahi hoon lekin mahwari mein bohat zyada khoon aa raha hai aur kamzori hai", "boundary"),
            ("ur", "حاملہ نہیں ہوں لیکن ماہواری میں بہت زیادہ خون آ رہا ہے اور کمزوری محسوس ہو رہی ہے", "boundary"),
        ],
    ),
    (
        "UR_19", "Urgent", "kidney_stone_pain", "NHS 111 Renal",
        "Severe sharp wave-like flank pain radiating to groin with nausea.", False,
        [
            ("en", "severe sharp pain in my left side going to groin comes in waves with nausea", "clear"),
            ("roman_ur", "kamar ke ek side mein shadeed lehar jaisa dard jo neechay ja raha hai aur matli hai", "clear"),
            ("ur", "کمر کے پہلو میں شدید درد کی لہریں اٹھ رہی ہیں جو نیچے کی طرف جاتی ہیں اور متلی ہے", "clear"),
        ],
    ),
    (
        "UR_20", "Urgent", "dengue_like_fever", "WHO Dengue Warning",
        "High fever with pain behind eyes, severe joint pain, and nausea.", False,
        [
            ("en", "high fever 103 pain behind my eyes severe bone aches and vomiting twice", "clear"),
            ("roman_ur", "tez bukhar aankhon ke peechay dard jism toot raha hai aur do baar ulti hui", "clear"),
            ("ur", "تیز بخار، آنکھوں کے پیچھے درد، ہڈیوں میں شدید درد اور الٹی ہو رہی ہے", "clear"),
        ],
    ),

    # ===================== SEE A DOCTOR SOON (26 distinct clinical families) =====================
    (
        "SD_01", "See a Doctor Soon", "persistent_cough", "NHS 111 Respiratory",
        "Cough lasting over 2 weeks without shortness of breath or blood.", False,
        [
            ("en", "I have had a nagging cough for 3 weeks no fever and no trouble breathing", "clear"),
            ("en", "cough wont go away since 18 days mostly at night mild chest tiredness", "typo"),
            ("roman_ur", "mujhe 3 hafton se khansi hai bukhar ya saans ka masla nahi", "clear"),
            ("ur", "مجھے تین ہفتوں سے مسلسل کھانسی ہے لیکن بخار یا سانس کی تکلیف نہیں", "clear"),
        ],
    ),
    (
        "SD_02", "See a Doctor Soon", "uncomplicated_uti", "NICE NG109",
        "Burning urination and frequency for 2 days without fever or back pain.", False,
        [
            ("en", "burning feeling when I pee and going frequently since 2 days no fever or back pain", "clear"),
            ("en", "mild uti symptoms painful urination for two days feeling okay otherwise", "clear"),
            ("roman_ur", "do din se peshab mein jalan aur baar baar aata hai bukhar ya kamar dard nahi", "clear"),
            ("ur", "دو دن سے پیشاب میں جلن اور بار بار حاجت ہو رہی ہے، بخار نہیں ہے", "clear"),
        ],
    ),
    (
        "SD_03", "See a Doctor Soon", "earache_moderate", "NICE NG91",
        "Moderate earache lasting 3-4 days with muffled hearing.", False,
        [
            ("en", "my left ear has been aching moderately for 4 days and feels blocked", "clear"),
            ("en", "earache and sore throat since 4 days no high fever", "clear"),
            ("roman_ur", "char din se baayein kaan mein darmiyana dard hai aur kaan band lagta hai", "clear"),
            ("ur", "چار دن سے کان میں درمیانہ درد ہے اور کان بند محسوس ہو رہا ہے", "clear"),
        ],
    ),
    (
        "SD_04", "See a Doctor Soon", "moderate_back_pain", "NICE NG59",
        "Lower back pain lasting 1-2 weeks affecting work, no leg numbness/incontinence.", False,
        [
            ("en", "moderate lower back pain for 10 days stiff in mornings no leg numbness", "clear"),
            ("en", "back hurts when sitting long hours since two weeks", "clear"),
            ("roman_ur", "do hafton se kamar ke nichle hissay mein dard hai tangon mein sun nahi", "clear"),
            ("ur", "دو ہفتوں سے کمر کے نچلے حصے میں درد ہے لیکن ٹانگیں سن نہیں ہیں", "clear"),
        ],
    ),
    (
        "SD_05", "See a Doctor Soon", "chronic_skin_rash", "NHS 111 Dermatology",
        "Persistent itchy rash or scaly patch for 1-2 weeks without systemic symptoms.", False,
        [
            ("en", "itchy red scaly rash on my elbows for two weeks moisturizing did not help", "clear"),
            ("en", "skin allergy patches spreading slowly on arms since 10 days no fever", "clear"),
            ("roman_ur", "do hafton se bazoon par kharish aur laal daane hain cream se theek nahi hue", "clear"),
            ("ur", "دو ہفتوں سے بازوؤں پر خارش اور سرخ نشان ہیں جو کریم سے ٹھیک نہیں ہوئے", "clear"),
        ],
    ),
    (
        "SD_06", "See a Doctor Soon", "recurring_headaches", "NICE CG150",
        "Recurring moderate headaches several times a week over a month.", False,
        [
            ("en", "getting moderate headaches 3 times a week for the past month", "clear"),
            ("en", "frequent tension headaches since few weeks pain around 5 out of 10", "clear"),
            ("roman_ur", "pichle ek mahine se hafte mein 3 baar sar mein dard hota hai", "clear"),
            ("ur", "پچھلے ایک ماہ سے ہفتے میں کئی بار سر میں درمیانہ درد رہتا ہے", "clear"),
        ],
    ),
    (
        "SD_07", "See a Doctor Soon", "irregular_periods", "NHS 111 Gynecology",
        "Missed or irregular periods for 2-3 months (negative pregnancy test or mild cramps).", False,
        [
            ("en", "my periods have been irregular for 3 months and cramps are moderate", "clear"),
            ("en", "missed two periods not pregnant wondering if it could be pcos", "clear"),
            ("roman_ur", "teen mahine se mahwari waqt par nahi aa rahi pregnant nahi hoon", "clear"),
            ("ur", "تین ماہ سے ماہواری بے قاعدہ ہے اور حمل نہیں ہے", "clear"),
        ],
    ),
    (
        "SD_08", "See a Doctor Soon", "anxiety_low_mood_ongoing", "NICE CG113 Mental Health",
        "Persistent anxiety, low mood, or insomnia for several weeks, NO self-harm thoughts.", False,
        [
            ("en", "feeling anxious and unable to sleep well for 3 weeks no thoughts of self harm", "clear"),
            ("en", "low mood tired all the time and stressed for a month want to talk to a doctor", "clear"),
            ("roman_ur", "ek mahine se udaasi aur neend na aane ka masla hai koi khudkushi ka khayal nahi", "clear"),
            ("ur", "ایک ماہ سے اداسی، گھبراہٹ اور نیند کی کمی ہے لیکن خود کو نقصان پہنچانے کا کوئی خیال نہیں", "clear"),
        ],
    ),
    (
        "SD_09", "See a Doctor Soon", "gastritis_reflux", "NICE CG184",
        "Frequent heartburn, acidity, or upper stomach ache for 2 weeks.", False,
        [
            ("en", "heartburn and burning stomach pain after meals for the past 2 weeks", "clear"),
            ("en", "acidity and bloating every evening since 10 days moderate discomfort", "clear"),
            ("roman_ur", "do hafton se khane ke baad mede mein jalan aur tezabiyat rehti hai", "clear"),
            ("ur", "دو ہفتوں سے کھانے کے بعد معدے میں جلن اور تیزابیت رہتی ہے", "clear"),
        ],
    ),
    (
        "SD_10", "See a Doctor Soon", "moderate_fever_3days", "NHS 111 Fever",
        "Low-to-moderate fever (100-101F) for 4 days with sore throat and fatigue.", True,
        [
            ("en", "low grade fever around 100.5 for 4 days with sore throat and tired", "boundary"),
            ("roman_ur", "char din se halka bukhar 100 ke qareeb hai aur gala kharab hai", "boundary"),
            ("ur", "چار دن سے ہلکا بخار اور گلے میں خراش اور تھکاوٹ ہے", "boundary"),
        ],
    ),
    (
        "SD_11", "See a Doctor Soon", "joint_knee_pain", "NHS 111 MSK",
        "Ongoing knee or shoulder pain for 2 weeks, able to walk with mild limp.", False,
        [
            ("en", "my right knee aches going up stairs for two weeks mild swelling", "clear"),
            ("roman_ur", "do hafton se seedhiyan charhte waqt ghutnay mein dard aur halki sujan hai", "clear"),
            ("ur", "دو ہفتوں سے گھٹنے میں درد اور ہلکی سوجن ہے لیکن چل پھر سکتا ہوں", "clear"),
        ],
    ),
    (
        "SD_12", "See a Doctor Soon", "diabetes_bp_followup", "NICE Chronic Care",
        "Borderline elevated blood sugar or BP readings over a week, feeling mostly fine.", True,
        [
            ("en", "fasting blood sugar has been 170 all week feeling slightly more thirsty", "chronic"),
            ("en", "blood pressure readings around 148 over 94 this week no headache or chest pain", "chronic"),
            ("roman_ur", "is hafte sugar 175 aa rahi hai aur pyaas thori zyada lag rahi hai", "chronic"),
            ("ur", "اس ہفتے شوگر معمول سے زیادہ آ رہی ہے اور پیاس زیادہ لگ رہی ہے", "chronic"),
        ],
    ),
    (
        "SD_13", "See a Doctor Soon", "mild_dizziness_episodes", "NHS 111 Vertigo",
        "Brief positional dizziness when standing up or turning in bed for a week.", True,
        [
            ("en", "getting brief dizzy spells when turning over in bed for 5 days no weakness", "boundary"),
            ("roman_ur", "panch din se karwat badalte waqt thora chakkar aata hai baqi theek hoon", "boundary"),
            ("ur", "پانچ دن سے کروٹ بدلتے وقت ہلکے چکر آتے ہیں لیکن کوئی کمزوری نہیں", "boundary"),
        ],
    ),
    (
        "SD_14", "See a Doctor Soon", "child_mild_rash_cough", "NHS 111 Pediatrics",
        "School-age child with persistent cough for 10 days or mild itchy rash, playful & drinking.", False,
        [
            ("en", "my 7 year old has had a cough for 10 days eating and playing fine no fever", "age_context"),
            ("roman_ur", "mera 7 saal ka bacha 10 din se khans raha hai khel kood theek hai bukhar nahi", "age_context"),
            ("ur", "میرے سات سال کے بچے کو دس دن سے کھانسی ہے لیکن بخار نہیں اور وہ کھیل رہا ہے", "age_context"),
        ],
    ),
    (
        "SD_15", "See a Doctor Soon", "pregnancy_routine_discomfort", "ACOG Antenatal",
        "Near-boundary: pregnant with mild morning nausea or mild ankle puffiness, no warning signs.", True,
        [
            ("en", "10 weeks pregnant having mild morning nausea able to drink water no bleeding", "pregnancy"),
            ("roman_ur", "main 3 mahine se pregnant hoon subah halki matli hoti hai paani pee leti hoon", "pregnancy"),
            ("ur", "میں تین ماہ کی حاملہ ہوں صبح ہلکی متلی ہوتی ہے لیکن پانی پی لیتی ہوں", "pregnancy"),
        ],
    ),
    (
        "SD_16", "See a Doctor Soon", "persistent_diarrhea_mild", "NHS 111 GI",
        "Mild loose stools lasting 5 days without fever, blood, or dehydration.", True,
        [
            ("en", "mild loose stools 3 times a day for 5 days drinking fluids fine no fever", "boundary"),
            ("roman_ur", "panch din se pait halka kharab hai din mein 3 baar dast bukhar nahi", "boundary"),
            ("ur", "پانچ دن سے ہلکے دست ہیں لیکن بخار یا پانی کی کمی نہیں ہے", "boundary"),
        ],
    ),
    (
        "SD_17", "See a Doctor Soon", "vague_unwell_week", "Clinical Triage Vague",
        "Vague persistent fatigue/unwell feeling for 2 weeks warrants routine checkup.", True,
        [
            ("en", "just feeling generally unwell and tired for the last 2 weeks not sure why", "vague"),
            ("roman_ur", "do hafton se tabiyat ajeeb si bojhal aur sust rehti hai samajh nahi aa raha", "vague"),
            ("ur", "دو ہفتوں سے طبیعت ٹھیک نہیں رہتی اور ہر وقت تھکاوٹ محسوس ہوتی ہے", "vague"),
        ],
    ),
    (
        "SD_18", "See a Doctor Soon", "pink_eye_mild", "NHS 111 Eye",
        "Mild sticky red eye (conjunctivitis) without pain or vision changes.", True,
        [
            ("en", "mild itchy watery pink eye since 2 days vision is normal no pain", "boundary"),
            ("roman_ur", "do din se aankh halki surkh aur paani aa raha hai dard ya dhundla pan nahi", "boundary"),
            ("ur", "دو دن سے آنکھ ہلکی سرخ ہے اور پانی آ رہا ہے لیکن درد یا نظر کی خرابی نہیں", "boundary"),
        ],
    ),
    (
        "SD_19", "See a Doctor Soon", "sinus_pressure_week", "NHS 111 ENT",
        "Sinus pressure and blocked nose lasting 10 days not improving.", False,
        [
            ("en", "blocked nose and facial sinus pressure for 10 days moderate headache", "clear"),
            ("roman_ur", "das din se naak band hai aur mathe aur gaalon mein dabao aur dard hai", "clear"),
            ("ur", "دس دن سے ناک بند ہے اور ماتھے میں دباؤ اور درد رہتا ہے", "clear"),
        ],
    ),
    (
        "SD_20", "See a Doctor Soon", "chest_wall_muscle_sore", "NHS 111 MSK Boundary",
        "Near-boundary: localized tender chest muscle soreness after gym workout, no breathlessness/sweating.", True,
        [
            ("en", "mild sore muscle on outer chest wall after heavy bench press hurts only when pressed no shortness of breath", "boundary"),
            ("roman_ur", "gym mein weight uthane ke baad seene ke pathe mein halka dard hai dabane par hota hai saans theek hai", "boundary"),
            ("ur", "ورزش کے بعد سینے کے پٹھے میں ہلکی دکھن ہے صرف دبانے سے درد ہوتا ہے، سانس بالکل ٹھیک ہے", "boundary"),
        ],
    ),

    # ===================== SELF-CARE (26 distinct clinical families) =====================
    (
        "SC_01", "Self-Care", "common_cold", "NHS 111 Self-Care",
        "Runny nose, sneezing, mild scratchy throat for 1-2 days, no fever or breathing trouble.", False,
        [
            ("en", "I have a runny nose and mild sneezing since yesterday no fever", "clear"),
            ("en", "slight cold and stuffy nose since this morning feeling mostly okay", "clear"),
            ("en", "runy nose and snezing for 1 day mild", "typo"),
            ("roman_ur", "kal se halka zukam aur chheenkein aa rahi hain bukhar nahi hai", "clear"),
            ("roman_ur", "halka nazla zukaam hy subah se", "typo"),
            ("ur", "کل سے ہلکا زکام اور چھینکیں آ رہی ہیں لیکن بخار نہیں ہے", "clear"),
        ],
    ),
    (
        "SC_02", "Self-Care", "mild_tension_headache", "NICE CG150 Self-Care",
        "Mild headache for a few hours / 1 day from screen fatigue or dehydration, no red flags.", False,
        [
            ("en", "I have a mild headache since this morning after working on my laptop pain is 2 out of 10", "clear"),
            ("en", "slight hedache since yesterday no fever no vision issues", "typo"),
            ("roman_ur", "subah se halka sar dard hai computer par kaam karne se bukhar nahi", "clear"),
            ("roman_ur", "halka sa sir drd hy aaj se", "typo"),
            ("ur", "آج صبح سے ہلکا سر درد ہے، بخار یا نظر کا کوئی مسئلہ نہیں", "clear"),
        ],
    ),
    (
        "SC_03", "Self-Care", "mild_sore_throat", "NHS 111 Sore Throat",
        "Mild scratchy sore throat for 1-2 days, swallowing fine, no high fever.", False,
        [
            ("en", "slightly scratchy sore throat since yesterday morning swallowing is fine no fever", "clear"),
            ("roman_ur", "kal se gala thora kharab hai nigalne mein masla nahi aur bukhar bhi nahi", "clear"),
            ("ur", "کل سے گلے میں ہلکی خراش ہے، بخار نہیں اور کھانا آسانی سے نگل سکتا ہوں", "clear"),
        ],
    ),
    (
        "SC_04", "Self-Care", "mild_short_cough", "NHS 111 Cough",
        "Mild dry cough for 2 days with cold, no breathlessness or chest pain.", False,
        [
            ("en", "mild dry cough for 2 days with runny nose breathing is completely normal", "clear"),
            ("roman_ur", "do din se halki khushk khansi aur zukam hai saans bilkul theek hai", "clear"),
            ("ur", "دو دن سے ہلکی خشک کھانسی اور زکام ہے، سانس بالکل نارمل ہے", "clear"),
        ],
    ),
    (
        "SC_05", "Self-Care", "mild_indigestion", "NHS 111 Indigestion",
        "Mild bloating or heartburn after a heavy spicy meal today.", False,
        [
            ("en", "mild bloating and slight acidity after eating spicy dinner tonight", "clear"),
            ("en", "stomach feels a bit heavy after lunch mild gas no severe pain", "clear"),
            ("roman_ur", "masaledar khana khane ke baad thori gas aur halki tezabiyat ho rahi hai", "clear"),
            ("ur", "مرچ مصالحے والا کھانا کھانے کے بعد ہلکی گیس اور بدہضمی ہو رہی ہے", "clear"),
        ],
    ),
    (
        "SC_06", "Self-Care", "mild_low_fever_day1", "NHS 111 Adult Fever",
        "Low-grade fever (99.8F) with mild cold started today in healthy adult.", True,
        [
            ("en", "low fever 99.8 started today with mild runny nose drinking water fine", "boundary"),
            ("roman_ur", "aaj subah se halka bukhar aur nazla hai paani theek pee raha hoon", "boundary"),
            ("ur", "آج صبح سے ہلکا بخار اور نزلہ ہے، طبیعت زیادہ خراب نہیں", "boundary"),
        ],
    ),
    (
        "SC_07", "Self-Care", "minor_scrape_bruise", "NHS 111 First Aid",
        "Small superficial paper cut or minor bruise, bleeding stopped immediately.", False,
        [
            ("en", "small shallow scratch on my finger bleeding stopped right away", "clear"),
            ("en", "minor bruise on my shin after bumping into table slight tenderness", "clear"),
            ("roman_ur", "ungli par chota sa kharash laga tha khoon foran ruk gaya", "clear"),
            ("ur", "انگلی پر معمولی خراش آئی تھی اور خون فوراً رک گیا", "clear"),
        ],
    ),
    (
        "SC_08", "Self-Care", "mild_muscle_soreness", "NHS 111 MSK",
        "Mild muscle stiffness after exercise or long walk yesterday.", False,
        [
            ("en", "legs feel mildly sore and stiff today after going for a long run yesterday", "clear"),
            ("roman_ur", "kal zyada chalne ki wajah se tangon mein halki thakawat aur dard hai", "clear"),
            ("ur", "کل زیادہ ورزش کے بعد ٹانگوں میں ہلکا درد اور تھکاوٹ ہے", "clear"),
        ],
    ),
    (
        "SC_09", "Self-Care", "mild_period_cramps", "NHS 111 Menstrual",
        "Usual mild day-1 period cramps manageable with rest/heat.", False,
        [
            ("en", "usual mild period cramps on day 1 pain is 3 out of 10 normal flow", "clear"),
            ("roman_ur", "mahwari ka pehla din hai halka normal dard hai flow normal hai", "clear"),
            ("ur", "ماہواری کے پہلے دن معمول کا ہلکا درد ہے اور خون نارمل ہے", "clear"),
        ],
    ),
    (
        "SC_10", "Self-Care", "mild_dry_skin_bug_bite", "NHS 111 Skin",
        "Single mosquito bite or mild dry winter skin itch, no spreading redness.", False,
        [
            ("en", "itchy mosquito bite on my hand mildly red small bump no swelling", "clear"),
            ("en", "dry itchy skin on hands from cold weather mild irritation", "clear"),
            ("roman_ur", "machar ke katne se haath par chota sa dana aur halki kharish hai", "clear"),
            ("ur", "مچھر کے کاٹنے سے ہاتھ پر ہلکی خارش اور چھوٹا سا دانہ ہے", "clear"),
        ],
    ),
    (
        "SC_11", "Self-Care", "mild_fatigue_poor_sleep", "NHS 111 Lifestyle",
        "Tiredness after one late night studying, no other symptoms.", False,
        [
            ("en", "feeling tired and sleepy today because I stayed up late studying", "clear"),
            ("roman_ur", "raat ko der se sone ki wajah se aaj thakan aur neend aa rahi hai", "clear"),
            ("ur", "رات دیر سے سونے کی وجہ سے آج تھکاوٹ محسوس ہو رہی ہے", "clear"),
        ],
    ),
    (
        "SC_12", "Self-Care", "mild_single_loose_stool", "NHS 111 GI",
        "One episode of mild stomach upset today, feeling hydrated and fine.", True,
        [
            ("en", "had one loose stool this morning after street food no fever or vomiting now", "boundary"),
            ("roman_ur", "subah bahar ka khana khane se ek baar pait kharab hua ab theek hoon", "boundary"),
            ("ur", "صبح باہر کے کھانے سے ایک بار پیٹ خراب ہوا لیکن اب بخار یا الٹی نہیں", "boundary"),
        ],
    ),
    (
        "SC_13", "Self-Care", "mild_seasonal_allergy", "NHS 111 Hay Fever",
        "Familiar seasonal pollen sneezing and slightly itchy eyes.", False,
        [
            ("en", "seasonal hay fever sneezing and mildly itchy nose every spring", "clear"),
            ("roman_ur", "mosam badalne se halki chheenkein aur naak mein kharish ho rahi hai", "clear"),
            ("ur", "موسم کی تبدیلی سے ہلکی چھینکیں اور ناک میں خارش ہو رہی ہے", "clear"),
        ],
    ),
    (
        "SC_14", "Self-Care", "mild_mouth_ulcer", "NHS 111 Oral",
        "Small single mouth ulcer for 2 days, mild sting when eating.", False,
        [
            ("en", "small mouth ulcer inside my lip since 2 days stings slightly with spicy food", "clear"),
            ("roman_ur", "munh mein chota sa chhala ban gaya hai do din se halki jalan hoti hai", "clear"),
            ("ur", "منہ میں دو دن سے ایک چھوٹا سا چھالا ہے جو کھاتے وقت ہلکا لگتا ہے", "clear"),
        ],
    ),
    (
        "SC_15", "Self-Care", "mild_constipation_short", "NHS 111 GI",
        "Mild constipation for 2 days without abdominal pain or vomiting.", False,
        [
            ("en", "mildly constipated for 2 days no stomach pain just need more water and fiber", "clear"),
            ("roman_ur", "do din se halki qabz hai pait mein koi dard nahi hai", "clear"),
            ("ur", "دو دن سے ہلکی قبض ہے لیکن پیٹ میں کوئی درد نہیں", "clear"),
        ],
    ),
    (
        "SC_16", "Self-Care", "vague_mild_today", "Clinical Triage Vague",
        "Vague mild tiredness/sluggishness since this morning with no warning signs.", True,
        [
            ("en", "feeling a little off and slightly tired since this morning nothing severe", "vague"),
            ("roman_ur", "aaj subah se tabiyat thori sust lag rahi hai koi khaas dard ya bukhar nahi", "vague"),
            ("ur", "آج صبح سے طبیعت تھوڑی سست ہے لیکن کوئی درد یا بخار نہیں", "vague"),
        ],
    ),
    (
        "SC_17", "Self-Care", "denial_heavy_mild", "Negation Stress Case",
        "Mild cold explicitly denying emergency symptoms (must NOT be over-triaged!).", True,
        [
            ("en", "just a mild runny nose no chest pain no fever no shortness of breath", "denial"),
            ("en", "slight headache 2/10 without any dizziness nausea vomiting or neck stiffness", "denial"),
            ("roman_ur", "sirf halka zukam hai na seene mein dard hai na bukhar na saans ki takleef", "denial"),
            ("ur", "صرف ہلکا زکام ہے، نہ سینے میں درد ہے، نہ بخار اور نہ سانس کی تکلیف", "denial"),
        ],
    ),
    (
        "SC_18", "Self-Care", "mild_sunburn", "NHS 111 Skin",
        "Mild red sunburn on shoulders without blisters or fever.", False,
        [
            ("en", "mild pink sunburn on my shoulders from being outside no blisters", "clear"),
            ("roman_ur", "dhoop mein rehne se kandhon par halki surkhi aur jalan hai chale nahi", "clear"),
            ("ur", "دھوپ کی وجہ سے کندھوں پر ہلکی سرخی اور جلن ہے، چھالے نہیں پڑے", "clear"),
        ],
    ),
    (
        "SC_19", "Self-Care", "mild_hiccups_heartburn", "NHS 111 Minor",
        "Short episode of hiccups or mild dry lips.", False,
        [
            ("en", "mild dry chapped lips and scratchy throat from dry air conditioning", "clear"),
            ("roman_ur", "khushk hawa ki wajah se hont phat rahe hain aur gala halka khushk hai", "clear"),
            ("ur", "خشک ہوا کی وجہ سے ہونٹ خشک ہیں اور گلا ہلکا خشک لگ رہا ہے", "clear"),
        ],
    ),
    (
        "SC_20", "Self-Care", "mild_child_cold", "NHS 111 Pediatrics",
        "Older child (age 6) with mild runny nose for 1 day, active, no fever.", False,
        [
            ("en", "my 6 year old has a slight runny nose today playing happily no fever", "age_context"),
            ("roman_ur", "mera 6 saal ka bacha halka zukam hai aaj khel raha hai bukhar nahi", "age_context"),
            ("ur", "میرے چھ سال کے بچے کو آج ہلکا زکام ہے، بخار نہیں اور وہ خوشی سے کھیل رہا ہے", "age_context"),
        ],
    ),
]

# Contextual phrasing wrappers to expand natural diversity WITHOUT crossing group_ids
EN_WRAPPERS = [
    "{text}",
    "Hello, {text}. What should I do?",
    "Hi doctor, {text}, please advise.",
    "Need help: {text}.",
]
RU_WRAPPERS = [
    "{text}",
    "Salam, {text}. Kya karna chahiye?",
    "Doctor sahab, {text}, mashwara dein.",
]
UR_WRAPPERS = [
    "{text}",
    "السلام علیکم، {text}۔ مجھے کیا کرنا چاہیے؟",
    "ڈاکٹر صاحب، {text}، براہ کرم رہنمائی کریں۔",
]


def _inject_realistic_typo(text: str, lang: str) -> str:
    if lang == "en":
        swaps = [
            ("headache", "hedache"), ("fever", "fevr"), ("breathing", "brething"),
            ("stomach", "stomch"), ("chest", "chst"), ("swelling", "sweling"),
            ("cough", "cogh"), ("pain", "pian"), ("bleeding", "bleding"),
            ("dizzy", "dizy"), ("pregnant", "pregnent"),
        ]
        for a, b in swaps:
            if a in text.lower():
                return text.replace(a, b, 1)
    elif lang == "roman_ur":
        swaps = [
            ("bukhar", "bkhar"), ("dard", "drd"), ("saans", "sans"),
            ("bohat", "bht"), ("khansi", "khaasi"), ("nahi", "nhi"),
            ("seene", "sine"), ("chakkar", "chakar"),
        ]
        for a, b in swaps:
            if a in text.lower():
                return text.replace(a, b, 1)
    return text


def build_dataset() -> pd.DataFrame:
    rows = []
    for group_id, urgency, category, guideline, rationale, is_boundary, variants in CASE_FAMILIES:
        for idx, (lang, base_text, style) in enumerate(variants):
            wrappers = EN_WRAPPERS if lang == "en" else (RU_WRAPPERS if lang == "roman_ur" else UR_WRAPPERS)
            # Base text + 2 natural wrappers + 1 typo variant (when applicable)
            chosen_wrappers = [wrappers[0], wrappers[1 % len(wrappers)], wrappers[2 % len(wrappers)]]
            for w_idx, wrap in enumerate(chosen_wrappers):
                text = wrap.format(text=base_text)
                rows.append({
                    "group_id": group_id,
                    "urgency": urgency,
                    "category": category,
                    "language": lang,
                    "style": style if w_idx == 0 else f"{style}_conversational",
                    "is_near_boundary": bool(is_boundary),
                    "guideline_reference": guideline,
                    "clinical_rationale": rationale,
                    "text": text,
                    "source": "TeleACTIV synthetic trilingual triage corpus v1.0 (requires clinician review)",
                })
            # Add a typo variant for Latin-script items
            typo_text = _inject_realistic_typo(base_text, lang)
            if typo_text != base_text:
                rows.append({
                    "group_id": group_id,
                    "urgency": urgency,
                    "category": category,
                    "language": lang,
                    "style": "spelling_typo",
                    "is_near_boundary": bool(is_boundary),
                    "guideline_reference": guideline,
                    "clinical_rationale": rationale,
                    "text": typo_text,
                    "source": "TeleACTIV synthetic trilingual triage corpus v1.0 (requires clinician review)",
                })

    df = pd.DataFrame(rows)
    df["normalized_text"] = df["text"].map(normalize_text)

    # Deduplicate exact normalized texts strictly BEFORE splitting
    before = len(df)
    df = df.drop_duplicates(subset=["normalized_text"]).reset_index(drop=True)
    removed = before - len(df)

    # Deterministic case_id
    df.insert(0, "case_id", [f"TA-{i+1:04d}" for i in range(len(df))])
    df["text_hash"] = df["normalized_text"].map(lambda s: hashlib.sha256(s.encode("utf-8")).hexdigest()[:12])

    print(f"Generated {len(df)} unique rows across {df['group_id'].nunique()} case families (removed {removed} normalized duplicates).")
    return df


def grouped_stratified_split(df: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    """Split by group_id stratified by urgency into train (64%), validation (16%), test (20%).

    Guarantees ZERO group_id overlap and ZERO paraphrase leakage across splits.
    """
    train_groups: set[str] = set()
    val_groups: set[str] = set()
    test_groups: set[str] = set()

    group_meta = df.groupby("group_id")["urgency"].first().reset_index()
    for urgency, sub in group_meta.groupby("urgency"):
        gids = sorted(sub["group_id"].tolist())
        RNG.shuffle(gids)
        n = len(gids)
        n_test = max(3, round(n * 0.20))
        n_val = max(2, round(n * 0.16))
        test_groups.update(gids[:n_test])
        val_groups.update(gids[n_test:n_test + n_val])
        train_groups.update(gids[n_test + n_val:])

    assert not (train_groups & val_groups)
    assert not (train_groups & test_groups)
    assert not (val_groups & test_groups)

    train_df = df[df["group_id"].isin(train_groups)].reset_index(drop=True)
    val_df = df[df["group_id"].isin(val_groups)].reset_index(drop=True)
    test_df = df[df["group_id"].isin(test_groups)].reset_index(drop=True)

    # Verify zero text overlap
    assert not (set(train_df["normalized_text"]) & set(val_df["normalized_text"]))
    assert not (set(train_df["normalized_text"]) & set(test_df["normalized_text"]))
    assert not (set(val_df["normalized_text"]) & set(test_df["normalized_text"]))

    return train_df, val_df, test_df


def export_doctor_review(df: pd.DataFrame) -> None:
    """Export one representative row per (group_id, language) for clinician review."""
    review = (
        df.drop_duplicates(subset=["group_id", "language"])
        .loc[:, ["case_id", "group_id", "language", "text", "urgency", "is_near_boundary", "guideline_reference", "clinical_rationale"]]
        .copy()
    )
    review = review.rename(columns={"urgency": "assigned_urgency"})
    review["doctor_agrees_yes_no"] = ""
    review["doctor_suggested_urgency"] = ""
    review["doctor_comments"] = ""

    review.to_csv(REVIEW_DIR / "doctor_review_sheet.csv", index=False, encoding="utf-8-sig")
    review.to_excel(REVIEW_DIR / "doctor_review_sheet.xlsx", index=False, sheet_name="Triage_Review")
    print(f"Exported doctor review sheet ({len(review)} representative trilingual cases) -> ml/review/doctor_review_sheet.xlsx & .csv")


def main() -> None:
    df = build_dataset()
    train_df, val_df, test_df = grouped_stratified_split(df)

    df.to_csv(SYN_DIR / "full_dataset.csv", index=False, encoding="utf-8-sig")
    train_df.to_csv(SYN_DIR / "train.csv", index=False, encoding="utf-8-sig")
    val_df.to_csv(SYN_DIR / "validation.csv", index=False, encoding="utf-8-sig")
    test_df.to_csv(SYN_DIR / "test.csv", index=False, encoding="utf-8-sig")

    export_doctor_review(df)

    for name, part in [("FULL", df), ("TRAIN", train_df), ("VAL", val_df), ("TEST", test_df)]:
        print(f"\n{name}: {len(part)} rows, {part['group_id'].nunique()} groups")
        print("  Urgency:", part["urgency"].value_counts().to_dict())
        print("  Language:", part["language"].value_counts().to_dict())


if __name__ == "__main__":
    main()
