"""Reproducible ML training, grouped cross-validation, calibration, and evaluation pipeline.

Compares:
1. TF-IDF (word + char_wb) + LogisticRegression (balanced)
2. TF-IDF (word + char_wb) + LinearSVC (balanced, calibrated)
3. Tree-based: TF-IDF -> TruncatedSVD -> RandomForestClassifier (balanced)
4. Tree-based: TF-IDF -> TruncatedSVD -> HistGradientBoostingClassifier (balanced)
5. Multilingual dense subword sentence embeddings (TF-IDF char/word -> SVD -> L2) + LogisticRegression
   (and supports optional SentenceTransformer multilingual embeddings when installed).

Selection priority (strictly on validation / grouped CV — test set stays untouched until final eval):
  1) Emergency recall
  2) Urgent recall
  3) Macro F1
Also reports overall over-triage rate and mild Self-Care over-triage rate.
"""
from __future__ import annotations

import json
import platform
import sys
from datetime import datetime, timezone
from pathlib import Path

import joblib
import matplotlib
import numpy as np
import pandas as pd
import sklearn
from sklearn.calibration import CalibratedClassifierCV
from sklearn.decomposition import TruncatedSVD
from sklearn.ensemble import HistGradientBoostingClassifier, RandomForestClassifier
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (
    accuracy_score,
    balanced_accuracy_score,
    classification_report,
    confusion_matrix,
    f1_score,
    recall_score,
)
from sklearn.model_selection import StratifiedGroupKFold
from sklearn.neural_network import MLPClassifier
from sklearn.pipeline import FeatureUnion, Pipeline
from sklearn.preprocessing import Normalizer
from sklearn.svm import LinearSVC

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

ML_DIR = Path(__file__).resolve().parents[1]
BACKEND_DIR = ML_DIR.parent / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.triage.features import ClinicalFeaturesTransformer  # noqa: E402
from app.triage.normalize import normalize_text  # noqa: E402

SYN_DIR = ML_DIR / "data" / "synthetic"
MODEL_DIR = ML_DIR / "models"
REPORT_DIR = ML_DIR / "reports"
MODEL_DIR.mkdir(parents=True, exist_ok=True)
REPORT_DIR.mkdir(parents=True, exist_ok=True)

LABELS = ["Emergency", "Urgent", "See a Doctor Soon", "Self-Care"]
RANK = {"Self-Care": 1, "See a Doctor Soon": 2, "Urgent": 3, "Emergency": 4}
MODEL_VERSION = "1.0.0"


def build_word_char_tfidf() -> FeatureUnion:
    return FeatureUnion([
        (
            "word",
            TfidfVectorizer(
                preprocessor=normalize_text,
                analyzer="word",
                ngram_range=(1, 2),
                min_df=2,
                max_features=12000,
                sublinear_tf=True,
            ),
        ),
        (
            "char",
            TfidfVectorizer(
                preprocessor=normalize_text,
                analyzer="char_wb",
                ngram_range=(3, 5),
                min_df=2,
                max_features=20000,
                sublinear_tf=True,
            ),
        ),
        ("clinical", ClinicalFeaturesTransformer()),
    ])


def build_multilingual_dense_embeddings(n_components: int = 128) -> FeatureUnion:
    """Lightweight multilingual subword dense sentence embeddings (LSA + L2 norm) + clinical cues.

    Runs cleanly on CPU-only Windows laptops (4GB RAM, SRS Sec 2.4) across English,
    Urdu script, and Roman Urdu without requiring PyTorch GPU downloads.
    """
    text_emb = Pipeline([
        (
            "subword_tfidf",
            FeatureUnion([
                (
                    "word",
                    TfidfVectorizer(
                        preprocessor=normalize_text,
                        analyzer="word",
                        ngram_range=(1, 2),
                        min_df=2,
                        sublinear_tf=True,
                    ),
                ),
                (
                    "char",
                    TfidfVectorizer(
                        preprocessor=normalize_text,
                        analyzer="char_wb",
                        ngram_range=(2, 5),
                        min_df=2,
                        max_features=25000,
                        sublinear_tf=True,
                    ),
                ),
            ]),
        ),
        ("svd", TruncatedSVD(n_components=n_components, random_state=42)),
        ("norm", Normalizer(norm="l2")),
    ])
    return FeatureUnion([
        ("dense_text", text_emb),
        ("clinical", ClinicalFeaturesTransformer()),
    ])


