"""Idempotent seed script for TeleACTIV demo data.

Creates fictional demo doctors, patients, an admin account, sample conversations,
assessments, and consultation requests so the application can be demonstrated
immediately after setup.

Supports both AUTH_MODE=supabase (via Supabase Auth Admin API) and AUTH_MODE=local
(direct insert into local auth.users shim).
"""
from __future__ import annotations

import json
import sys
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path

import httpx
import psycopg
from psycopg.rows import dict_row
from pwdlib import PasswordHash

BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.core.config import get_settings  # noqa: E402

password_hasher = PasswordHash.recommended()

DEMO_ADMIN = {
    "email": "admin@teleactiv.demo",
    "password": "AdminPass123!",
    "full_name": "Dr. Sadia Coordinator",
    "role": "admin",
    "phone": "+92-300-0000001",
}

DEMO_DOCTORS = [
    {
        "email": "doctor.ayesha@teleactiv.demo",
        "password": "DoctorPass123!",
        "full_name": "Dr. Ayesha Khan",
        "doctor_code": "DOC-001",
        "specialization": "General Physician",
        "sub_specialties": ["Family Medicine", "Fever & Infections", "Preventive Care"],
        "qualifications": "MBBS, FCPS (Family Medicine)",
        "license_number": "PMDC-48210-P",
        "experience_years": 9,
        "languages": ["English", "Urdu", "Punjabi"],
        "consultation_fee_pkr": 1500,
        "clinic_city": "Islamabad",
        "bio": "Experienced family physician handling acute infections, headaches, chronic disease follow-ups, and general triage referrals.",
        "is_available": True,
        "approval_status": "approved",
    },
    {
        "email": "doctor.bilal@teleactiv.demo",
        "password": "DoctorPass123!",
        "full_name": "Dr. Bilal Ahmed",
        "doctor_code": "DOC-002",
        "specialization": "Cardiologist",
        "sub_specialties": ["Hypertension", "Chest Pain Evaluation", "Arrhythmia"],
        "qualifications": "MBBS, FCPS (Cardiology)",
        "license_number": "PMDC-39104-P",
        "experience_years": 12,
        "languages": ["English", "Urdu"],
        "consultation_fee_pkr": 3000,
        "clinic_city": "Rawalpindi",
        "bio": "Consultant cardiologist specializing in hypertension, palpitations, and post-emergency cardiac follow-up care.",
        "is_available": True,
        "approval_status": "approved",
    },
    {
        "email": "doctor.sana@teleactiv.demo",
        "password": "DoctorPass123!",
        "full_name": "Dr. Sana Farooq",
        "doctor_code": "DOC-003",
        "specialization": "Gynecologist & Obstetrician",
        "sub_specialties": ["Antenatal Care", "Menstrual Disorders", "PCOS"],
        "qualifications": "MBBS, FCPS (Obstetrics & Gynecology)",
        "license_number": "PMDC-51902-P",
        "experience_years": 10,
        "languages": ["English", "Urdu"],
        "consultation_fee_pkr": 2500,
        "clinic_city": "Islamabad",
        "bio": "Women's health specialist focused on menstrual health, pregnancy care, and reproductive wellness.",
        "is_available": True,
        "approval_status": "approved",
    },
    {
        "email": "doctor.hamza@teleactiv.demo",
        "password": "DoctorPass123!",
        "full_name": "Dr. Hamza Tariq",
        "doctor_code": "DOC-004",
        "specialization": "Pediatrician",
        "sub_specialties": ["Child Fever", "Infant Nutrition", "Pediatric Respiratory"],
        "qualifications": "MBBS, DCH, FCPS (Pediatrics)",
        "license_number": "PMDC-54118-P",
        "experience_years": 8,
        "languages": ["English", "Urdu"],
        "consultation_fee_pkr": 2000,
        "clinic_city": "Lahore",
        "bio": "Pediatric specialist caring for infants, children, and adolescents with acute fevers, coughs, and growth concerns.",
        "is_available": True,
        "approval_status": "approved",
    },
    {
        "email": "doctor.mahnoor@teleactiv.demo",
        "password": "DoctorPass123!",
        "full_name": "Dr. Mahnoor Siddiqui",
        "doctor_code": "DOC-005",
        "specialization": "Psychiatrist",
        "sub_specialties": ["Anxiety & Panic", "Depression", "Sleep Disorders"],
        "qualifications": "MBBS, FCPS (Psychiatry)",
        "license_number": "PMDC-60341-P",
        "experience_years": 7,
        "languages": ["English", "Urdu"],
        "consultation_fee_pkr": 2500,
        "clinic_city": "Islamabad",
        "bio": "Compassionate psychiatrist supporting patients with anxiety, low mood, stress, and insomnia.",
        "is_available": True,
        "approval_status": "approved",
    },
    {
        "email": "doctor.usman@teleactiv.demo",
        "password": "DoctorPass123!",
        "full_name": "Dr. Usman Qureshi",
        "doctor_code": "DOC-006",
        "specialization": "Pulmonologist",
        "sub_specialties": ["Asthma", "Chronic Cough", "Respiratory Infections"],
        "qualifications": "MBBS, FCPS (Pulmonology)",
        "license_number": "PMDC-42785-P",
        "experience_years": 11,
        "languages": ["English", "Urdu", "Pashto"],
        "consultation_fee_pkr": 2800,
        "clinic_city": "Peshawar",
        "bio": "Chest and respiratory specialist managing asthma, bronchitis, persistent cough, and breathing concerns.",
        "is_available": True,
        "approval_status": "approved",
    },
    {
        "email": "doctor.zainab@teleactiv.demo",
        "password": "DoctorPass123!",
        "full_name": "Dr. Zainab Malik",
        "doctor_code": "DOC-007",
        "specialization": "Dermatologist",
        "sub_specialties": ["Eczema & Rashes", "Skin Allergies", "Acne"],
        "qualifications": "MBBS, FCPS (Dermatology)",
        "license_number": "PMDC-61920-P",
        "experience_years": 6,
        "languages": ["English", "Urdu"],
        "consultation_fee_pkr": 2000,
        "clinic_city": "Lahore",
        "bio": "Dermatologist treating rashes, fungal infections, allergic skin reactions, and chronic skin conditions.",
        "is_available": True,
        "approval_status": "approved",
    },
    {
        "email": "doctor.kamran@teleactiv.demo",
        "password": "DoctorPass123!",
        "full_name": "Dr. Kamran Raza",
        "doctor_code": "DOC-008",
        "specialization": "Neurologist",
        "sub_specialties": ["Migraine", "Vertigo & Dizziness", "Neuropathy"],
        "qualifications": "MBBS, FCPS (Neurology)",
        "license_number": "PMDC-35129-P",
        "experience_years": 14,
        "languages": ["English", "Urdu"],
        "consultation_fee_pkr": 3200,
        "clinic_city": "Islamabad",
        "bio": "Senior neurologist treating recurring migraines, vertigo, nerve pain, and neurological follow-ups.",
        "is_available": True,
        "approval_status": "approved",
    },
    {
        "email": "doctor.hira@teleactiv.demo",
        "password": "DoctorPass123!",
        "full_name": "Dr. Hira Naveed",
        "doctor_code": "DOC-009",
        "specialization": "Gastroenterologist",
        "sub_specialties": ["Abdominal Pain", "Acid Reflux", "Food Poisoning"],
        "qualifications": "MBBS, FCPS (Gastroenterology)",
        "license_number": "PMDC-47612-P",
        "experience_years": 9,
        "languages": ["English", "Urdu"],
        "consultation_fee_pkr": 2600,
        "clinic_city": "Karachi",
        "bio": "Digestive health specialist addressing stomach pain, acidity, vomiting, diarrhea, and liver concerns.",
        "is_available": True,
        "approval_status": "approved",
    },
    {
        "email": "doctor.omar@teleactiv.demo",
        "password": "DoctorPass123!",
        "full_name": "Dr. Omar Farooq",
        "doctor_code": "DOC-010",
        "specialization": "Orthopedic Surgeon",
        "sub_specialties": ["Joint Pain", "Back Pain", "Sports Injuries"],
        "qualifications": "MBBS, FCPS (Orthopedics)",
        "license_number": "PMDC-44890-P",
        "experience_years": 10,
        "languages": ["English", "Urdu"],
        "consultation_fee_pkr": 2500,
        "clinic_city": "Rawalpindi",
        "bio": "Bone and joint specialist treating sprains, fractures, lower back pain, and arthritis.",
        "is_available": True,
        "approval_status": "approved",
    },
    {
        "email": "doctor.pending@teleactiv.demo",
        "password": "DoctorPass123!",
        "full_name": "Dr. Farah Jabeen",
        "doctor_code": "DOC-011",
        "specialization": "General Physician",
        "sub_specialties": ["Primary Care"],
        "qualifications": "MBBS",
        "license_number": "PMDC-71204-P",
        "experience_years": 4,
        "languages": ["English", "Urdu"],
        "consultation_fee_pkr": 1200,
        "clinic_city": "Islamabad",
        "bio": "Primary care physician awaiting administrator account verification.",
        "is_available": True,
        "approval_status": "pending",
    },
]

