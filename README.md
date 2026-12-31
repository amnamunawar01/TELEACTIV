# TeleACTIV — AI Symptom Triage & Telemedicine Platform (Module 1)

Final Year Project (Group A4) — Department of Software Engineering, Foundation University School of Science and Technology (FUSST).

TeleACTIV is a web-based telemedicine platform featuring a multilingual AI symptom-triage chatbot (**English, Urdu RTL, and Roman Urdu**), a calibrated scikit-learn triage classifier, deterministic red-flag emergency safety rules, doctor recommendations, consultation requests, and a real-time urgency-sorted doctor triage queue.
---

## Module 1 Scope vs. Module 2 ("Coming soon")
- **Fully Working in Module 1:**
  - Unified React + Vite web app (Patient, Doctor, and Admin roles) with shared deep teal (`#1B6B58`) theme, dark mode, responsive layout, and automatic Urdu right-to-left (RTL) display.
  - Patient & Doctor sign-up/login with persistent sessions across refresh, doctor approval workflow, and Supabase PostgreSQL + Row-Level Security (RLS).
  - Natural AI symptom triage chatbot (Gemini backend provider, easily swappable to OpenAI-compatible, PII redacted, explicit consent, full offline guided fallback) assigning strictly one of 4 urgency levels: **`Emergency`**, **`Urgent`**, **`See a Doctor Soon`**, or **`Self-Care`**.
  - Fixed trilingual red-flag safety rules (including compassionate suicide/self-harm crisis response with Pakistan 1122 & Umang 24/7 helpline `0311-7786264`).
  - Saved chats with auto titles, search, rename, delete (preserving doctor-shared records), "What you have shared" live panel, quick replies, assessment history, symptom timeline, and downloadable `.md` triage summary.
  - "Find a Doctor" with Best Match + transparent match reasons, specialization/fee/language/availability filters, emergency-advice-first gating, consent-based consultation requests, duplicate pending blocking, live SSE notifications, and urgency-sorted doctor queue (Accept / Decline / Complete / Cancel).
  - Reproducible ML pipeline with public dataset audit, trilingual synthetic corpus, doctor review spreadsheet, grouped cross-validation, probability calibration, model card, and manual test evaluator.
- **Visible Frontend Only — Labeled "Coming soon" (Zero Fake Data):**
  - Live Audio Consultation (SRS FR-08, FR-13)
  - Real-Time Vocal Stress Indicators (SRS FR-14)
  - Electronic Prescriptions (SRS FR-09, FR-15)
([aistudio.google.com/apikey](https://aistudio.google.com/apikey))