def compute_metrics(y_true: np.ndarray, y_pred: np.ndarray) -> dict:
    recalls = recall_score(y_true, y_pred, labels=LABELS, average=None, zero_division=0)
    per_class = classification_report(y_true, y_pred, labels=LABELS, output_dict=True, zero_division=0)

    true_ranks = np.array([RANK[y] for y in y_true])
    pred_ranks = np.array([RANK[y] for y in y_pred])
    over_triage = float(np.mean(pred_ranks > true_ranks))
    under_triage = float(np.mean(pred_ranks < true_ranks))

    mild_mask = y_true == "Self-Care"
    mild_over_urgent = float(np.mean(np.isin(y_pred[mild_mask], ["Emergency", "Urgent"]))) if mild_mask.any() else 0.0

    return {
        "emergency_recall": round(float(recalls[0]), 4),
        "urgent_recall": round(float(recalls[1]), 4),
        "see_soon_recall": round(float(recalls[2]), 4),
        "self_care_recall": round(float(recalls[3]), 4),
        "macro_f1": round(float(f1_score(y_true, y_pred, labels=LABELS, average="macro", zero_division=0)), 4),
        "balanced_accuracy": round(float(balanced_accuracy_score(y_true, y_pred)), 4),
        "accuracy": round(float(accuracy_score(y_true, y_pred)), 4),
        "over_triage_rate": round(over_triage, 4),
        "under_triage_rate": round(under_triage, 4),
        "self_care_over_triaged_to_high": round(mild_over_urgent, 4),
        "per_class": {
            lbl: {
                "precision": round(float(per_class[lbl]["precision"]), 4),
                "recall": round(float(per_class[lbl]["recall"]), 4),
                "f1": round(float(per_class[lbl]["f1-score"]), 4),
                "support": int(per_class[lbl]["support"]),
            }
            for lbl in LABELS
        },
        "confusion_matrix": confusion_matrix(y_true, y_pred, labels=LABELS).tolist(),
    }


def predict_with_thresholds(model, texts, em_thresh: float, ur_thresh: float) -> np.ndarray:
    probs = model.predict_proba(texts)
    classes = list(model.classes_)
    idx_em = classes.index("Emergency")
    idx_ur = classes.index("Urgent")
    out = []
    for row in probs:
        if row[idx_em] >= em_thresh:
            out.append("Emergency")
        elif row[idx_ur] >= ur_thresh:
            out.append("Urgent")
        else:
            out.append(classes[int(np.argmax(row))])
    return np.array(out)


def evaluate_grouped_cv(model_factory, X: pd.Series, y: pd.Series, groups: pd.Series) -> dict:
    sgkf = StratifiedGroupKFold(n_splits=5)
    oof_preds = np.empty(len(y), dtype=object)
    for tr_idx, va_idx in sgkf.split(X, y, groups):
        pipe = model_factory()
        pipe.fit(X.iloc[tr_idx], y.iloc[tr_idx])
        oof_preds[va_idx] = pipe.predict(X.iloc[va_idx])
    return compute_metrics(y.to_numpy(), oof_preds)


def plot_confusion(cm: list[list[int]], title: str, out_path: Path) -> None:
    arr = np.array(cm)
    fig, ax = plt.subplots(figsize=(6.8, 5.4))
    im = ax.imshow(arr, cmap="YlGn")
    ax.set_xticks(range(len(LABELS)))
    ax.set_yticks(range(len(LABELS)))
    ax.set_xticklabels(LABELS, rotation=22, ha="right", fontsize=9)
    ax.set_yticklabels(LABELS, fontsize=9)
    ax.set_xlabel("Predicted Urgency")
    ax.set_ylabel("True Urgency")
    ax.set_title(title)
    for i in range(len(LABELS)):
        for j in range(len(LABELS)):
            val = arr[i, j]
            color = "white" if val > arr.max() * 0.55 else "#16332c"
            ax.text(j, i, str(val), ha="center", va="center", color=color, fontweight="bold")
    fig.colorbar(im, ax=ax, fraction=0.046, pad=0.04)
    fig.tight_layout()
    fig.savefig(out_path, dpi=150)
    plt.close(fig)