DEMO_PATIENTS = [
    {
        "email": "patient.eman@teleactiv.demo",
        "password": "PatientPass123!",
        "full_name": "Eman Fatima",
        "phone": "+92-300-1111101",
        "age": 23,
        "sex": "female",
        "preferred_language": "en",
        "ai_consent_granted": True,
        "chronic_conditions": ["Migraine"],
        "allergies": ["Dust"],
    },
    {
        "email": "patient.ali@teleactiv.demo",
        "password": "PatientPass123!",
        "full_name": "Ali Raza",
        "phone": "+92-300-1111102",
        "age": 48,
        "sex": "male",
        "preferred_language": "roman_ur",
        "ai_consent_granted": True,
        "chronic_conditions": ["Hypertension"],
        "allergies": [],
    },
    {
        "email": "patient.sana@teleactiv.demo",
        "password": "PatientPass123!",
        "full_name": "Sana Malik",
        "phone": "+92-300-1111103",
        "age": 29,
        "sex": "female",
        "preferred_language": "en",
        "ai_consent_granted": True,
        "chronic_conditions": [],
        "allergies": ["Penicillin"],
    },
]


def ensure_auth_user_local(conn: psycopg.Connection, email: str, password: str, meta: dict) -> str:
    row = conn.execute("SELECT id FROM auth.users WHERE email = %s", (email,)).fetchone()
    if row:
        return str(row["id"])
    uid = str(uuid.uuid4())
    conn.execute(
        """
        INSERT INTO auth.users (id, email, encrypted_password, raw_user_meta_data)
        VALUES (%s, %s, %s, %s::jsonb)
        """,
        (uid, email, password_hasher.hash(password), json.dumps(meta)),
    )
    return uid


