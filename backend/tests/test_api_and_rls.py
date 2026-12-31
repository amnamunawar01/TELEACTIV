"""API contract, authorization, and real PostgreSQL Row-Level Security (RLS) tests."""
from __future__ import annotations

import os

import psycopg
import pytest
from psycopg.rows import dict_row

from tests.conftest import auth_headers


def test_health_and_coming_soon_endpoints(client):
    h = client.get("/api/health")
    assert h.status_code == 200
    body = h.json()
    assert body["status"] == "ok"
    assert body["ml_model"]["ready"] is True

    cs = client.get("/api/coming-soon/status")
    assert cs.status_code == 200
    feats = cs.json()["module_2_features"]
    for key in ("audio_consultation", "vocal_stress_indicators", "electronic_prescriptions"):
        assert feats[key]["available"] is False
        assert feats[key]["label"] == "Coming soon"


def test_auth_validation_and_refresh(client):
    # Weak password rejected
    r = client.post("/api/auth/register/patient", json={
        "full_name": "Test User",
        "email": "weak@test.demo",
        "password": "123",
    })
    assert r.status_code == 422

    # Wrong login rejected
    bad = client.post("/api/auth/login", json={
        "email": "patient.eman@teleactiv.demo",
        "password": "WrongPassword!",
    })
    assert bad.status_code == 401

    # Valid login + refresh
    ok = client.post("/api/auth/login", json={
        "email": "patient.eman@teleactiv.demo",
        "password": "PatientPass123!",
    })
    assert ok.status_code == 200
    tokens = ok.json()
    ref = client.post("/api/auth/refresh", json={"refresh_token": tokens["refresh_token"]})
    assert ref.status_code == 200
    assert ref.json()["access_token"]


def test_rbac_and_patient_isolation(client):
    eman_h = auth_headers(client, "patient.eman@teleactiv.demo", "PatientPass123!")
    ali_h = auth_headers(client, "patient.ali@teleactiv.demo", "PatientPass123!")
    doc_h = auth_headers(client, "doctor.ayesha@teleactiv.demo", "DoctorPass123!")
    pending_doc_h = auth_headers(client, "doctor.pending@teleactiv.demo", "DoctorPass123!")

    # Patient cannot hit admin or doctor-only endpoints
    assert client.get("/api/admin/doctors", headers=eman_h).status_code == 403
    assert client.patch("/api/doctors/me/availability", json={"is_available": False}, headers=eman_h).status_code == 403

    # Doctor cannot create patient chat
    assert client.post("/api/conversations", json={}, headers=doc_h).status_code == 403

    # Patient A creates chat; Patient B cannot view, rename, or delete it
    created = client.post("/api/conversations", json={"title": "Private Eman Chat"}, headers=eman_h)
    assert created.status_code == 201
    cid = created.json()["conversation"]["id"]

    assert client.get(f"/api/conversations/{cid}", headers=ali_h).status_code == 404
    assert client.patch(f"/api/conversations/{cid}", json={"title": "Hacked"}, headers=ali_h).status_code == 404
    assert client.delete(f"/api/conversations/{cid}", headers=ali_h).status_code == 404

    # Cleanup
    assert client.delete(f"/api/conversations/{cid}", headers=eman_h).status_code == 200

    # Pending doctor cannot accept requests
    reqs = client.get("/api/consultations", headers=doc_h).json()["consultations"]
    assert len(reqs) >= 2
    assert client.post(f"/api/consultations/{reqs[0]['id']}/accept", headers=pending_doc_h).status_code == 403


def test_real_postgres_rls_policies(db_initialized):
    """Directly verify PostgreSQL RLS under SET LOCAL ROLE authenticated."""
    db_url = os.environ["DATABASE_URL"]
    dr_ayesha_id = db_initialized["doctor.ayesha@teleactiv.demo"]
    dr_pending_id = db_initialized["doctor.pending@teleactiv.demo"]
    eman_id = db_initialized["patient.eman@teleactiv.demo"]
    ali_id = db_initialized["patient.ali@teleactiv.demo"]

    with psycopg.connect(db_url, row_factory=dict_row) as conn:
        # 1. Doctor Ayesha sees ONLY requested patients (Ali & Sana), zero raw chats, zero unrequested Eman profile
        conn.execute("SET LOCAL ROLE authenticated")
        conn.execute("SELECT set_config('request.jwt.claim.sub', %s, true)", (dr_ayesha_id,))
        assert conn.execute("SELECT COUNT(*) AS c FROM public.conversations").fetchone()["c"] == 0
        assert conn.execute("SELECT COUNT(*) AS c FROM public.profiles WHERE id = %s", (eman_id,)).fetchone()["c"] == 0
        assert conn.execute("SELECT COUNT(*) AS c FROM public.profiles WHERE id = %s", (ali_id,)).fetchone()["c"] == 1
        conn.rollback()

        # 2. Pending doctor CANNOT self-approve via direct SQL UPDATE under RLS!
        conn.execute("SET LOCAL ROLE authenticated")
        conn.execute("SELECT set_config('request.jwt.claim.sub', %s, true)", (dr_pending_id,))
        with pytest.raises(psycopg.errors.InsufficientPrivilege):
            conn.execute(
                "UPDATE public.doctor_profiles SET approval_status = 'approved' WHERE user_id = %s",
                (dr_pending_id,),
            )
        conn.rollback()


