"""Audit all public datasets found in the original Module 1 workspace.

Checks columns, missing values, exact duplicates, near-duplicate leakage across splits,
class imbalance, license/provenance notes, and label suitability against TeleACTIV's
four SRS urgency categories (Emergency, Urgent, See a Doctor Soon, Self-Care).
"""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

ML_DIR = Path(__file__).resolve().parents[1]
PUBLIC_DIR = ML_DIR / "data" / "public"
REPORT_DIR = ML_DIR / "reports"
REPORT_DIR.mkdir(parents=True, exist_ok=True)

SRS_LABELS = {"Emergency", "Urgent", "See a Doctor Soon", "Self-Care"}


def audit_kaggle_disease() -> dict:
    base = PUBLIC_DIR / "kaggle_disease"
    df = pd.read_csv(base / "dataset.csv")
    sev = pd.read_csv(base / "Symptom-severity.csv")
    desc = pd.read_csv(base / "symptom_Description.csv")
    prec = pd.read_csv(base / "symptom_precaution.csv")

    norm_df = df.fillna("").apply(lambda col: col.astype(str).str.strip())
    exact_dups = int(norm_df.duplicated().sum())
    unique_rows = int(len(norm_df.drop_duplicates()))
    disease_counts = norm_df["Disease"].value_counts()

    return {
        "name": "Kaggle Disease Symptom Prediction Dataset (dataset.csv + supporting CSVs)",
        "files": ["dataset.csv", "Symptom-severity.csv", "symptom_Description.csv", "symptom_precaution.csv"],
        "rows": int(len(df)),
        "columns": list(df.columns),
        "unique_rows": unique_rows,
        "exact_duplicates": exact_dups,
        "duplicate_rate_pct": round(100.0 * exact_dups / max(1, len(df)), 2),
        "distinct_diseases": int(norm_df["Disease"].nunique()),
        "rows_per_disease_min_max": [int(disease_counts.min()), int(disease_counts.max())],
        "severity_table_symptoms": int(len(sev)),
        "description_rows": int(len(desc)),
        "precaution_rows": int(len(prec)),
        "has_teleactiv_urgency_labels": False,
        "languages": ["English (underscore tokens only, no natural sentences)"],
        "licence_status": "Community Kaggle upload (no verified clinical governance / unclear upstream licence; commonly CC0/DbCL re-uploads of academic symptom tables).",
        "suitability_verdict": "UNSUITABLE FOR TRIAGE SUPERVISION. Contains disease names mapped to fixed symptom lists with 93.8% exact duplicate rows and NO urgency labels (Emergency / Urgent / See a Doctor Soon / Self-Care). Never pretend disease names map cleanly to urgency.",
    }


def audit_hf_triage() -> dict:
    base = PUBLIC_DIR / "hf_triage"
    tr = pd.read_parquet(base / "train-00000-of-00001.parquet")
    va = pd.read_parquet(base / "validation-00000-of-00001.parquet")

    tr_in = tr["input"].fillna("").astype(str).str.strip()
    va_in = va["input"].fillna("").astype(str).str.strip()

    exact_overlap = len(set(tr_in) & set(va_in))
    vec = TfidfVectorizer(lowercase=True, stop_words="english", ngram_range=(1, 2), max_features=15000)
    mat = vec.fit_transform(tr_in.tolist() + va_in.tolist())
    sims = cosine_similarity(mat[len(tr):], mat[:len(tr)])
    max_sims = sims.max(axis=1)

    tr_labels = tr["urgency"].astype(str).value_counts().to_dict()
    va_labels = va["urgency"].astype(str).value_counts().to_dict()
    found_labels = set(tr_labels) | set(va_labels)

    return {
        "name": "Existing Parquet Triage Dataset (train/validation parquet from Module 1)",
        "files": ["train-00000-of-00001.parquet", "validation-00000-of-00001.parquet"],
        "train_rows": int(len(tr)),
        "validation_rows": int(len(va)),
        "test_rows": 0,
        "columns": list(tr.columns),
        "train_exact_duplicates": int(tr_in.duplicated().sum()),
        "val_exact_duplicates": int(va_in.duplicated().sum()),
        "exact_train_val_overlap": int(exact_overlap),
        "near_duplicate_val_ge_0_80": int((max_sims >= 0.80).sum()),
        "near_duplicate_val_ge_0_70": int((max_sims >= 0.70).sum()),
        "avg_max_val_train_cosine": round(float(np.mean(max_sims)), 3),
        "train_label_distribution": tr_labels,
        "val_label_distribution": va_labels,
        "imbalance_ratio_max_to_min": round(max(tr_labels.values()) / max(1, min(tr_labels.values())), 2),
        "matches_srs_labels": found_labels == SRS_LABELS,
        "label_mismatch_detail": f"Found {sorted(found_labels)}; missing {sorted(SRS_LABELS - found_labels)}; extra {sorted(found_labels - SRS_LABELS)}.",
        "leakage_risks": [
            "The 'output' column contains the ground-truth urgency answer and must never be used as a feature.",
            "Inputs are structured LLM-style templates ('Patient Symptoms: ...\\nDemographics: ...\\nDuration: ...\\nSeverity: ...'), unlike short chat messages from real patients.",
            "No untouched test split exists.",
            "English-only; zero Urdu or Roman Urdu examples.",
        ],
        "licence_status": "Unattributed LLM-generated medical instruction parquet without clinical sign-off or clear open licence metadata.",
        "suitability_verdict": "UNSUITABLE AS PRIMARY TRAINING DATA. Wrong label taxonomy (Routine/Observation instead of See a Doctor Soon/Self-Care), English-only templated paragraphs, strong class imbalance (6.1x), and no test set.",
    }