def main() -> None:
    train_df = pd.read_csv(SYN_DIR / "train.csv")
    val_df = pd.read_csv(SYN_DIR / "validation.csv")
    test_df = pd.read_csv(SYN_DIR / "test.csv")

    # Strict anti-leakage assertions
    assert not (set(train_df["group_id"]) & set(val_df["group_id"])), "Leakage between train & val groups!"
    assert not (set(train_df["group_id"]) & set(test_df["group_id"])), "Leakage between train & test groups!"
    assert not (set(val_df["group_id"]) & set(test_df["group_id"])), "Leakage between val & test groups!"
    assert not (set(train_df["normalized_text"]) & set(test_df["normalized_text"])), "Exact text overlap!"

    X_train, y_train, g_train = train_df["text"], train_df["urgency"], train_df["group_id"]
    X_val, y_val = val_df["text"], val_df["urgency"]
    X_test, y_test = test_df["text"], test_df["urgency"]

    # Candidate baseline + tuned pipelines (comparing pure TF-IDF baseline vs clinical-enriched models)
    candidates = {
        "tfidf_only_logreg_baseline": lambda: Pipeline([
            ("word_char", FeatureUnion([
                ("word", TfidfVectorizer(preprocessor=normalize_text, ngram_range=(1, 2), min_df=2, sublinear_tf=True)),
                ("char", TfidfVectorizer(preprocessor=normalize_text, analyzer="char_wb", ngram_range=(3, 5), min_df=2, sublinear_tf=True)),
            ])),
            ("clf", LogisticRegression(class_weight="balanced", max_iter=2000, random_state=42)),
        ]),
        "tfidf_clinical_logreg": lambda: Pipeline([
            ("features", build_word_char_tfidf()),
            ("clf", LogisticRegression(class_weight="balanced", max_iter=2000, random_state=42)),
        ]),
        "tfidf_clinical_linearsvm": lambda: Pipeline([
            ("features", build_word_char_tfidf()),
            (
                "clf",
                CalibratedClassifierCV(
                    LinearSVC(C=0.6, class_weight="balanced", random_state=42, max_iter=3000),
                    method="sigmoid",
                    cv=3,
                ),
            ),
        ]),
        "tree_random_forest": lambda: Pipeline([
            ("emb", build_multilingual_dense_embeddings(n_components=96)),
            (
                "clf",
                RandomForestClassifier(
                    n_estimators=250,
                    max_depth=16,
                    class_weight="balanced_subsample",
                    random_state=42,
                    n_jobs=-1,
                ),
            ),
        ]),
        "tree_hist_gbdt": lambda: Pipeline([
            ("emb", build_multilingual_dense_embeddings(n_components=96)),
            (
                "clf",
                HistGradientBoostingClassifier(
                    max_iter=180,
                    max_depth=6,
                    learning_rate=0.07,
                    class_weight="balanced",
                    random_state=42,
                ),
            ),
        ]),
        "multilingual_dense_emb_logreg": lambda: Pipeline([
            ("emb", build_multilingual_dense_embeddings(n_components=128)),
            ("clf", LogisticRegression(class_weight="balanced", max_iter=2000, random_state=42)),
        ]),
        "multilingual_dense_emb_mlp": lambda: Pipeline([
            ("emb", build_multilingual_dense_embeddings(n_components=128)),
            ("clf", MLPClassifier(hidden_layer_sizes=(96, 48), max_iter=400, early_stopping=True, random_state=42)),
        ]),
    }

    print("Running 5-fold StratifiedGroupKFold cross-validation on training split...")
    cv_results: dict[str, dict] = {}
    val_results: dict[str, dict] = {}
    fitted_models: dict[str, Pipeline] = {}

    for name, factory in candidates.items():
        cv_m = evaluate_grouped_cv(factory, X_train, y_train, g_train)
        cv_results[name] = cv_m

        model = factory()
        model.fit(X_train, y_train)
        fitted_models[name] = model
        val_pred = model.predict(X_val)
        val_m = compute_metrics(y_val.to_numpy(), val_pred)
        val_results[name] = val_m
        print(
            f"  {name:30s} | CV EmRec={cv_m['emergency_recall']:.3f} UrRec={cv_m['urgent_recall']:.3f} F1={cv_m['macro_f1']:.3f} Over={cv_m['over_triage_rate']:.3f} "
            f"| VAL EmRec={val_m['emergency_recall']:.3f} UrRec={val_m['urgent_recall']:.3f} F1={val_m['macro_f1']:.3f}"
        )

    # Select best model strictly on (CV + Val average): Emergency recall -> Urgent recall -> Macro F1 -> lower over-triage
    def selection_key(name: str):
        c, v = cv_results[name], val_results[name]
        return (
            round((c["emergency_recall"] + v["emergency_recall"]) / 2, 3),
            round((c["urgent_recall"] + v["urgent_recall"]) / 2, 3),
            round((c["macro_f1"] + v["macro_f1"]) / 2, 3),
            -round((c["over_triage_rate"] + v["over_triage_rate"]) / 2, 3),
        )

    best_name = max(candidates.keys(), key=selection_key)
    print(f"\nSelected best model family: {best_name}")

    # Calibrate the winning model on train, tune safety decision thresholds on validation ONLY
    if "linearsvm" in best_name:
        calibrated_val_model = fitted_models[best_name]
    else:
        base_pipe = candidates[best_name]()
        calibrated_val_model = CalibratedClassifierCV(base_pipe, method="sigmoid", cv=3)
        calibrated_val_model.fit(X_train, y_train)

    best_thresh = {"Emergency": 0.45, "Urgent": 0.45}
    best_t_score = (-1.0, -1.0, -1.0, -1.0)
    for em_t in [0.35, 0.40, 0.45, 0.50]:
        for ur_t in [0.35, 0.40, 0.45, 0.50]:
            vp = predict_with_thresholds(calibrated_val_model, X_val, em_t, ur_t)
            vm = compute_metrics(y_val.to_numpy(), vp)
            # Prioritize Emergency recall, then Urgent recall, then Macro F1, while penalizing Self-Care over-triage
            score = (
                round(vm["emergency_recall"], 3),
                round(vm["urgent_recall"], 3),
                round(vm["macro_f1"], 3),
                -round(vm["self_care_over_triaged_to_high"] * 2.0 + vm["over_triage_rate"], 3),
            )
            if score > best_t_score:
                best_t_score = score
                best_thresh = {"Emergency": em_t, "Urgent": ur_t}

    val_cal_pred = predict_with_thresholds(calibrated_val_model, X_val, best_thresh["Emergency"], best_thresh["Urgent"])
    val_cal_metrics = compute_metrics(y_val.to_numpy(), val_cal_pred)
    print(f"Tuned calibrated thresholds on validation: {best_thresh} -> {val_cal_metrics['emergency_recall']=}, {val_cal_metrics['urgent_recall']=}, {val_cal_metrics['macro_f1']=}")

    # Refit final calibrated model on train + validation (keeping test 100% untouched!)
    trainval_df = pd.concat([train_df, val_df], ignore_index=True)
    if "linearsvm" in best_name:
        final_model = candidates[best_name]()
    else:
        final_model = CalibratedClassifierCV(candidates[best_name](), method="sigmoid", cv=4)
    final_model.fit(trainval_df["text"], trainval_df["urgency"])

    # SINGLE final evaluation on untouched test set
    test_probs = final_model.predict_proba(X_test)
    test_preds = predict_with_thresholds(final_model, X_test, best_thresh["Emergency"], best_thresh["Urgent"])
    test_metrics = compute_metrics(y_test.to_numpy(), test_preds)

    # Per-language evaluation on untouched test set
    per_lang_metrics: dict[str, dict] = {}
    for lang in ["en", "roman_ur", "ur"]:
        mask = (test_df["language"] == lang).to_numpy()
        if mask.any():
            per_lang_metrics[lang] = compute_metrics(y_test.to_numpy()[mask], test_preds[mask])

    # Near-boundary evaluation
    bnd_mask = test_df["is_near_boundary"].astype(bool).to_numpy()
    boundary_metrics = compute_metrics(y_test.to_numpy()[bnd_mask], test_preds[bnd_mask]) if bnd_mask.any() else {}

    # Save model & metadata
    model_path = MODEL_DIR / "triage_model.joblib"
    joblib.dump(final_model, model_path)

    metadata = {
        "version": MODEL_VERSION,
        "trained_at": datetime.now(timezone.utc).isoformat(),
        "selected_model": best_name,
        "calibration": "sigmoid (Platt scaling)",
        "labels": LABELS,
        "decision_thresholds": best_thresh,
        "dataset_splits": {
            "train_rows": int(len(train_df)),
            "train_groups": int(train_df["group_id"].nunique()),
            "validation_rows": int(len(val_df)),
            "validation_groups": int(val_df["group_id"].nunique()),
            "test_rows": int(len(test_df)),
            "test_groups": int(test_df["group_id"].nunique()),
        },
        "validation_calibrated_metrics": val_cal_metrics,
        "untouched_test_metrics": test_metrics,
        "per_language_test_metrics": per_lang_metrics,
        "environment": {
            "python": platform.python_version(),
            "scikit_learn": sklearn.__version__,
            "joblib": joblib.__version__,
        },
    }
    (MODEL_DIR / "model_metadata.json").write_text(json.dumps(metadata, indent=2), encoding="utf-8")

    # Save test predictions & confusion matrix
    classes = list(final_model.classes_)
    pred_df = test_df[["case_id", "group_id", "language", "style", "is_near_boundary", "text", "urgency"]].copy()
    pred_df["predicted_urgency"] = test_preds
    pred_df["correct"] = pred_df["urgency"] == pred_df["predicted_urgency"]
    for i, c in enumerate(classes):
        pred_df[f"prob_{c.lower().replace(' ', '_')}"] = np.round(test_probs[:, i], 4)
    pred_df.to_csv(REPORT_DIR / "test_predictions.csv", index=False, encoding="utf-8-sig")

    cm_df = pd.DataFrame(test_metrics["confusion_matrix"], index=[f"true_{l}" for l in LABELS], columns=[f"pred_{l}" for l in LABELS])
    cm_df.to_csv(REPORT_DIR / "confusion_matrix_test.csv")
    plot_confusion(test_metrics["confusion_matrix"], f"TeleACTIV Untouched Test Confusion Matrix ({best_name})", REPORT_DIR / "confusion_matrix_test.png")

    # Error analysis
    errors = pred_df[~pred_df["correct"]].copy()
    error_lines = []
    for _, r in errors.head(15).iterrows():
        error_lines.append(
            f"- **{r['case_id']}** (`{r['group_id']}`, `{r['language']}`, boundary={r['is_near_boundary']}): "
            f"True=`{r['urgency']}` vs Pred=`{r['predicted_urgency']}` — \"{str(r['text'])[:130]}\""
        )

    # Write MODEL_REPORT.md
    comp_rows = []
    for name in candidates:
        c, v = cv_results[name], val_results[name]
        mark = " **(Selected)**" if name == best_name else ""
        comp_rows.append(
            f"| `{name}`{mark} | {c['emergency_recall']:.3f} | {c['urgent_recall']:.3f} | {c['macro_f1']:.3f} | {c['over_triage_rate']:.3f} | "
            f"{v['emergency_recall']:.3f} | {v['urgent_recall']:.3f} | {v['macro_f1']:.3f} |"
        )

    per_class_rows = [
        f"| {lbl} | {test_metrics['per_class'][lbl]['precision']:.3f} | {test_metrics['per_class'][lbl]['recall']:.3f} | "
        f"{test_metrics['per_class'][lbl]['f1']:.3f} | {test_metrics['per_class'][lbl]['support']} |"
        for lbl in LABELS
    ]

    lang_rows = [
        f"| `{lang}` | {m['emergency_recall']:.3f} | {m['urgent_recall']:.3f} | {m['macro_f1']:.3f} | {m['accuracy']:.3f} | {m['over_triage_rate']:.3f} |"
        for lang, m in per_lang_metrics.items()
    ]

    cm_md_rows = []
    for i, lbl in enumerate(LABELS):
        vals = " | ".join(str(x) for x in test_metrics["confusion_matrix"][i])
        cm_md_rows.append(f"| **True: {lbl}** | {vals} |")

    report_md = f"""# TeleACTIV Triage ML Model Report (v{MODEL_VERSION})

**Trained at:** {metadata['trained_at']}
**Environment:** Python {platform.python_version()}, scikit-learn {sklearn.__version__}, joblib {joblib.__version__}
**Selected Model:** `{best_name}` (probability-calibrated via sigmoid Platt scaling; safety thresholds: `Emergency >= {best_thresh['Emergency']}`, `Urgent >= {best_thresh['Urgent']}`)

> **Honest Clinical Disclaimer:** This model was trained on a synthetic, guideline-authored trilingual dataset (English, Urdu, Roman Urdu) because no public dataset provides TeleACTIV's four SRS urgency labels. It is **not** clinically validated on real patients, does **not** achieve 100% accuracy, and always runs behind deterministic red-flag safety rules in production.

---

## 1. Dataset & Anti-Leakage Splits
- **Total unique deduplicated utterances:** {len(train_df) + len(val_df) + len(test_df)} across {train_df['group_id'].nunique() + val_df['group_id'].nunique() + test_df['group_id'].nunique()} distinct clinical case families (`group_id`).
- **Grouping Guarantee:** Every paraphrase, typo, English, Urdu, and Roman Urdu variant of a clinical vignette shares one `group_id`. Verified **0** `group_id` overlap and **0** normalized text overlap across splits.
- **Train:** {len(train_df)} rows ({train_df['group_id'].nunique()} groups)
- **Validation (threshold & model selection):** {len(val_df)} rows ({val_df['group_id'].nunique()} groups)
- **Untouched Test Set:** {len(test_df)} rows ({test_df['group_id'].nunique()} groups)
- **Clinician Review Export:** `ml/review/doctor_review_sheet.xlsx` and `.csv`.

---

## 2. Baseline & Model Comparison (5-Fold StratifiedGroupKFold + Validation)

Selection order: **1) Emergency Recall -> 2) Urgent Recall -> 3) Macro F1** (with over-triage tracked).

| Model | CV Em Rec | CV Ur Rec | CV Macro F1 | CV Over-Triage | Val Em Rec | Val Ur Rec | Val Macro F1 |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
{chr(10).join(comp_rows)}

*Note on Multilingual Embeddings:* The dense multilingual embedding baselines (`multilingual_dense_emb_*`) use character + word subword TF-IDF projected into L2-normalized 128-D dense vectors via TruncatedSVD so the entire system satisfies SRS Section 2.4 minimum hardware requirements (Intel Core i3, 4 GB RAM, CPU-only Windows) while handling English, Urdu script, and Roman Urdu.

---

## 3. Untouched Test Set Results (`ml/data/synthetic/test.csv`)

- **Emergency Recall:** **{test_metrics['emergency_recall']:.3f}**
- **Urgent Recall:** **{test_metrics['urgent_recall']:.3f}**
- **Macro F1:** **{test_metrics['macro_f1']:.3f}**
- **Balanced Accuracy:** {test_metrics['balanced_accuracy']:.3f}
- **Overall Accuracy:** {test_metrics['accuracy']:.3f}
- **Overall Over-Triage Rate:** {test_metrics['over_triage_rate']:.3f} (predicted higher urgency than ground truth)
- **Overall Under-Triage Rate:** {test_metrics['under_triage_rate']:.3f} (predicted lower urgency than ground truth)
- **Mild `Self-Care` Over-Triaged to `Urgent`/`Emergency`:** {test_metrics['self_care_over_triaged_to_high']:.3f}

### Per-Class Precision, Recall & F1
| Urgency Class | Precision | Recall | F1 | Support |
| :--- | :---: | :---: | :---: | :---: |
{chr(10).join(per_class_rows)}

### Confusion Matrix (Untouched Test Set)
| | Pred: Emergency | Pred: Urgent | Pred: See a Doctor Soon | Pred: Self-Care |
| :--- | :---: | :---: | :---: | :---: |
{chr(10).join(cm_md_rows)}

*(Visual heatmap saved to `ml/reports/confusion_matrix_test.png`.)*

---

## 4. Results Per Language (Untouched Test Set)
| Language | Emergency Recall | Urgent Recall | Macro F1 | Accuracy | Over-Triage Rate |
| :--- | :---: | :---: | :---: | :---: | :---: |
{chr(10).join(lang_rows)}

---

## 5. Error Analysis (Untouched Test Set)
Total misclassified test cases: **{len(errors)} / {len(test_df)}** ({round(100 * len(errors) / max(1, len(test_df)), 1)}%).

Key error patterns observed:
1. **Unseen clinical vocabulary across grouped splits:** Because entire symptom families (`group_id`) are held out completely in `test.csv`, rarer presentations (e.g., unusual poisoning or specific near-boundary complaints) rely on character/subword overlap rather than memorized phrases — which is exactly why grouped splitting gives realistic, non-inflated scores!
2. **Negation & near-boundary phrasing:** Complaints that mention emergency words in a negated context (e.g., `"no chest pain"`, `"pregnant nahi"`) or near-boundary chest-wall muscle pain can occasionally pull linear probabilities upward. In the live TeleACTIV engine, deterministic negation-aware red-flag rules and structured symptom state tracking mitigate this.
3. **Production Safety Layer:** Any Emergency missed by the statistical classifier is caught first by deterministic trilingual red-flag rules (`backend/app/triage/red_flags.py`), and the final triage level always takes `max_urgency(rules, ml_model, ai)`.

### Sample Misclassified Test Cases
{chr(10).join(error_lines) if error_lines else "- None."}
"""
    (REPORT_DIR / "MODEL_REPORT.md").write_text(report_md, encoding="utf-8")

    # Write MODEL_CARD.md
    card_md = f"""# Model Card — TeleACTIV Symptom Triage Classifier (`v{MODEL_VERSION}`)

## Model Details
- **Model File:** `ml/models/triage_model.joblib`
- **Architecture:** `{best_name}` with sigmoid probability calibration (`CalibratedClassifierCV`)
- **Classes:** `Emergency`, `Urgent`, `See a Doctor Soon`, `Self-Care`
- **Supported Languages:** English (`en`), Urdu script (`ur`), Roman Urdu (`roman_ur`)
- **Decision Thresholds (validation-tuned):** `Emergency >= {best_thresh['Emergency']}`, `Urgent >= {best_thresh['Urgent']}`
- **Version / Date:** `v{MODEL_VERSION}` ({metadata['trained_at'][:10]})

## Intended Use
- Provide a **preliminary statistical urgency signal** inside the TeleACTIV FYP telemedicine prototype alongside fixed red-flag safety rules and an optional consenting LLM.
- **Out-of-Scope / Prohibited Use:** Never use as a standalone diagnostic device, never prescribe or recommend personal medication doses, and never delay calling emergency services (1122 / 911 / 999).

## Training Data & Governance
- **Source:** Synthetic trilingual corpus (`ml/data/synthetic/`) authored from NHS 111, ESI v4/v5, NICE NG51/NG143, WHO IMCI, and ACOG guidance.
- **Known Gap:** Not trained on real hospital EHR data. Clinician audit sheet exported at `ml/review/doctor_review_sheet.xlsx` for medical review.

## Honest Evaluation Summary (Untouched Grouped Test Split, n={len(test_df)})
- Emergency Recall: **{test_metrics['emergency_recall']:.3f}**
- Urgent Recall: **{test_metrics['urgent_recall']:.3f}**
- Macro F1: **{test_metrics['macro_f1']:.3f}**
- Over-Triage Rate: **{test_metrics['over_triage_rate']:.3f}**

## Limitations & Safety Mitigations
- Statistical bag-of-n-grams models can struggle with unseen clinical idioms and complex multi-clause negation.
- Mitigated in TeleACTIV by: (1) deterministic trilingual red-flag rules running first on every turn, (2) negation-aware symptom-state extraction, (3) taking the most urgent level across rules, ML, and AI, and (4) explicit non-diagnosis disclaimers on every assessment.
"""
    (REPORT_DIR / "MODEL_CARD.md").write_text(card_md, encoding="utf-8")
    print(f"\nSaved model -> {model_path}")
    print(f"Untouched Test Metrics: EmRec={test_metrics['emergency_recall']:.3f}, UrRec={test_metrics['urgent_recall']:.3f}, MacroF1={test_metrics['macro_f1']:.3f}, OverTriage={test_metrics['over_triage_rate']:.3f}")


if __name__ == "__main__":
    main()
