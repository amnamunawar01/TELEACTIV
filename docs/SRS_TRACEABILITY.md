# SRS Traceability Matrix (TeleACTIV SRS v1.3)

Maps every Functional Requirement (FR-01 to FR-15), Traceability Row (T-01 to T-14), UI Figure (3.0–3.9), and Non-Functional Requirement (Sec 4.1–4.3) in the attached SRS to exact code modules, database tables, and automated tests.

## 1. Functional Requirements & Traceability Rows

| SRS ID | Trace ID | Requirement | Module 1 Status | Implementation Location | Verified By |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **FR-01** | T-01 | Patient account creation & login | **Implemented** | `backend/app/routers/auth.py`, `frontend/src/pages/AuthPage.jsx` | `test_api_and_rls.py`, `test_full_e2e_journey.py` |
| **FR-02** | T-02 | Enter symptoms for triage/chat | **Implemented** | `backend/app/routers/chat.py`, `frontend/src/pages/PatientPortal.jsx` | `test_chat_scenarios_200.py`, `test_full_e2e_journey.py` |
| **FR-03** | T-05 | View preliminary triage results | **Implemented** | `backend/app/triage/engine.py`, `frontend/src/components/UrgencyBadge.jsx` | `test_chat_scenarios_200.py` |
| **FR-04** | T-03 | Conversational chatbot + follow-up questions | **Implemented** | `backend/app/triage/{engine,state,llm_provider}.py` | `test_chat_scenarios_200.py` (220+ scenarios) |
| **FR-05** | T-04 | Communication & assessment history | **Implemented** | `conversations`, `conversation_messages`, `assessments`, `PatientPortal.jsx` | `test_api_and_rls.py` |
| **FR-06** | T-05 | Classify into Emergency, Urgent, See a Doctor Soon, Self-Care (no diagnosis) | **Implemented** | `backend/app/triage/{red_flags,ml_model,engine}.py`, `ml/models/triage_model.joblib` | `test_red_flags.py`, `test_chat_scenarios_200.py`, `train_and_evaluate.py` |
| **FR-07** | T-06 | View recommended doctors' profiles | **Implemented** | `backend/app/services/doctor_matcher.py`, `backend/app/routers/doctors.py`, `PatientPortal.jsx` | `test_full_e2e_journey.py` |
| **FR-08** | T-07 | Send consultation request; audio call on accept | **Request working; Audio call Coming soon** | `backend/app/routers/consultations.py`, `ComingSoonPanel.jsx` | `test_api_and_rls.py`, `test_full_e2e_journey.py` |
| **FR-09** | T-08 | Patient view electronic prescription | **Frontend Coming soon** | `PatientPortal.jsx` (Prescriptions tab), `coming_soon.py` | `test_api_and_rls.py` (zero fake data check) |
| **FR-10** | T-09 | Doctor secure login / sign up (+ approval) | **Implemented** | `auth.py`, `admin.py`, `AuthPage.jsx`, `AdminPortal.jsx` | `test_api_and_rls.py`, `test_full_e2e_journey.py` |
| **FR-11** | T-10 | Doctor view patient queue (urgency sorted) | **Implemented** | `consultations.py`, `DoctorPortal.jsx`, `urgency_rank` column | `test_api_and_rls.py` |
| **FR-12** | T-14 | Doctor view patient triage summary | **Implemented** | `triage_snapshot` JSONB, `DoctorPortal.jsx` detail modal | `test_api_and_rls.py`, `test_full_e2e_journey.py` |
| **FR-13** | T-11 | Doctor accept/decline/complete requests; audio call | **Accept/Decline/Complete working; Audio Coming soon** | `consultations.py`, `DoctorPortal.jsx` | `test_full_e2e_journey.py` |
| **FR-14** | T-12 | Vocal stress indicators during calls | **Frontend Coming soon** | `DoctorPortal.jsx`, `ComingSoonPanel.jsx`, `coming_soon.py` | `test_api_and_rls.py` |
| **FR-15** | T-13 | Doctor issue e-prescription | **Frontend Coming soon** | `DoctorPortal.jsx` (Prescriptions tab matching Fig 3.6, disabled) | `test_api_and_rls.py` |

## 2. SRS User Interface Figures (3.0–3.9)

| SRS Figure | Screen | Implementation |
| :--- | :--- | :--- |
| **Fig 3.0** | Patient Login | `frontend/src/pages/AuthPage.jsx` (shared `#1B6B58` teal theme) |
| **Fig 3.1** | Patient Dashboard + Guided Chatbot + "What you have shared" | `frontend/src/pages/PatientPortal.jsx` (Symptom Chat tab) |
| **Fig 3.2** | Symptom Input & Disclaimer | `PatientPortal.jsx` composer + inline non-diagnosis notices |
| **Fig 3.3** | Assessment History | `PatientPortal.jsx` (Assessment History + Symptom Timeline + Download Summary) |
| **Fig 3.4** | Multi-turn Chat with Quick Replies | `PatientPortal.jsx` (clickable quick replies + Urdu RTL bubbles) |
| **Fig 3.5** | Doctor Profile (`DOC-001`, Dr. Ayesha Khan) | `frontend/src/pages/DoctorPortal.jsx` (Profile tab, unified teal theme) |
| **Fig 3.6** | Doctor Prescriptions | `DoctorPortal.jsx` (Prescriptions tab — disabled & labeled `"Coming soon"`) |
| **Fig 3.7** | Doctor Consultations (Incoming/Active + History + Accept/Decline) | `DoctorPortal.jsx` (Consultations tab + live SSE updates) |
| **Fig 3.8** | Doctor Patients List (searchable + urgency badges) | `DoctorPortal.jsx` (Patients tab — strictly scoped to requested patients) |
| **Fig 3.9** | Doctor Login | `frontend/src/pages/AuthPage.jsx` (unified role-aware Sign In + Doctor Sign Up) |

## 3. Non-Functional Requirements (SRS Chapter 4)
- **4.1 Performance:** Vite production bundle < 91 kB gzipped; deterministic red-flag & ML inference < 50ms; LLM provider timeout capped at 8s (< 10s SRS limit) with immediate graceful fallback.
- **4.2.1 Safety:** Fixed trilingual red-flag engine runs first; non-diagnosis disclaimers displayed everywhere; Emergency alerts prioritize calling 1122 / ER before doctor booking; compassionate crisis helpline for suicide/self-harm.
- **4.2.2 Security & Privacy:** Supabase Auth / Argon2 password hashing; strict PostgreSQL RLS (`database/rls.sql`); PII redaction before external AI; explicit consent required for external AI AND for sharing triage summaries with doctors; sanitized 500 error handler never leaks secrets.
- **4.3 Quality Attributes:** Modular backend/frontend/ML layout; full English/Urdu RTL/Roman Urdu support; dark mode; keyboard accessible focus styles; 240+ automated tests.
