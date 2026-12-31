"""Domain-general, negation-aware clinical feature transformer for scikit-learn pipelines.

Extracts compact numerical features from free-text English, Urdu, and Roman Urdu messages
so linear, tree-based, and dense-embedding classifiers can generalize to unseen symptoms
and properly distinguish negated warnings ("no chest pain") from positive warnings.
"""
from __future__ import annotations

import re

import numpy as np
from sklearn.base import BaseEstimator, TransformerMixin

from app.triage.normalize import normalize_text
from app.triage.red_flags import check_red_flags

_NEG_RE = re.compile(
    r"\b(?:no|not|without|never|nahi|nahin|nai|nhi|nahe|bina)\b|نہیں|نہ|بغیر",
    re.I,
)
_MILD_RE = re.compile(
    r"\b(?:mild|slight|minor|little|normal|manageable|mostly\s+okay|fine|halk[ai]|thora|thoda|mamooli)\b|ہلکا|ہلکی|معمولی",
    re.I,
)
_MOD_RE = re.compile(
    r"\b(?:moderate|medium|nagging|frequent|recurring|persistent|darmiyan[ai]|musalsal)\b|درمیانہ|مسلسل",
    re.I,
)
_SEVERE_RE = re.compile(
    r"\b(?:severe|intense|extreme|unbearable|worst|crushing|sharp|badly|pounding|violently|nonstop|"
    r"shadeed|tez|bohat\s+zyada|bardasht\s+se\s+bahar|10[234]\b|8/10|9/10|10/10)\b|شدید|تیز|ناقابل",
    re.I,
)
_SHORT_DUR_RE = re.compile(
    r"\b(?:today|this\s+morning|yesterday|1\s*day|2\s*days|few\s+hours|kal\s+se|aaj|subah\s+se|do\s+din)\b|کل\s*سے|آج\s*صبح|دو\s*دن",
    re.I,
)
_LONG_DUR_RE = re.compile(
    r"\b(?:[3-9]\s*days|\d{2}\s*days|weeks?|months?|teen\s+din|char\s+din|panch\s+din|haft[aeo]|mahin[ae])\b|ہفتے|ہفتوں|ماہ|چار\s*دن|پانچ\s*دن",
    re.I,
)
_URGENT_CUES = [
    re.compile(r"\b(?:high\s+fever|102|103|104|chills|rigors|tez\s+bukhar|kapkapi)\b|تیز\s*بخار", re.I),
    re.compile(r"\b(?:cannot\s+keep\s+(?:water|fluids)|vomiting\s+nonstop|dehydrat\w*|paani\s+bhi\s+nahi\s+tik)\b|پانی\s*بھی.*نہیں", re.I),
    re.compile(r"\b(?:blood\s+in\s+(?:urine|stool)|peshab\s+mein\s+khoon|soaking\s+pad)\b|پیشاب\s*میں\s*خون", re.I),
    re.compile(r"\b(?:cannot\s+(?:stand|walk|bear\s+weight|swallow)|nigaln?a\s+mushkil|rakha\s+nahi\s+ja)\b|وزن\s*نہیں|نگلنا\s*مشکل", re.I),
    re.compile(r"\b(?:red\s+painful|sensitive\s+to\s+light|blurred\s+vision|aankh.*surkh.*dard)\b|روشنی\s*برداشت\s*نہیں", re.I),
    re.compile(r"\b(?:lower\s+right\s+(?:abdomen|stomach)|flank\s+pain|kidney|pus|spreading\s+red|peep|18[05]/1[01]\d)\b|کمر\s*کے\s*پہلو|دائیں\s*نچلے", re.I),
    re.compile(r"\b(?:worsening|getting\s+worse|flaring\s+up|barh\s+raha|barhta|wheez\w*|heart\s+is\s+racing|dil.*tez\s+dhadak)\b|بڑھ\s*رہا|دھڑکن\s*بہت\s*تیز", re.I),
    re.compile(r"\b(?:pregnant|hamla|haamla|حاملہ)\b", re.I),
    re.compile(r"\b(?:[2-5]\s*year\s*old|7\d\s*year\s*old|grandmother|grandfather|saal\s*ka\s*beta|dadi)\b|دادی|تین\s*سال", re.I),
]
_SELF_CARE_CUES = [
    re.compile(r"\b(?:runny\s+nose|stuffy\s+nose|sneezing|hay\s+fever|zukam|zukaam|nazla|chheenkein)\b|زکام|نزلہ|چھینکیں", re.I),
    re.compile(r"\b(?:scratchy\s+throat|mouth\s+ulcer|chapped\s+lips|mosquito\s+bite|sunburn|minor\s+bruise|shallow\s+scratch|chhala|machar)\b|چھالا|مچھر|معمولی\s*خراش", re.I),
    re.compile(r"\b(?:after\s+(?:eating\s+spicy|lunch|dinner|working\s+on\s+my\s+laptop|long\s+run|staying\s+up\s+late)|bloating|constipated|qabz|masaledar)\b|بدہضمی|قبض|ورزش\s*کے\s*بعد", re.I),
]


class ClinicalFeaturesTransformer(BaseEstimator, TransformerMixin):
    """Stateless transformer producing 18 multilingual clinical triage features."""

    def fit(self, X, y=None):
        return self

    def transform(self, X):
        rows = []
        for raw in X:
            text = str(raw or "")
            norm = normalize_text(text)
            rf = check_red_flags(text)
            neg_count = len(_NEG_RE.findall(norm))
            mild = 1.0 if _MILD_RE.search(norm) else 0.0
            mod = 1.0 if _MOD_RE.search(norm) else 0.0
            sev = 1.0 if _SEVERE_RE.search(norm) else 0.0
            short_d = 1.0 if _SHORT_DUR_RE.search(norm) else 0.0
            long_d = 1.0 if _LONG_DUR_RE.search(norm) else 0.0
            urg_hits = [1.0 if rx.search(norm) else 0.0 for rx in _URGENT_CUES]
            sc_hits = sum(1.0 for rx in _SELF_CARE_CUES if rx.search(norm))
            # Check explicit negated pregnancy
            if re.search(r"\b(?:not\s+pregnant|pregnant\s+nahi)\b|حاملہ\s*نہیں", norm):
                urg_hits[7] = 0.0
            rows.append([
                1.0 if rf.triggered else 0.0,
                min(len(rf.flags), 3) / 3.0,
                1.0 if rf.is_suicide_crisis else 0.0,
                min(neg_count, 4) / 4.0,
                mild,
                mod,
                sev,
                short_d,
                long_d,
                min(sc_hits, 2) / 2.0,
                sum(urg_hits) / len(urg_hits),
                *urg_hits[:7],
            ])
        return np.asarray(rows, dtype=np.float32)
