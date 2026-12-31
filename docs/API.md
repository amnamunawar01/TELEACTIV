# TeleACTIV Backend API Reference

Base URL (local development): `http://127.0.0.1:8001`
Interactive OpenAPI docs: `http://127.0.0.1:8001/docs`

## System & Module 2 Status
- `GET /api/health` — API health, auth mode, ML model version/readiness, LLM provider status.
- `GET /api/coming-soon/status` — Explicit Module 2 coming-soon flags (audio, vocal stress, prescriptions).

## Authentication & Profiles
- `POST /api/auth/register/patient` — Register patient account.
- `POST /api/auth/register/doctor` — Register doctor account (created with `approval_status = 'pending'`).
- `POST /api/auth/login` — Authenticate Patient, Doctor, or Admin.
- `POST /api/auth/refresh` — Refresh expired access token.
- `GET /api/auth/me` — Current user profile + live dashboard KPI counts.
- `PATCH /api/auth/profile` — Update patient profile (age, sex, language, chronic conditions, allergies).
- `POST /api/auth/consent` — Grant or revoke external AI privacy consent.

## Conversations, Triage Chat & Assessments (Patient)
- `GET /api/conversations?q=` — List and search patient's non-deleted chats.
- `POST /api/conversations` — Create a new conversation.
- `GET /api/conversations/{conversation_id}` — Fetch conversation details and messages.
- `PATCH /api/conversations/{conversation_id}` — Rename conversation (also updates assessment title).
- `DELETE /api/conversations/{conversation_id}` — Delete chat (soft-deletes if linked to a consultation so doctor summaries stay preserved).
- `POST /api/conversations/{conversation_id}/messages` — Send patient message; runs Red-Flag Rules -> State Tracker -> ML Model -> Consenting LLM / Guided Fallback -> Final Urgency.
- `GET /api/assessments` — Assessment history (topic title, date, urgency, symptoms, chat link).
- `GET /api/assessments/{assessment_id}/export` — Downloadable Markdown triage summary.

## Doctors & Recommendations
- `GET /api/doctors?specialization=&max_fee=&language=&available_only=&q=` — Filter approved doctors.
- `GET /api/doctors/recommend?conversation_id=&assessment_id=&specialty=&max_fee=` — Returns `best_match` + ranked alternatives with transparent `match_reasons` and `is_emergency` warning flag.
- `GET /api/doctors/{doctor_id}` — Approved doctor profile detail.
- `PATCH /api/doctors/me/profile` — Doctor updates own profile (cannot alter `approval_status`).
- `PATCH /api/doctors/me/availability` — Quick online/offline availability switch.

## Consultations & Queue
- `POST /api/consultations` — Patient sends request (requires `patient_consent_shared: true`, blocks duplicate pending request with HTTP `409`).
- `GET /api/consultations` — Patient gets own requests; Doctor gets ONLY their requested patients sorted by `urgency_rank ASC, created_at ASC`.
- `GET /api/consultations/{request_id}` — Detailed view with frozen `triage_snapshot`.
- `POST /api/consultations/{request_id}/cancel` — Patient cancels while `pending`.
- `POST /api/consultations/{request_id}/accept` — Approved doctor accepts `pending` request.
- `POST /api/consultations/{request_id}/decline` — Approved doctor declines `pending` request.
- `POST /api/consultations/{request_id}/complete` — Approved doctor marks `accepted` request `completed`.

## Live Notifications & Admin
- `GET /api/notifications` — List notifications + `unread_count`.
- `POST /api/notifications/{id}/read` & `POST /api/notifications/read-all` — Mark read.
- `GET /api/notifications/stream?token=...` — Server-Sent Events (SSE) live push stream.
- `GET /api/admin/doctors` — Admin lists all doctor applications.
- `POST /api/admin/doctors/{doctor_id}/approval` — Admin approves or rejects a doctor account.