def test_doctor_queue_sorting_and_duplicate_pending_block(client, db_initialized):
    doc_h = auth_headers(client, "doctor.ayesha@teleactiv.demo", "DoctorPass123!")
    ali_h = auth_headers(client, "patient.ali@teleactiv.demo", "PatientPass123!")
    dr_ayesha_id = db_initialized["doctor.ayesha@teleactiv.demo"]

    # Queue must sort Urgent before See a Doctor Soon
    q = client.get("/api/consultations", headers=doc_h).json()["consultations"]
    pending = [r for r in q if r["status"] == "pending"]
    ranks = {"Emergency": 1, "Urgent": 2, "See a Doctor Soon": 3, "Self-Care": 4}
    assert [ranks[r["urgency"]] for r in pending] == sorted(ranks[r["urgency"]] for r in pending)

    # Consent required (False rejected)
    no_consent = client.post("/api/consultations", headers=ali_h, json={
        "doctor_id": dr_ayesha_id,
        "patient_consent_shared": False,
    })
    assert no_consent.status_code == 400

    # Ali already has a pending request to Dr. Ayesha -> duplicate pending blocked with 409!
    dup = client.post("/api/consultations", headers=ali_h, json={
        "doctor_id": dr_ayesha_id,
        "patient_consent_shared": True,
        "patient_notes": "Duplicate attempt",
    })
    assert dup.status_code == 409


def test_chat_rename_search_export_and_soft_delete_preserves_doctor_record(client, db_initialized):
    eman_h = auth_headers(client, "patient.eman@teleactiv.demo", "PatientPass123!")
    doc_h = auth_headers(client, "doctor.bilal@teleactiv.demo", "DoctorPass123!")
    dr_bilal_id = db_initialized["doctor.bilal@teleactiv.demo"]

    # Create chat -> complete triage -> rename -> search -> export
    c = client.post("/api/conversations", json={}, headers=eman_h).json()["conversation"]
    cid = c["id"]
    m1 = client.post(f"/api/conversations/{cid}/messages", headers=eman_h, json={
        "content": "I have mild palpitations and fatigue since 2 days moderate",
        "use_external_ai": False,
    })
    assert m1.status_code == 200
    m2 = client.post(f"/api/conversations/{cid}/messages", headers=eman_h, json={
        "content": "No",
        "use_external_ai": False,
    })
    assert m2.status_code == 200
    assert m2.json()["assessment"] is not None
    aid = m2.json()["assessment"]["id"]

    # Rename & search
    ren = client.patch(f"/api/conversations/{cid}", headers=eman_h, json={"title": "Palpitations Check"})
    assert ren.status_code == 200
    found = client.get("/api/conversations?q=Palpitations", headers=eman_h).json()["conversations"]
    assert any(item["id"] == cid for item in found)

    # Downloadable summary export
    exp = client.get(f"/api/assessments/{aid}/export", headers=eman_h)
    assert exp.status_code == 200
    assert "TeleACTIV Preliminary Triage Summary" in exp.text
    assert "Palpitations Check" in exp.text

    # Send consultation request to Dr. Bilal
    req = client.post("/api/consultations", headers=eman_h, json={
        "doctor_id": dr_bilal_id,
        "conversation_id": cid,
        "patient_consent_shared": True,
        "patient_notes": "Sharing my triage summary.",
    })
    assert req.status_code == 201
    req_id = req.json()["consultation"]["id"]

    # Patient deletes chat -> MUST preserve consultation summary for Dr. Bilal!
    deleted = client.delete(f"/api/conversations/{cid}", headers=eman_h)
    assert deleted.status_code == 200
    assert deleted.json()["preserved_for_doctor"] is True

    doc_view = client.get(f"/api/consultations/{req_id}", headers=doc_h)
    assert doc_view.status_code == 200
    assert doc_view.json()["consultation"]["triage_snapshot"]["title"] == "Palpitations Check"

    # Patient cancels while pending
    canc = client.post(f"/api/consultations/{req_id}/cancel", headers=eman_h)
    assert canc.status_code == 200
    assert canc.json()["consultation"]["status"] == "cancelled"
