"""Explicit Module 2 "Coming soon" boundary endpoints (zero fake data)."""
from __future__ import annotations

from fastapi import APIRouter

router = APIRouter(prefix="/api/coming-soon", tags=["module-2-coming-soon"])


@router.get("/status")
def coming_soon_features():
    return {
        "module_2_features": {
            "audio_consultation": {
                "available": False,
                "label": "Coming soon",
                "description": "Live browser audio consultations (SRS FR-08, FR-13) will be enabled in Module 2. No simulated or fake calls are generated.",
            },
            "vocal_stress_indicators": {
                "available": False,
                "label": "Coming soon",
                "description": "Real-time vocal stress analysis during live calls (SRS FR-14, no raw audio stored) will be enabled in Module 2. No fake readings are displayed.",
            },
            "electronic_prescriptions": {
                "available": False,
                "label": "Coming soon",
                "description": "Doctor-issued digital prescriptions (SRS FR-09, FR-15) will be enabled in Module 2. No fake prescriptions are generated.",
            },
        }
    }
