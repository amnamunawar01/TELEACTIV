# Existing Module 1 Code Review (`archive/TeleActive`)

This document summarizes running and auditing the existing TeleActive Module 1 prototype before rebuilding it.

## 1. Execution Results
- **Unit/Contract Tests (`pytest tests`)**: 52 passed (15 subtests) with 5 `InconsistentVersionWarning` warnings because `intent_model.joblib` was pickled with scikit-learn 1.9.1.
- **Model Probe (`dataset/m1/triage_baseline.joblib`)**:
  - Trained on `triage_data/train-00000-of-00001.parquet` (1,112 rows) with labels `Routine`, `Urgent`, `Emergency`, `Observation` — **not** the SRS labels (`Emergency`, `Urgent`, `See a Doctor Soon`, `Self-Care`).
  - Mild inputs failed badly: `"I have a runny nose"` -> `Urgent`; `"I have a mild headache since yesterday"` -> `Observation`; `"mujhe bukhar hai"` -> `Urgent`; `"مجھے سینے میں درد ہے"` (Urdu chest pain) -> `Urgent` (missed Emergency); `"my baby is 2 months old and has fever"` -> `Urgent` (missed infant Emergency red flag).
- **Database & Secrets**:
  - `.env` contained live Supabase credentials and a hardcoded `SECRET_KEY` in the project archive.
  - `main.py` creates `conversations` referencing `patients(id)` **before** `CREATE TABLE IF NOT EXISTS patients`, which crashes on a fresh database!

## 2. Critical Problems Found

| Area | Problem in Old Code | Fix in Rebuild |
| :--- | :--- | :--- |
| **Urgency Labels** | Model and backend used `Routine` / `Observation` instead of SRS labels `See a Doctor Soon` / `Self-Care`. | Standardized strictly to `Emergency`, `Urgent`, `See a Doctor Soon`, `Self-Care`. |
| **Database & Auth** | Custom `patients` table with manual JWT instead of Supabase Auth + RLS; `conversations` created before `patients`; no `doctors`, `consultations`, `notifications`, or RLS policies. | Full Supabase PostgreSQL schema referencing `auth.users`, complete RLS policies, status-transition triggers, and Supabase Auth integration (with isolated local test mode). |
| **Session Persistence** | Frontend stored JWT only in React `useState` — refreshing the page logged the user out (even noted in the UI sidebar). | Persisted session securely with automatic token restoration/refresh on page load. |
| **Chatbot Capabilities** | Rigid regex state machine supporting only 11 symptoms in English; refused medical questions; could not handle Urdu, Roman Urdu, spelling mistakes, age, pregnancy, or general health queries; hard 30-message cap. | Natural LLM-backed chatbot (Gemini default, swappable provider) with trilingual support (English, Urdu RTL, Roman Urdu), PII stripping, explicit consent, structured state tracking, and full offline guided fallback. |
| **Red-Flag Safety** | Only 7 English regex patterns; missed suicide/self-harm, pregnancy emergencies, infant fever/lethargy, and all Urdu / Roman Urdu emergencies. | Deterministic trilingual red-flag engine covering all 9 clinical categories (including compassionate suicide/self-harm crisis response) running before ML and AI on every turn. |
| **ML Pipeline & Data** | Single TF-IDF + LogisticRegression baseline on English-only synthetic LLM parquet without grouped splitting, calibration, or test set; Kaggle `dataset.csv` had 4,920 rows with only 304 unique combinations and no urgency labels. | Full audit of public datasets; documented trilingual synthetic triage dataset with clinical guidance citations and doctor-review export; grouped splits preventing paraphrase leakage; multi-model comparison with calibration and Emergency-recall-first selection. |
| **Doctor Side & Flow** | Completely missing in backend and frontend (SRS Figures 3.5–3.9 were mockups from a separate Next.js demo). | Unified React + Vite app with Patient, Doctor, and Admin roles, shared deep teal theme (`#1B6B58`), doctor recommendations, consultation requests, live notifications, urgency-sorted queue, and doctor approval flow. |
| **History & Chats** | Saved chats titled `"Conversation 1"` with no rename, search, delete, or summary title; history displayed raw JSON stringified dicts; emergencies were excluded from history. | Auto-generated short titles, rename/search/delete (preserving doctor-shared records), rich assessment history cards linked back to chats, and emergency assessments preserved. |
| **SRS Scope Clarity** | No Coming Soon boundaries for Module 2 features. | Audio consultations, vocal stress indicators, and e-prescriptions visibly shown where SRS specifies them, clearly labeled `"Coming soon"` with disabled actions and zero fake data. |

## 3. What Was Reused / Adapted
- **Design Identity**: Deep teal green (`#1B6B58`), clean white cards, light grey-green canvas (`#f5f8f6`), DM Sans / Manrope typography, and the "What you have shared" sidebar concept from Figures 3.0–3.4.
- **Safety Philosophy**: Never silently downgrading an emergency flag once triggered, keeping negation-aware symptom parsing, and keeping a deterministic fallback when external models fail.
- **Public Datasets Audited**: Both `triage_data/*.parquet` and `dataset/*.csv` were retained in `ml/data/public/` strictly for formal audit documentation (not misrepresented as labelled with TeleACTIV's four urgency categories).
