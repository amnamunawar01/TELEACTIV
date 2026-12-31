# TeleACTIV Triage ML Model Report (v1.0.0)

**Trained at:** 2026-12-28T18:36:25.407943+00:00
**Environment:** Python 3.15.0, scikit-learn 1.10.0, joblib 1.6.0
**Selected Model:** `tfidf_clinical_linearsvm` (probability-calibrated via sigmoid Platt scaling; safety thresholds: `Emergency >= 0.5`, `Urgent >= 0.35`)

> **Honest Clinical Disclaimer:** This model was trained on a synthetic, guideline-authored trilingual dataset (English, Urdu, Roman Urdu) because no public dataset provides TeleACTIV's four SRS urgency labels. It is **not** clinically validated on real patients, does **not** achieve 100% accuracy, and always runs behind deterministic red-flag safety rules in production.

---

## 1. Dataset & Anti-Leakage Splits
- **Total unique deduplicated utterances:** 1060 across 80 distinct clinical case families (`group_id`).
- **Grouping Guarantee:** Every paraphrase, typo, English, Urdu, and Roman Urdu variant of a clinical vignette shares one `group_id`. Verified **0** `group_id` overlap and **0** normalized text overlap across splits.
- **Train:** 695 rows (52 groups)
- **Validation (threshold & model selection):** 156 rows (12 groups)
- **Untouched Test Set:** 209 rows (16 groups)
- **Clinician Review Export:** `ml/review/doctor_review_sheet.xlsx` and `.csv`.

---

## 2. Baseline & Model Comparison (5-Fold StratifiedGroupKFold + Validation)

Selection order: **1) Emergency Recall -> 2) Urgent Recall -> 3) Macro F1** (with over-triage tracked).

| Model | CV Em Rec | CV Ur Rec | CV Macro F1 | CV Over-Triage | Val Em Rec | Val Ur Rec | Val Macro F1 |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| `tfidf_only_logreg_baseline` | 0.688 | 0.301 | 0.585 | 0.201 | 0.720 | 0.625 | 0.764 |
| `tfidf_clinical_logreg` | 0.748 | 0.472 | 0.714 | 0.127 | 0.920 | 0.725 | 0.814 |
| `tfidf_clinical_linearsvm` **(Selected)** | 0.738 | 0.454 | 0.712 | 0.124 | 0.960 | 0.650 | 0.784 |
| `tree_random_forest` | 0.777 | 0.552 | 0.743 | 0.101 | 0.860 | 0.875 | 0.872 |
| `tree_hist_gbdt` | 0.703 | 0.607 | 0.728 | 0.122 | 0.920 | 0.825 | 0.827 |
| `multilingual_dense_emb_logreg` | 0.673 | 0.478 | 0.697 | 0.115 | 0.860 | 0.725 | 0.767 |
| `multilingual_dense_emb_mlp` | 0.688 | 0.546 | 0.729 | 0.104 | 0.880 | 0.650 | 0.745 |

*Note on Multilingual Embeddings:* The dense multilingual embedding baselines (`multilingual_dense_emb_*`) use character + word subword TF-IDF projected into L2-normalized 128-D dense vectors via TruncatedSVD so the entire system satisfies SRS Section 2.4 minimum hardware requirements (Intel Core i3, 4 GB RAM, CPU-only Windows) while handling English, Urdu script, and Roman Urdu.

---

## 3. Untouched Test Set Results (`ml/data/synthetic/test.csv`)

- **Emergency Recall:** **0.791**
- **Urgent Recall:** **0.491**
- **Macro F1:** **0.684**
- **Balanced Accuracy:** 0.685
- **Overall Accuracy:** 0.689
- **Overall Over-Triage Rate:** 0.158 (predicted higher urgency than ground truth)
- **Overall Under-Triage Rate:** 0.153 (predicted lower urgency than ground truth)
- **Mild `Self-Care` Over-Triaged to `Urgent`/`Emergency`:** 0.293

### Per-Class Precision, Recall & F1
| Urgency Class | Precision | Recall | F1 | Support |
| :--- | :---: | :---: | :---: | :---: |
| Emergency | 0.697 | 0.791 | 0.741 | 67 |
| Urgent | 0.575 | 0.491 | 0.529 | 55 |
| See a Doctor Soon | 0.722 | 0.848 | 0.780 | 46 |
| Self-Care | 0.781 | 0.610 | 0.685 | 41 |

### Confusion Matrix (Untouched Test Set)
| | Pred: Emergency | Pred: Urgent | Pred: See a Doctor Soon | Pred: Self-Care |
| :--- | :---: | :---: | :---: | :---: |
| **True: Emergency** | 53 | 14 | 0 | 0 |
| **True: Urgent** | 10 | 27 | 11 | 7 |
| **True: See a Doctor Soon** | 7 | 0 | 39 | 0 |
| **True: Self-Care** | 6 | 6 | 4 | 25 |

