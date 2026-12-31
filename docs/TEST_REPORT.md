# TeleACTIV Verification & Test Report

## 1. What Was Tested and Verified Locally

| Verification Area | Command / Tool | Result |
| :--- | :--- | :--- |
| **PostgreSQL Schema, Triggers & Seed** | Real PostgreSQL 19.0 (`database/schema.sql`, `database/rls.sql`, `backend/scripts/seed.py`) | **Passed** — 8 tables, status transition & approval triggers, duplicate-pending unique index, 15 seeded demo accounts (1 admin, 11 doctors, 3 patients). |
| **Real PostgreSQL Row-Level Security (RLS)** | `pytest backend/tests/test_api_and_rls.py` (`SET LOCAL ROLE authenticated`) | **Passed** — Confirmed doctors see only patients who requested them, zero raw patient chats, zero unrequested patient profiles, and cannot self-approve in SQL. |
| **Trilingual Red-Flag Safety Rules** | `pytest backend/tests/test_red_flags.py` (45 parametrized cases) | **Passed (45/45)** — All 9 emergency categories in English, Urdu, and Roman Urdu + negated/mild non-trigger checks + compassionate crisis helplines (`1122`, `0311-7786264`). |
| **200+ Chat Scenarios & Privacy** | `pytest backend/tests/test_chat_scenarios_200.py` (219 tests) | **Passed (219/219)** — Greetings, off-topic redirect, general health Q&A, medication/dose refusal, multi-turn context (`yes`/`no`/`since yesterday`/`a bit worse`), corrections, topic changes, English/Urdu/Roman Urdu/mixed/typos, non-repetition, mild non-over-triage, PII redaction. |
| **API Contracts & Full E2E Journey** | `pytest backend/tests/test_api_and_rls.py backend/tests/test_full_e2e_journey.py` | **Passed** — Patient sign-up -> AI consent -> multi-turn triage -> assessment history & `.md` export -> new doctor sign-up (`pending`) -> Admin approval -> Best Match recommendation -> consent-gated request -> live notifications -> Doctor Accept & Complete -> soft-delete preserves doctor summary. |
| **Total Pytest Suite** | `pytest backend/tests -q` (with real PostgreSQL 19) | **268 passed, 0 failed** in 6.73s. |
| **ML Pipeline & Audits** | `audit_public_datasets.py`, `generate_synthetic_dataset.py`, `train_and_evaluate.py`, `evaluate_manual_tests.py` | **Passed** — 1,060 unique rows across 80 grouped families (0 group/text leakage), 7 models compared via 5-fold StratifiedGroupKFold, calibrated `tfidf_clinical_linearsvm` (`v1.0.0`) saved & verified (Untouched Test: EmRec=0.791, UrRec=0.491, MacroF1=0.684, OverTriage=0.158; 12 Manual Tests: 92% accuracy, 100% Em/Ur recall). |
| **Frontend Production Build** | `cd frontend && npm run build` (Vite 6.4.6 + React 19) | **Passed** — 1,638 modules compiled cleanly with zero errors (`dist/assets/index-*.js` 90.23 kB gzipped). |
| **Zip Hygiene Audit** | Packaging & inspection script | **Passed** — Verified zero `.env`, zero real secrets, zero `node_modules/`, zero `.venv/`, zero `__pycache__/`. |

---

## 2. What Could NOT Be Tested Locally (And How You Can Verify It)
1. **Live Cloud Supabase Auth (`AUTH_MODE=supabase`)**: No personal Supabase API keys were committed or run against your cloud project during packaging. All SQL schemas, triggers, and RLS policies were verified verbatim on local PostgreSQL 19 with `local_auth_shim.sql`. When you paste `database/schema.sql` and `database/rls.sql` into your Supabase SQL Editor and add your Supabase keys to `.env`, set `AUTH_MODE=supabase` and run `seed.py`.
2. **Live External Gemini API Calls**: No personal `GEMINI_API_KEY` was used during automated tests (`LLM_PROVIDER=none` tested the full offline guided fallback and PII redaction). Once you add `GEMINI_API_KEY` to `.env` and grant AI consent in the Patient Portal, the backend calls Gemini (`gemini-3.5-flash-lite` by default) automatically and falls back cleanly if the API times out or errors.
3. **Licensed Clinician Review of the Synthetic Dataset**: `ml/review/doctor_review_sheet.xlsx` and `.csv` (240 representative trilingual cases) are prepared and ready for a real doctor to audit and sign off.
4. **Module 2 Features (Intentionally Disabled)**: Live WebRTC/audio consultations, real-time vocal stress analysis, and electronic prescriptions are visibly implemented in the UI as **"Coming soon"** with all actions disabled and zero simulated data, as scoped for Module 1.
