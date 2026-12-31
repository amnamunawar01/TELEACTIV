"""Full end-to-end journey test: Patient sign up -> AI triage -> Doctor approval -> Consultation Accept & Complete."""
from __future__ import annotations

from tests.conftest import auth_headers


def test_full_journey_patient_signup_to_doctor_acceptance_and_completion(client):
    # 1. Brand new patient signs up
    pat_reg = client.post("/api/auth/register/patient", json={
        "full_name": "Zara Tariq",
        "email": "zara.e2e@teleactiv.demo",
        "password": "ZaraPassword123!",
        "age": 27,
        "sex": "female",
        "preferred_language": "en",
    })
    assert pat_reg.status_code == 201
    pat_headers = {"Authorization": f"Bearer {pat_reg.json()['access_token']}"}

    # 2. Patient grants AI privacy consent
    consent = client.post("/api/auth/consent", headers=pat_headers, json={"granted": True})
    assert consent.status_code == 200
    assert consent.json()["ai_consent_granted"] is True

    # 3. Patient starts a triage conversation and completes assessment
    conv = client.post("/api/conversations", headers=pat_headers, json={}).json()["conversation"]
    cid = conv["id"]

    r1 = client.post(f"/api/conversations/{cid}/messages", headers=pat_headers, json={
        "content": "I have had severe migraines with nausea",
        "use_external_ai": False,
    })
    assert r1.status_code == 200
    assert r1.json()["triage"]["status"] == "collecting"

    r2 = client.post(f"/api/conversations/{cid}/messages", headers=pat_headers, json={
        "content": "Since yesterday morning",
        "use_external_ai": False,
    })
    assert r2.status_code == 200

    r3 = client.post(f"/api/conversations/{cid}/messages", headers=pat_headers, json={
        "content": "No other symptoms",
        "use_external_ai": False,
    })
    assert r3.status_code == 200
    assert r3.json()["triage"]["urgency"] in {"Urgent", "See a Doctor Soon"}
    assert r3.json()["assessment"] is not None

    # 4. Brand new neurologist doctor registers (starts as pending approval)
    doc_reg = client.post("/api/auth/register/doctor", json={
        "full_name": "Dr. Salman Qadir",
        "email": "salman.e2e@teleactiv.demo",
        "password": "SalmanPassword123!",
        "specialization": "Neurologist",
        "qualifications": "MBBS, FCPS (Neurology)",
        "license_number": "PMDC-99881-P",
        "experience_years": 15,
        "languages": ["English", "Urdu"],
        "consultation_fee_pkr": 2200,
        "clinic_city": "Islamabad",
    })
    assert doc_reg.status_code == 201
    doc_id = doc_reg.json()["user"]["id"]
    doc_headers = {"Authorization": f"Bearer {doc_reg.json()['access_token']}"}
    assert doc_reg.json()["user"]["approval_status"] == "pending"

    # Unapproved doctor must NOT appear in recommendations and cannot receive requests
    recs_before = client.get(f"/api/doctors/recommend?conversation_id={cid}", headers=pat_headers).json()
    assert all(d["user_id"] != doc_id for d in recs_before["doctors"])
    blocked_req = client.post("/api/consultations", headers=pat_headers, json={
        "doctor_id": doc_id,
        "conversation_id": cid,
        "patient_consent_shared": True,
    })
    assert blocked_req.status_code == 404

    # 5. Admin approves the new doctor
    admin_headers = auth_headers(client, "admin@teleactiv.demo", "AdminPass123!")
    appr = client.post(f"/api/admin/doctors/{doc_id}/approval", headers=admin_headers, json={"status": "approved"})
    assert appr.status_code == 200
    assert appr.json()["doctor"]["approval_status"] == "approved"

    # 6. Patient gets doctor recommendations -> Dr. Salman now appears!
    recs_after = client.get(f"/api/doctors/recommend?conversation_id={cid}", headers=pat_headers).json()
    assert recs_after["best_match"] is not None
    assert recs_after["best_match"]["is_best_match"] is True
    assert any(d["user_id"] == doc_id for d in recs_after["doctors"])

    # 7. Patient sends consultation request with explicit consent
    sent = client.post("/api/consultations", headers=pat_headers, json={
        "doctor_id": doc_id,
        "conversation_id": cid,
        "patient_consent_shared": True,
        "patient_notes": "Migraine since yesterday morning.",
    })
    assert sent.status_code == 201
    req_id = sent.json()["consultation"]["id"]

    # 8. Doctor receives live notification and sees patient in queue
    doc_notifs = client.get("/api/notifications", headers=doc_headers).json()
    assert doc_notifs["unread_count"] >= 1
    doc_queue = client.get("/api/consultations", headers=doc_headers).json()
    assert len(doc_queue["consultations"]) == 1
    assert doc_queue["consultations"][0]["id"] == req_id
    assert len(doc_queue["patients"]) == 1
    assert doc_queue["patients"][0]["patient_name"] == "Zara Tariq"

    # 9. Doctor accepts the consultation request
    acc = client.post(f"/api/consultations/{req_id}/accept", headers=doc_headers, json={
        "doctor_notes": "Accepted. Please rest in a dark room until consultation.",
    })
    assert acc.status_code == 200
    assert acc.json()["consultation"]["status"] == "accepted"

    # 10. Patient sees updated status & acceptance notification
    pat_list = client.get("/api/consultations", headers=pat_headers).json()["consultations"]
    assert pat_list[0]["status"] == "accepted"
    pat_notifs = client.get("/api/notifications", headers=pat_headers).json()
    assert any(n["type"] == "consultation_accepted" for n in pat_notifs["notifications"])

    # 11. Doctor marks consultation completed
    comp = client.post(f"/api/consultations/{req_id}/complete", headers=doc_headers, json={
        "doctor_notes": "Reviewed migraine history and shared follow-up plan.",
    })
    assert comp.status_code == 200
    assert comp.json()["consultation"]["status"] == "completed"