def ensure_auth_user_supabase(email: str, password: str, meta: dict) -> str:
    settings = get_settings()
    if not settings.supabase_url or not settings.supabase_service_role_key:
        raise RuntimeError(
            "SUPABASE_URL and SUPABASE_SERVICE_ROLE_KEY are required to seed in AUTH_MODE=supabase."
        )
    headers = {
        "apikey": settings.supabase_service_role_key,
        "Authorization": f"Bearer {settings.supabase_service_role_key}",
        "Content-Type": "application/json",
    }
    with httpx.Client(timeout=15) as client:
        # Check if user already exists
        resp = client.get(
            f"{settings.supabase_url}/auth/v1/admin/users",
            headers=headers,
            params={"per_page": 200},
        )
        resp.raise_for_status()
        users = resp.json().get("users", [])
        for user in users:
            if (user.get("email") or "").lower() == email.lower():
                return str(user["id"])

        create_resp = client.post(
            f"{settings.supabase_url}/auth/v1/admin/users",
            headers=headers,
            json={
                "email": email,
                "password": password,
                "email_confirm": True,
                "user_metadata": meta,
            },
        )
        create_resp.raise_for_status()
        return str(create_resp.json()["id"])


def ensure_auth_user(conn: psycopg.Connection, email: str, password: str, meta: dict) -> str:
    settings = get_settings()
    if settings.auth_mode == "local":
        return ensure_auth_user_local(conn, email, password, meta)
    return ensure_auth_user_supabase(email, password, meta)


