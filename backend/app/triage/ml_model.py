"""Loader & inference wrapper for the calibrated scikit-learn triage model."""
from __future__ import annotations

import json
import logging
from functools import lru_cache
from typing import Any

import joblib

from app.core.config import get_settings

LOG = logging.getLogger(__name__)

URGENCY_LABELS = ("Emergency", "Urgent", "See a Doctor Soon", "Self-Care")
URGENCY_RANK = {
    "Self-Care": 1,
    "See a Doctor Soon": 2,
    "Urgent": 3,
    "Emergency": 4,
}


def max_urgency(*levels: str | None) -> str:
    """Return the most urgent valid triage level among *levels*."""
    valid = [lvl for lvl in levels if lvl in URGENCY_RANK]
    if not valid:
        return "See a Doctor Soon"
    return max(valid, key=lambda x: URGENCY_RANK[x])


class TriageMLPredictor:
    def __init__(self) -> None:
        settings = get_settings()
        self.model = None
        self.metadata: dict[str, Any] = {"version": "unloaded", "model_name": "unavailable"}
        try:
            if settings.ml_model_path.exists():
                self.model = joblib.load(settings.ml_model_path)
                if settings.ml_metadata_path.exists():
                    self.metadata = json.loads(settings.ml_metadata_path.read_text(encoding="utf-8"))
                LOG.info("Loaded TeleACTIV ML triage model %s", self.metadata.get("version"))
            else:
                LOG.warning("ML triage model not found at %s", settings.ml_model_path)
        except Exception as exc:
            LOG.warning("Failed to load ML triage model (%s)", type(exc).__name__)
            self.model = None

    @property
    def version(self) -> str:
        return str(self.metadata.get("version", "unavailable"))

    @property
    def is_ready(self) -> bool:
        return self.model is not None

    def predict(self, text: str) -> dict[str, Any]:
        if self.model is None or not text.strip():
            return {
                "urgency": None,
                "confidence": None,
                "probabilities": {},
                "model_version": self.version,
                "status": "unavailable",
            }
        try:
            probs = self.model.predict_proba([text])[0]
            classes = [str(c) for c in self.model.classes_]
            prob_map = {cls: round(float(p), 4) for cls, p in zip(classes, probs)}

            # Safety-calibrated thresholds (saved in metadata during validation tuning)
            thresholds = self.metadata.get("decision_thresholds") or {}
            em_thresh = float(thresholds.get("Emergency", 0.35))
            ur_thresh = float(thresholds.get("Urgent", 0.42))

            if prob_map.get("Emergency", 0.0) >= em_thresh:
                chosen = "Emergency"
            elif prob_map.get("Urgent", 0.0) >= ur_thresh:
                chosen = "Urgent"
            else:
                chosen = max(prob_map, key=prob_map.get)

            return {
                "urgency": chosen,
                "confidence": round(float(prob_map.get(chosen, 0.0)), 4),
                "probabilities": prob_map,
                "model_version": self.version,
                "status": "ready",
            }
        except Exception as exc:
            LOG.warning("ML inference failed (%s)", type(exc).__name__)
            return {
                "urgency": None,
                "confidence": None,
                "probabilities": {},
                "model_version": self.version,
                "status": "error",
            }


@lru_cache(maxsize=1)
def get_ml_predictor() -> TriageMLPredictor:
    return TriageMLPredictor()


def reload_ml_predictor() -> TriageMLPredictor:
    get_ml_predictor.cache_clear()
    return get_ml_predictor()
