# Public Dataset Audit Report

**Purpose:** Formal audit of every public dataset present in the existing TeleACTIV Module 1 archive before building the new trilingual triage dataset and model.

**Required TeleACTIV SRS Urgency Labels:** `Emergency`, `Urgent`, `See a Doctor Soon`, `Self-Care`.

---

## 1. Kaggle Disease Symptom Prediction Dataset (dataset.csv + supporting CSVs)
- **Rows / Unique Rows:** 4,920 total rows, only **304 unique rows** (**93.82% exact duplicates**).
- **Columns:** `Disease, Symptom_1, Symptom_2, Symptom_3, Symptom_4, Symptom_5, Symptom_6, Symptom_7, Symptom_8, Symptom_9, Symptom_10, Symptom_11, Symptom_12, Symptom_13, Symptom_14, Symptom_15, Symptom_16, Symptom_17`
- **Distinct Diseases:** 41 (120 rows each — heavily duplicated permutations).
- **Urgency Labels Present:** **None** (`has_teleactiv_urgency_labels = False`). Public symptom-disease tables do **not** contain TeleACTIV's four urgency categories and must never be relabelled heuristically as clinical urgency ground truth.
- **Languages:** English underscore tokens only (no free text, no Urdu, no Roman Urdu).
- **Licence / Provenance:** Community Kaggle upload (no verified clinical governance / unclear upstream licence; commonly CC0/DbCL re-uploads of academic symptom tables).
- **Verdict:** UNSUITABLE FOR TRIAGE SUPERVISION. Contains disease names mapped to fixed symptom lists with 93.8% exact duplicate rows and NO urgency labels (Emergency / Urgent / See a Doctor Soon / Self-Care). Never pretend disease names map cleanly to urgency.

---

## 2. Existing Parquet Triage Dataset (train/validation parquet from Module 1)
- **Splits:** Train = 1,112, Validation = 278, Untouched Test = **0**.
- **Columns:** `instruction, input, output, specialty, urgency, confidence, id`
- **Exact Duplicates:** Train = 4, Validation = 1, Train/Val overlap = 0.
- **Near-Duplicate Similarity (TF-IDF cosine):** Average closest train similarity = 0.173; validation rows with cosine >= 0.70 = 5, >= 0.80 = 0.
- **Class Imbalance:** Train counts = `{'Routine': 547, 'Urgent': 381, 'Emergency': 95, 'Observation': 89}` (max/min ratio **6.15x**).
- **Label Mismatch:** Found ['Emergency', 'Observation', 'Routine', 'Urgent']; missing ['See a Doctor Soon', 'Self-Care']; extra ['Observation', 'Routine'].
- **Leakage & Domain Shift Risks:**
  - `output` column leaks the label directly.
  - Highly templated multi-line English vignettes do not match real chat utterances (short replies, typos, Urdu, Roman Urdu).
- **Licence / Provenance:** Unattributed LLM-generated medical instruction parquet without clinical sign-off or clear open licence metadata.
- **Verdict:** UNSUITABLE AS PRIMARY TRAINING DATA. Wrong label taxonomy (Routine/Observation instead of See a Doctor Soon/Self-Care), English-only templated paragraphs, strong class imbalance (6.1x), and no test set.

---

## 3. Conclusion & Engineering Decision
Neither public dataset provides clinically valid, multilingual, four-class TeleACTIV triage labels. Therefore:
1. We **do not** train TeleACTIV's production classifier on `dataset.csv` or the mismatched `Routine`/`Observation` parquet.
2. We construct a **clearly documented, transparently labelled synthetic trilingual triage dataset** (`English`, `Urdu`, `Roman Urdu`) grounded in published clinical triage guidelines (NHS 111, ESI v4/v5, NICE NG51/NG143, WHO IMCI, ACOG), with strict paraphrase grouping (`group_id`), deduplication, untouched held-out test set, and a doctor-review spreadsheet (`ml/review/doctor_review_sheet.xlsx`).