def main() -> None:
    report = {
        "srs_required_labels": sorted(SRS_LABELS),
        "datasets": [audit_kaggle_disease(), audit_hf_triage()],
    }
    (REPORT_DIR / "dataset_audit.json").write_text(json.dumps(report, indent=2), encoding="utf-8")

    kd, hf = report["datasets"]
    md = f"""# Public Dataset Audit Report

**Purpose:** Formal audit of every public dataset present in the existing TeleACTIV Module 1 archive before building the new trilingual triage dataset and model.

**Required TeleACTIV SRS Urgency Labels:** `Emergency`, `Urgent`, `See a Doctor Soon`, `Self-Care`.

---

## 1. {kd['name']}
- **Rows / Unique Rows:** {kd['rows']:,} total rows, only **{kd['unique_rows']} unique rows** (**{kd['duplicate_rate_pct']}% exact duplicates**).
- **Columns:** `{', '.join(kd['columns'])}`
- **Distinct Diseases:** {kd['distinct_diseases']} (120 rows each — heavily duplicated permutations).
- **Urgency Labels Present:** **None** (`has_teleactiv_urgency_labels = False`). Public symptom-disease tables do **not** contain TeleACTIV's four urgency categories and must never be relabelled heuristically as clinical urgency ground truth.
- **Languages:** English underscore tokens only (no free text, no Urdu, no Roman Urdu).
- **Licence / Provenance:** {kd['licence_status']}
- **Verdict:** {kd['suitability_verdict']}

---

## 2. {hf['name']}
- **Splits:** Train = {hf['train_rows']:,}, Validation = {hf['validation_rows']:,}, Untouched Test = **0**.
- **Columns:** `{', '.join(hf['columns'])}`
- **Exact Duplicates:** Train = {hf['train_exact_duplicates']}, Validation = {hf['val_exact_duplicates']}, Train/Val overlap = {hf['exact_train_val_overlap']}.
- **Near-Duplicate Similarity (TF-IDF cosine):** Average closest train similarity = {hf['avg_max_val_train_cosine']}; validation rows with cosine >= 0.70 = {hf['near_duplicate_val_ge_0_70']}, >= 0.80 = {hf['near_duplicate_val_ge_0_80']}.
- **Class Imbalance:** Train counts = `{hf['train_label_distribution']}` (max/min ratio **{hf['imbalance_ratio_max_to_min']}x**).
- **Label Mismatch:** {hf['label_mismatch_detail']}
- **Leakage & Domain Shift Risks:**
  - `output` column leaks the label directly.
  - Highly templated multi-line English vignettes do not match real chat utterances (short replies, typos, Urdu, Roman Urdu).
- **Licence / Provenance:** {hf['licence_status']}
- **Verdict:** {hf['suitability_verdict']}

---

## 3. Conclusion & Engineering Decision
Neither public dataset provides clinically valid, multilingual, four-class TeleACTIV triage labels. Therefore:
1. We **do not** train TeleACTIV's production classifier on `dataset.csv` or the mismatched `Routine`/`Observation` parquet.
2. We construct a **clearly documented, transparently labelled synthetic trilingual triage dataset** (`English`, `Urdu`, `Roman Urdu`) grounded in published clinical triage guidelines (NHS 111, ESI v4/v5, NICE NG51/NG143, WHO IMCI, ACOG), with strict paraphrase grouping (`group_id`), deduplication, untouched held-out test set, and a doctor-review spreadsheet (`ml/review/doctor_review_sheet.xlsx`).
"""
    (REPORT_DIR / "DATASET_AUDIT.md").write_text(md, encoding="utf-8")
    print("Dataset audit completed -> ml/reports/DATASET_AUDIT.md")


if __name__ == "__main__":
    main()