def seed_all() -> dict[str, str]:
    settings = get_settings()
    if not settings.database_url:
        raise RuntimeError("DATABASE_URL is not configured.")

    ids: dict[str, str] = {}
    now = datetime.now(timezone.utc)

    with psycopg.connect(settings.database_url, row_factory=dict_row, autocommit=False) as conn:
        # 1. Admin
        admin_id = ensure_auth_user(
            conn,
            DEMO_ADMIN["email"],
            DEMO_ADMIN["password"],
            {"full_name": DEMO_ADMIN["full_name"], "role": "admin"},
        )
        ids["admin"] = admin_id
        conn.execute(
            """
            INSERT INTO public.profiles (id, role, full_name, email, phone, ai_consent_granted, ai_consent_at)
            VALUES (%s, 'admin', %s, %s, %s, TRUE, %s)
            ON CONFLICT (id) DO UPDATE SET
                full_name = EXCLUDED.full_name,
                role = 'admin'
            """,
            (admin_id, DEMO_ADMIN["full_name"], DEMO_ADMIN["email"], DEMO_ADMIN["phone"], now),
        )

        # 2. Doctors
        for doc in DEMO_DOCTORS:
            doc_id = ensure_auth_user(
                conn,
                doc["email"],
                doc["password"],
                {"full_name": doc["full_name"], "role": "doctor"},
            )
            ids[doc["email"]] = doc_id
            conn.execute(
                """
                INSERT INTO public.profiles (id, role, full_name, email, preferred_language, ai_consent_granted)
                VALUES (%s, 'doctor', %s, %s, 'en', TRUE)
                ON CONFLICT (id) DO UPDATE SET
                    full_name = EXCLUDED.full_name,
                    role = 'doctor'
                """,
                (doc_id, doc["full_name"], doc["email"]),
            )
            approved_by = admin_id if doc["approval_status"] == "approved" else None
            approved_at = now if doc["approval_status"] == "approved" else None
            conn.execute(
                """
                INSERT INTO public.doctor_profiles (
                    user_id, doctor_code, specialization, sub_specialties, qualifications,
                    license_number, experience_years, languages, consultation_fee_pkr,
                    bio, clinic_city, is_available, approval_status, approved_by, approved_at
                )
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                ON CONFLICT (user_id) DO UPDATE SET
                    specialization = EXCLUDED.specialization,
                    sub_specialties = EXCLUDED.sub_specialties,
                    qualifications = EXCLUDED.qualifications,
                    experience_years = EXCLUDED.experience_years,
                    languages = EXCLUDED.languages,
                    consultation_fee_pkr = EXCLUDED.consultation_fee_pkr,
                    bio = EXCLUDED.bio,
                    clinic_city = EXCLUDED.clinic_city,
                    approval_status = EXCLUDED.approval_status
                """,
                (
                    doc_id,
                    doc["doctor_code"],
                    doc["specialization"],
                    doc["sub_specialties"],
                    doc["qualifications"],
                    doc["license_number"],
                    doc["experience_years"],
                    doc["languages"],
                    doc["consultation_fee_pkr"],
                    doc["bio"],
                    doc["clinic_city"],
                    doc["is_available"],
                    doc["approval_status"],
                    approved_by,
                    approved_at,
                ),
            )

        # 3. Patients
        for pat in DEMO_PATIENTS:
            pat_id = ensure_auth_user(
                conn,
                pat["email"],
                pat["password"],
                {"full_name": pat["full_name"], "role": "patient"},
            )
            ids[pat["email"]] = pat_id
            conn.execute(
                """
                INSERT INTO public.profiles (
                    id, role, full_name, email, phone, age, sex,
                    preferred_language, ai_consent_granted, ai_consent_at,
                    chronic_conditions, allergies
                )
                VALUES (%s, 'patient', %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                ON CONFLICT (id) DO UPDATE SET
                    full_name = EXCLUDED.full_name,
                    age = EXCLUDED.age,
                    sex = EXCLUDED.sex,
                    chronic_conditions = EXCLUDED.chronic_conditions,
                    allergies = EXCLUDED.allergies
                """,
                (
                    pat_id,
                    pat["full_name"],
                    pat["email"],
                    pat["phone"],
                    pat["age"],
                    pat["sex"],
                    pat["preferred_language"],
                    pat["ai_consent_granted"],
                    now if pat["ai_consent_granted"] else None,
                    pat["chronic_conditions"],
                    pat["allergies"],
                ),
            )

        # 4. Sample conversations, assessments, and consultation requests (only if none exist yet)
        existing_convs = conn.execute("SELECT COUNT(*) AS cnt FROM public.conversations").fetchone()["cnt"]
        if existing_convs == 0:
            eman_id = ids["patient.eman@teleactiv.demo"]
            ali_id = ids["patient.ali@teleactiv.demo"]
            sana_id = ids["patient.sana@teleactiv.demo"]
            dr_ayesha_id = ids["doctor.ayesha@teleactiv.demo"]
            dr_kamran_id = ids["doctor.kamran@teleactiv.demo"]

            # Sample 1: Eman — Mild Tension Headache (Self-Care, completed)
            conv1_id = str(uuid.uuid4())
            state1 = {
                "symptoms": ["headache", "mild fatigue"],
                "denied_symptoms": ["fever", "vision changes", "neck stiffness"],
                "duration": "since yesterday",
                "severity": "mild (3/10)",
                "age": 23,
                "pregnant": False,
                "existing_conditions": ["Migraine"],
            }
            summary1 = {
                "reason": "Mild tension-type headache for one day without fever, vision changes, or red-flag warning signs.",
                "next_steps": [
                    "Rest in a quiet, dimly lit room and stay hydrated.",
                    "Monitor whether the headache worsens or lasts beyond 48 hours.",
                    "Consult a General Physician if headaches become frequent.",
                ],
                "warning_signs": [
                    "Sudden thunderclap (worst-ever) headache",
                    "High fever with stiff neck or confusion",
                    "Blurred vision, facial drooping, or weakness on one side",
                ],
                "recommended_specialty": "General Physician",
            }
            conn.execute(
                """
                INSERT INTO public.conversations (
                    id, patient_id, title, language, status, urgency, recommended_specialty,
                    symptom_state, emergency_flags, triage_summary, created_at, updated_at
                )
                VALUES (%s, %s, %s, 'en', 'assessed', 'Self-Care', 'General Physician', %s::jsonb, '[]'::jsonb, %s::jsonb, %s, %s)
                """,
                (
                    conv1_id,
                    eman_id,
                    "Mild headache since yesterday",
                    json.dumps(state1),
                    json.dumps(summary1),
                    now - timedelta(days=1, hours=3),
                    now - timedelta(days=1, hours=2),
                ),
            )
            for role, text, mins in [
                ("user", "I have had a mild headache since yesterday and feel a bit tired.", 180),
                ("assistant", "I am sorry to hear about your headache. Have you noticed any fever, neck stiffness, or changes in your vision?", 179),
                ("user", "No fever or vision problems, pain is around 3 out of 10.", 178),
                ("assistant", "Preliminary Triage Level: Self-Care. Your symptoms appear mild without warning signs. Rest, hydrate, and see a doctor if symptoms worsen.", 177),
            ]:
                conn.execute(
                    """
                    INSERT INTO public.conversation_messages (conversation_id, role, content, language, created_at)
                    VALUES (%s, %s, %s, 'en', %s)
                    """,
                    (conv1_id, role, text, now - timedelta(days=1, minutes=mins)),
                )
            assess1_id = str(uuid.uuid4())
            conn.execute(
                """
                INSERT INTO public.assessments (
                    id, patient_id, conversation_id, title, urgency, symptoms_summary,
                    symptom_state, reason, next_steps, warning_signs, recommended_specialty,
                    rule_urgency, ml_urgency, ml_confidence, model_version, created_at
                )
                VALUES (%s, %s, %s, %s, 'Self-Care', %s, %s::jsonb, %s, %s::jsonb, %s::jsonb, 'General Physician', NULL, 'Self-Care', 0.89, 'v1.0.0', %s)
                """,
                (
                    assess1_id,
                    eman_id,
                    conv1_id,
                    "Mild headache since yesterday",
                    "Headache (mild, since yesterday), mild fatigue; denied fever, vision changes",
                    json.dumps(state1),
                    summary1["reason"],
                    json.dumps(summary1["next_steps"]),
                    json.dumps(summary1["warning_signs"]),
                    now - timedelta(days=1, hours=2),
                ),
            )

            # Sample 2: Ali Raza — High fever & persistent cough (Urgent -> pending request to Dr. Ayesha)
            conv2_id = str(uuid.uuid4())
            state2 = {
                "symptoms": ["high fever", "cough", "body aches"],
                "denied_symptoms": ["chest pain", "shortness of breath"],
                "duration": "3 days",
                "severity": "moderate to severe (7/10)",
                "age": 48,
                "pregnant": False,
                "existing_conditions": ["Hypertension"],
            }
            summary2 = {
                "reason": "Persistent high fever for 3 days with cough and body aches in an adult with hypertension warrants same-day medical evaluation.",
                "next_steps": [
                    "Arrange a same-day consultation with a General Physician.",
                    "Keep hydrated and monitor temperature regularly.",
                    "Go to an emergency department immediately if breathing becomes difficult.",
                ],
                "warning_signs": [
                    "Difficulty breathing or bluish lips",
                    "Chest pain or pressure",
                    "Confusion or inability to keep fluids down",
                ],
                "recommended_specialty": "General Physician",
            }
            conn.execute(
                """
                INSERT INTO public.conversations (
                    id, patient_id, title, language, status, urgency, recommended_specialty,
                    symptom_state, emergency_flags, triage_summary, created_at, updated_at
                )
                VALUES (%s, %s, %s, 'roman_ur', 'assessed', 'Urgent', 'General Physician', %s::jsonb, '[]'::jsonb, %s::jsonb, %s, %s)
                """,
                (
                    conv2_id,
                    ali_id,
                    "Tez bukhar aur khansi (3 din se)",
                    json.dumps(state2),
                    json.dumps(summary2),
                    now - timedelta(hours=3),
                    now - timedelta(hours=2, minutes=40),
                ),
            )
            assess2_id = str(uuid.uuid4())
            conn.execute(
                """
                INSERT INTO public.assessments (
                    id, patient_id, conversation_id, title, urgency, symptoms_summary,
                    symptom_state, reason, next_steps, warning_signs, recommended_specialty,
                    ml_urgency, ml_confidence, model_version, created_at
                )
                VALUES (%s, %s, %s, %s, 'Urgent', %s, %s::jsonb, %s, %s::jsonb, %s::jsonb, 'General Physician', 'Urgent', 0.84, 'v1.0.0', %s)
                """,
                (
                    assess2_id,
                    ali_id,
                    conv2_id,
                    "Tez bukhar aur khansi (3 din se)",
                    "High fever (3 days), cough, body aches; denied chest pain and breathlessness",
                    json.dumps(state2),
                    summary2["reason"],
                    json.dumps(summary2["next_steps"]),
                    json.dumps(summary2["warning_signs"]),
                    now - timedelta(hours=2, minutes=40),
                ),
            )
            snapshot2 = {
                "title": "Tez bukhar aur khansi (3 din se)",
                "urgency": "Urgent",
                "symptoms_summary": "High fever (3 days), cough, body aches; denied chest pain and breathlessness",
                "symptom_state": state2,
                "emergency_flags": [],
                "reason": summary2["reason"],
                "next_steps": summary2["next_steps"],
                "warning_signs": summary2["warning_signs"],
                "recommended_specialty": "General Physician",
            }
            req2_id = str(uuid.uuid4())
            conn.execute(
                """
                INSERT INTO public.consultation_requests (
                    id, patient_id, doctor_id, conversation_id, assessment_id,
                    urgency, status, patient_consent_shared, patient_notes, triage_snapshot, created_at
                )
                VALUES (%s, %s, %s, %s, %s, 'Urgent', 'pending', TRUE, %s, %s::jsonb, %s)
                """,
                (
                    req2_id,
                    ali_id,
                    dr_ayesha_id,
                    conv2_id,
                    assess2_id,
                    "Fever is around 102F since 3 days, please advise.",
                    json.dumps(snapshot2),
                    now - timedelta(hours=2),
                ),
            )
            conn.execute(
                """
                INSERT INTO public.notifications (user_id, type, title, body, payload, created_at)
                VALUES (%s, 'consultation_requested', 'New Urgent consultation request', %s, %s::jsonb, %s)
                """,
                (
                    dr_ayesha_id,
                    "Ali Raza requested a consultation (Urgent): Tez bukhar aur khansi (3 din se).",
                    json.dumps({"request_id": req2_id, "urgency": "Urgent"}),
                    now - timedelta(hours=2),
                ),
            )

            # Sample 3: Sana Malik — Recurring sore throat & earache (See a Doctor Soon -> pending request to Dr. Ayesha)
            conv3_id = str(uuid.uuid4())
            state3 = {
                "symptoms": ["sore throat", "earache"],
                "denied_symptoms": ["shortness of breath", "high fever"],
                "duration": "4 days",
                "severity": "moderate (5/10)",
                "age": 29,
                "pregnant": False,
                "existing_conditions": [],
            }
            summary3 = {
                "reason": "Sore throat with earache lasting 4 days should be examined by a doctor within 24–72 hours.",
                "next_steps": [
                    "Book a consultation with a General Physician within 1–3 days.",
                    "Drink warm fluids and rest your voice.",
                ],
                "warning_signs": [
                    "Difficulty swallowing saliva or breathing",
                    "High fever above 102°F or worsening severe ear pain",
                ],
                "recommended_specialty": "General Physician",
            }
            conn.execute(
                """
                INSERT INTO public.conversations (
                    id, patient_id, title, language, status, urgency, recommended_specialty,
                    symptom_state, emergency_flags, triage_summary, created_at, updated_at
                )
                VALUES (%s, %s, %s, 'en', 'assessed', 'See a Doctor Soon', 'General Physician', %s::jsonb, '[]'::jsonb, %s::jsonb, %s, %s)
                """,
                (
                    conv3_id,
                    sana_id,
                    "Sore throat and earache for 4 days",
                    json.dumps(state3),
                    json.dumps(summary3),
                    now - timedelta(hours=5),
                    now - timedelta(hours=4, minutes=45),
                ),
            )
            assess3_id = str(uuid.uuid4())
            conn.execute(
                """
                INSERT INTO public.assessments (
                    id, patient_id, conversation_id, title, urgency, symptoms_summary,
                    symptom_state, reason, next_steps, warning_signs, recommended_specialty,
                    ml_urgency, ml_confidence, model_version, created_at
                )
                VALUES (%s, %s, %s, %s, 'See a Doctor Soon', %s, %s::jsonb, %s, %s::jsonb, %s::jsonb, 'General Physician', 'See a Doctor Soon', 0.81, 'v1.0.0', %s)
                """,
                (
                    assess3_id,
                    sana_id,
                    conv3_id,
                    "Sore throat and earache for 4 days",
                    "Sore throat and earache (moderate, 4 days); denied high fever and breathing trouble",
                    json.dumps(state3),
                    summary3["reason"],
                    json.dumps(summary3["next_steps"]),
                    json.dumps(summary3["warning_signs"]),
                    now - timedelta(hours=4, minutes=45),
                ),
            )
            snapshot3 = {
                "title": "Sore throat and earache for 4 days",
                "urgency": "See a Doctor Soon",
                "symptoms_summary": "Sore throat and earache (moderate, 4 days)",
                "symptom_state": state3,
                "emergency_flags": [],
                "reason": summary3["reason"],
                "next_steps": summary3["next_steps"],
                "warning_signs": summary3["warning_signs"],
                "recommended_specialty": "General Physician",
            }
            req3_id = str(uuid.uuid4())
            conn.execute(
                """
                INSERT INTO public.consultation_requests (
                    id, patient_id, doctor_id, conversation_id, assessment_id,
                    urgency, status, patient_consent_shared, patient_notes, triage_snapshot, created_at
                )
                VALUES (%s, %s, %s, %s, %s, 'See a Doctor Soon', 'pending', TRUE, %s, %s::jsonb, %s)
                """,
                (
                    req3_id,
                    sana_id,
                    dr_ayesha_id,
                    conv3_id,
                    assess3_id,
                    "Throat hurts when swallowing for 4 days.",
                    json.dumps(snapshot3),
                    now - timedelta(hours=4),
                ),
            )

            # Sample 4: Completed consultation history for Eman with Dr. Kamran
            req4_id = str(uuid.uuid4())
            conn.execute(
                """
                INSERT INTO public.consultation_requests (
                    id, patient_id, doctor_id, conversation_id, assessment_id,
                    urgency, status, patient_consent_shared, patient_notes, doctor_notes,
                    triage_snapshot, created_at, responded_at, completed_at
                )
                VALUES (%s, %s, %s, %s, %s, 'Self-Care', 'completed', TRUE, %s, %s, %s::jsonb, %s, %s, %s)
                """,
                (
                    req4_id,
                    eman_id,
                    dr_kamran_id,
                    conv1_id,
                    assess1_id,
                    "Wanted to check if my mild headache relates to my migraine history.",
                    "Reviewed triage summary. Advised hydration, sleep hygiene, and headache diary.",
                    json.dumps(
                        {
                            "title": "Mild headache since yesterday",
                            "urgency": "Self-Care",
                            "symptoms_summary": "Headache (mild, since yesterday), mild fatigue",
                            "symptom_state": state1,
                            "emergency_flags": [],
                            "reason": summary1["reason"],
                            "next_steps": summary1["next_steps"],
                            "warning_signs": summary1["warning_signs"],
                            "recommended_specialty": "General Physician",
                        }
                    ),
                    now - timedelta(days=1),
                    now - timedelta(hours=22),
                    now - timedelta(hours=21),
                ),
            )

        conn.commit()

    return ids


if __name__ == "__main__":
    result = seed_all()
    print(f"Seed complete! Seeded {len(result)} demo accounts (1 admin, {len(DEMO_DOCTORS)} doctors, {len(DEMO_PATIENTS)} patients).")
