"""Evaluate hand-written manual test cases separately from the training/validation/test splits.

Usage:
    python ml/scripts/evaluate_manual_tests.py
    python ml/scripts/evaluate_manual_tests.py --input ml/manual_tests/my_custom_cases.csv

Evaluates BOTH:
1. The standalone ML triage model (`ml/models/triage_model.joblib`)
2. The combined Safety Rules + ML pipeline (how TeleACTIV operates in production)
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

import pandas as pd
from sklearn.metrics import classification_report, confusion_matrix

ML_DIR = Path(__file__).resolve().parents[1]
BACKEND_DIR = ML_DIR.parent / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.triage.ml_model import TriageMLPredictor, max_urgency  # noqa: E402
from app.triage.red_flags import check_red_flags  # noqa: E402

LABELS = ["Emergency", "Urgent", "See a Doctor Soon", "Self-Care"]
DEFAULT_FILE = ML_DIR / "manual_tests" / "manual_test_template.csv"


def main() -> None:
    parser = argparse.ArgumentParser(description="Evaluate hand-written TeleACTIV triage test cases.")
    parser.add_argument("--input", type=Path, default=DEFAULT_FILE, help="Path to CSV with text and expected_urgency columns.")
    args = parser.parse_args()

    df = pd.read_csv(args.input)
    required = {"text", "expected_urgency"}
    if not required <= set(df.columns):
        raise SystemExit(f"CSV must contain columns: {sorted(required)}")

    df = df.dropna(subset=["text", "expected_urgency"]).reset_index(drop=True)
    predictor = TriageMLPredictor()
    if not predictor.is_ready:
        raise SystemExit("Trained model not found. Run ml/scripts/train_and_evaluate.py first.")

    ml_preds = []
    combined_preds = []
    rf_triggered = []

    for _, row in df.iterrows():
        text = str(row["text"])
        rf = check_red_flags(text)
        ml = predictor.predict(text)
        ml_u = ml["urgency"] or "See a Doctor Soon"
        comb_u = max_urgency(rf.urgency, ml_u)
        ml_preds.append(ml_u)
        combined_preds.append(comb_u)
        rf_triggered.append(",".join(rf.flags) if rf.flags else "")

    df["ml_predicted"] = ml_preds
    df["red_flag_triggered"] = rf_triggered
    df["combined_predicted"] = combined_preds
    df["combined_correct"] = df["expected_urgency"] == df["combined_predicted"]

    out_csv = ML_DIR / "reports" / "manual_test_results.csv"
    df.to_csv(out_csv, index=False, encoding="utf-8-sig")

    print(f"Evaluated {len(df)} hand-written test cases from {args.input.name}")
    print("\n--- Standalone ML Model ---")
    print(classification_report(df["expected_urgency"], df["ml_predicted"], labels=LABELS, zero_division=0))

    print("--- Production Rules + ML Combined ---")
    print(classification_report(df["expected_urgency"], df["combined_predicted"], labels=LABELS, zero_division=0))
    print("Confusion Matrix (rows=True, cols=Pred):", LABELS)
    print(confusion_matrix(df["expected_urgency"], df["combined_predicted"], labels=LABELS))
    print(f"\nDetailed row-by-row output saved to: {out_csv}")


if __name__ == "__main__":
    main()
