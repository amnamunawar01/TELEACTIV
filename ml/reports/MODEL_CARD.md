# Model Card — TeleACTIV Symptom Triage Classifier (`v1.0.0`)

## Model Details
- **Model File:** `ml/models/triage_model.joblib`
- **Architecture:** `tfidf_clinical_linearsvm` with sigmoid probability calibration (`CalibratedClassifierCV`)
- **Classes:** `Emergency`, `Urgent`, `See a Doctor Soon`, `Self-Care`
- **Supported Languages:** English (`en`), Urdu script (`ur`), Roman Urdu (`roman_ur`)
- **Decision Thresholds (validation-tuned):** `Emergency >= 0.5`, `Urgent >= 0.35`
- **Version / Date:** `v1.0.0` (2026-12-28)

## Intended Use
- Provide a **preliminary statistical urgency signal** inside the TeleACTIV FYP telemedicine prototype alongside fixed red-flag safety rules and an optional consenting LLM.
- **Out-of-Scope / Prohibited Use:** Never use as a standalone diagnostic device, never prescribe or recommend personal medication doses, and never delay calling emergency services (1122 / 911 / 999).

## Training Data & Governance
- **Source:** Synthetic trilingual corpus (`ml/data/synthetic/`) authored from NHS 111, ESI v4/v5, NICE NG51/NG143, WHO IMCI, and ACOG guidance.
- **Known Gap:** Not trained on real hospital EHR data. Clinician audit sheet exported at `ml/review/doctor_review_sheet.xlsx` for medical review.

## Honest Evaluation Summary (Untouched Grouped Test Split, n=209)
- Emergency Recall: **0.791**
- Urgent Recall: **0.491**
- Macro F1: **0.684**
- Over-Triage Rate: **0.158**

## Limitations & Safety Mitigations
- Statistical bag-of-n-grams models can struggle with unseen clinical idioms and complex multi-clause negation.
- Mitigated in TeleACTIV by: (1) deterministic trilingual red-flag rules running first on every turn, (2) negation-aware symptom-state extraction, (3) taking the most urgent level across rules, ML, and AI, and (4) explicit non-diagnosis disclaimers on every assessment.