*(Visual heatmap saved to `ml/reports/confusion_matrix_test.png`.)*

---

## 4. Results Per Language (Untouched Test Set)
| Language | Emergency Recall | Urgent Recall | Macro F1 | Accuracy | Over-Triage Rate |
| :--- | :---: | :---: | :---: | :---: | :---: |
| `en` | 0.743 | 0.407 | 0.725 | 0.711 | 0.124 |
| `roman_ur` | 0.750 | 0.500 | 0.609 | 0.625 | 0.172 |
| `ur` | 1.000 | 0.667 | 0.722 | 0.729 | 0.208 |

---

## 5. Error Analysis (Untouched Test Set)
Total misclassified test cases: **65 / 209** (31.1%).

Key error patterns observed:
1. **Unseen clinical vocabulary across grouped splits:** Because entire symptom families (`group_id`) are held out completely in `test.csv`, rarer presentations (e.g., unusual poisoning or specific near-boundary complaints) rely on character/subword overlap rather than memorized phrases — which is exactly why grouped splitting gives realistic, non-inflated scores!
2. **Negation & near-boundary phrasing:** Complaints that mention emergency words in a negated context (e.g., `"no chest pain"`, `"pregnant nahi"`) or near-boundary chest-wall muscle pain can occasionally pull linear probabilities upward. In the live TeleACTIV engine, deterministic negation-aware red-flag rules and structured symptom state tracking mitigate this.
3. **Production Safety Layer:** Any Emergency missed by the statistical classifier is caught first by deterministic trilingual red-flag rules (`backend/app/triage/red_flags.py`), and the final triage level always takes `max_urgency(rules, ml_model, ai)`.

### Sample Misclassified Test Cases
- **TA-0111** (`EM_07`, `en`, boundary=False): True=`Emergency` vs Pred=`Urgent` — "vomiting bright red blood twice and feeling faint"
- **TA-0112** (`EM_07`, `en`, boundary=False): True=`Emergency` vs Pred=`Urgent` — "Hello, vomiting bright red blood twice and feeling faint. What should I do?"
- **TA-0113** (`EM_07`, `en`, boundary=False): True=`Emergency` vs Pred=`Urgent` — "Hi doctor, vomiting bright red blood twice and feeling faint, please advise."
- **TA-0121** (`EM_07`, `roman_ur`, boundary=False): True=`Emergency` vs Pred=`Urgent` — "bht zyada khoon beh raha hai aur ruk nahi raha"
- **TA-0155** (`EM_09`, `en`, boundary=False): True=`Emergency` vs Pred=`Urgent` — "tongue sweling up after taking antibiotic and hives all over"
- **TA-0305** (`EM_20`, `en`, boundary=False): True=`Emergency` vs Pred=`Urgent` — "got an electrical shock and now my heart is racing and chest hurts"
- **TA-0306** (`EM_20`, `en`, boundary=False): True=`Emergency` vs Pred=`Urgent` — "Hello, got an electrical shock and now my heart is racing and chest hurts. What should I do?"
- **TA-0307** (`EM_20`, `en`, boundary=False): True=`Emergency` vs Pred=`Urgent` — "Hi doctor, got an electrical shock and now my heart is racing and chest hurts, please advise."
- **TA-0308** (`EM_20`, `en`, boundary=False): True=`Emergency` vs Pred=`Urgent` — "got an electrical shock and now my heart is racing and chst hurts"
- **TA-0309** (`EM_20`, `en`, boundary=False): True=`Emergency` vs Pred=`Urgent` — "boiling water spilled over my child's chest and face large blisters"
- **TA-0313** (`EM_20`, `roman_ur`, boundary=False): True=`Emergency` vs Pred=`Urgent` — "current laga tha aur ab dil tez dhadak raha hai aur chakkar aa rahe hain"
- **TA-0314** (`EM_20`, `roman_ur`, boundary=False): True=`Emergency` vs Pred=`Urgent` — "Salam, current laga tha aur ab dil tez dhadak raha hai aur chakkar aa rahe hain. Kya karna chahiye?"
- **TA-0315** (`EM_20`, `roman_ur`, boundary=False): True=`Emergency` vs Pred=`Urgent` — "Doctor sahab, current laga tha aur ab dil tez dhadak raha hai aur chakkar aa rahe hain, mashwara dein."
- **TA-0316** (`EM_20`, `roman_ur`, boundary=False): True=`Emergency` vs Pred=`Urgent` — "current laga tha aur ab dil tez dhadak raha hai aur chakar aa rahe hain"
- **TA-0337** (`UR_02`, `en`, boundary=True): True=`Urgent` vs Pred=`Self-Care` — "my asthma has been flaring up since yesterday mild wheezing when walking"
