CREATE EXTENSION IF NOT EXISTS pgcrypto;
CREATE TABLE IF NOT EXISTS public.profiles (
    id UUID PRIMARY KEY REFERENCES auth.users(id) ON DELETE CASCADE,
    role TEXT NOT NULL CHECK (role IN ('patient', 'doctor', 'admin')),
    full_name TEXT NOT NULL CHECK (length(trim(full_name)) >= 2),
    email TEXT NOT NULL UNIQUE,
    phone TEXT,
    age INT CHECK (age IS NULL OR (age >= 0 AND age <= 120)),
    sex TEXT CHECK (sex IS NULL OR sex IN ('female', 'male', 'other', 'prefer_not_to_say')),
    preferred_language TEXT NOT NULL DEFAULT 'en' CHECK (preferred_language IN ('en', 'ur', 'roman_ur')),
    ai_consent_granted BOOLEAN NOT NULL DEFAULT FALSE,
    ai_consent_at TIMESTAMPTZ,
    chronic_conditions TEXT[] NOT NULL DEFAULT '{}',
    allergies TEXT[] NOT NULL DEFAULT '{}',
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
-- 2. Doctor Profiles 
CREATE SEQUENCE IF NOT EXISTS public.doctor_code_seq START 100;

CREATE TABLE IF NOT EXISTS public.doctor_profiles (
    user_id UUID PRIMARY KEY REFERENCES public.profiles(id) ON DELETE CASCADE,
    doctor_code TEXT NOT NULL UNIQUE DEFAULT ('DOC-' || lpad(nextval('public.doctor_code_seq')::text, 3, '0')),
    specialization TEXT NOT NULL,
    sub_specialties TEXT[] NOT NULL DEFAULT '{}',
    qualifications TEXT NOT NULL,
    license_number TEXT NOT NULL,
    experience_years INT NOT NULL DEFAULT 0 CHECK (experience_years >= 0 AND experience_years <= 70),
    languages TEXT[] NOT NULL DEFAULT ARRAY['English', 'Urdu'],
    consultation_fee_pkr INT NOT NULL DEFAULT 1500 CHECK (consultation_fee_pkr >= 0 AND consultation_fee_pkr <= 100000),
    bio TEXT NOT NULL DEFAULT '',
    clinic_city TEXT NOT NULL DEFAULT 'Islamabad',
    is_available BOOLEAN NOT NULL DEFAULT TRUE,
    approval_status TEXT NOT NULL DEFAULT 'pending' CHECK (approval_status IN ('pending', 'approved', 'rejected')),
    approved_by UUID REFERENCES public.profiles(id) ON DELETE SET NULL,
    approved_at TIMESTAMPTZ,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_doctor_profiles_approval_avail
    ON public.doctor_profiles (approval_status, is_available, specialization);

-- 3. Conversations (Patient AI Triage Chats)
CREATE TABLE IF NOT EXISTS public.conversations (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    patient_id UUID NOT NULL REFERENCES public.profiles(id) ON DELETE CASCADE,
    title TEXT NOT NULL DEFAULT 'New health chat',
    title_is_custom BOOLEAN NOT NULL DEFAULT FALSE,
    language TEXT NOT NULL DEFAULT 'en' CHECK (language IN ('en', 'ur', 'roman_ur')),
    status TEXT NOT NULL DEFAULT 'active' CHECK (status IN ('active', 'collecting', 'assessed', 'emergency')),
    urgency TEXT CHECK (urgency IS NULL OR urgency IN ('Emergency', 'Urgent', 'See a Doctor Soon', 'Self-Care')),
    recommended_specialty TEXT,
    symptom_state JSONB NOT NULL DEFAULT '{}'::jsonb,
    emergency_flags JSONB NOT NULL DEFAULT '[]'::jsonb,
    triage_summary JSONB NOT NULL DEFAULT '{}'::jsonb,
    is_deleted BOOLEAN NOT NULL DEFAULT FALSE,
    deleted_at TIMESTAMPTZ,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_conversations_patient_updated
    ON public.conversations (patient_id, is_deleted, updated_at DESC);

-- ------------------------------------------------------------
-- 4. Conversation Messages
-- ------------------------------------------------------------
CREATE TABLE IF NOT EXISTS public.conversation_messages (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    conversation_id UUID NOT NULL REFERENCES public.conversations(id) ON DELETE CASCADE,
    role TEXT NOT NULL CHECK (role IN ('user', 'assistant')),
    content TEXT NOT NULL CHECK (length(trim(content)) >= 1),
    language TEXT NOT NULL DEFAULT 'en' CHECK (language IN ('en', 'ur', 'roman_ur')),
    metadata JSONB NOT NULL DEFAULT '{}'::jsonb,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_conv_messages_conv_created
    ON public.conversation_messages (conversation_id, created_at ASC);
-- 5. Triage Assessments (Assessment History)
CREATE TABLE IF NOT EXISTS public.assessments (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    patient_id UUID NOT NULL REFERENCES public.profiles(id) ON DELETE CASCADE,
    conversation_id UUID REFERENCES public.conversations(id) ON DELETE SET NULL,
    title TEXT NOT NULL,
    urgency TEXT NOT NULL CHECK (urgency IN ('Emergency', 'Urgent', 'See a Doctor Soon', 'Self-Care')),
    symptoms_summary TEXT NOT NULL,
    symptom_state JSONB NOT NULL DEFAULT '{}'::jsonb,
    emergency_flags JSONB NOT NULL DEFAULT '[]'::jsonb,
    reason TEXT NOT NULL DEFAULT '',
    next_steps JSONB NOT NULL DEFAULT '[]'::jsonb,
    warning_signs JSONB NOT NULL DEFAULT '[]'::jsonb,
    recommended_specialty TEXT NOT NULL DEFAULT 'General Physician',
    rule_urgency TEXT CHECK (rule_urgency IS NULL OR rule_urgency IN ('Emergency', 'Urgent', 'See a Doctor Soon', 'Self-Care')),
    ml_urgency TEXT CHECK (ml_urgency IS NULL OR ml_urgency IN ('Emergency', 'Urgent', 'See a Doctor Soon', 'Self-Care')),
    ml_confidence DOUBLE PRECISION,
    ai_urgency TEXT CHECK (ai_urgency IS NULL OR ai_urgency IN ('Emergency', 'Urgent', 'See a Doctor Soon', 'Self-Care')),
    model_version TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE UNIQUE INDEX IF NOT EXISTS idx_assessments_conversation_unique
    ON public.assessments (conversation_id)
    WHERE conversation_id IS NOT NULL;

CREATE INDEX IF NOT EXISTS idx_assessments_patient_created
    ON public.assessments (patient_id, created_at DESC);

-- 6. Consultation Requests (Patient -> Doctor Queue)
CREATE TABLE IF NOT EXISTS public.consultation_requests (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    patient_id UUID NOT NULL REFERENCES public.profiles(id) ON DELETE CASCADE,
    doctor_id UUID NOT NULL REFERENCES public.doctor_profiles(user_id) ON DELETE CASCADE,
    conversation_id UUID REFERENCES public.conversations(id) ON DELETE SET NULL,
    assessment_id UUID REFERENCES public.assessments(id) ON DELETE SET NULL,
    urgency TEXT NOT NULL CHECK (urgency IN ('Emergency', 'Urgent', 'See a Doctor Soon', 'Self-Care')),
    urgency_rank SMALLINT GENERATED ALWAYS AS (
        CASE urgency
            WHEN 'Emergency' THEN 1
            WHEN 'Urgent' THEN 2
            WHEN 'See a Doctor Soon' THEN 3
            ELSE 4
        END
    ) STORED,
    status TEXT NOT NULL DEFAULT 'pending' CHECK (status IN ('pending', 'accepted', 'declined', 'completed', 'cancelled')),
    patient_consent_shared BOOLEAN NOT NULL CHECK (patient_consent_shared = TRUE),
    patient_notes TEXT NOT NULL DEFAULT '',
    doctor_notes TEXT NOT NULL DEFAULT '',
    triage_snapshot JSONB NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    responded_at TIMESTAMPTZ,
    completed_at TIMESTAMPTZ
);

-- Block duplicate pending consultation requests from the same patient to the same doctor
CREATE UNIQUE INDEX IF NOT EXISTS idx_consultation_no_duplicate_pending
    ON public.consultation_requests (patient_id, doctor_id)
    WHERE status = 'pending';

-- Queue ordering: urgency first, then waiting time (oldest first)
CREATE INDEX IF NOT EXISTS idx_consultation_doctor_queue
    ON public.consultation_requests (doctor_id, status, urgency_rank ASC, created_at ASC);

CREATE INDEX IF NOT EXISTS idx_consultation_patient
    ON public.consultation_requests (patient_id, created_at DESC)
-- 7. Notifications (Live Doctor & Patient Alerts)
CREATE TABLE IF NOT EXISTS public.notifications (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id UUID NOT NULL REFERENCES public.profiles(id) ON DELETE CASCADE,
    type TEXT NOT NULL,
    title TEXT NOT NULL,
    body TEXT NOT NULL,
    payload JSONB NOT NULL DEFAULT '{}'::jsonb,
    is_read BOOLEAN NOT NULL DEFAULT FALSE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_notifications_user_unread
    ON public.notifications (user_id, is_read, created_at DESC);

-- ------------------------------------------------------------
-- 8. Audit Logs (Security & Accountability)
-- ------------------------------------------------------------
CREATE TABLE IF NOT EXISTS public.audit_logs (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    actor_id UUID REFERENCES public.profiles(id) ON DELETE SET NULL,
    action TEXT NOT NULL,
    resource_type TEXT NOT NULL,
    resource_id TEXT,
    details JSONB NOT NULL DEFAULT '{}'::jsonb,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
-- 9. Triggers: updated_at + Consultation State Machine + Doctor Guard
CREATE OR REPLACE FUNCTION public.set_updated_at()
RETURNS TRIGGER
LANGUAGE plpgsql
AS $$
BEGIN
    NEW.updated_at := NOW();
    RETURN NEW;
END;
$$;

DROP TRIGGER IF EXISTS trg_profiles_updated_at ON public.profiles;
CREATE TRIGGER trg_profiles_updated_at
    BEFORE UPDATE ON public.profiles
    FOR EACH ROW EXECUTE FUNCTION public.set_updated_at();

DROP TRIGGER IF EXISTS trg_doctor_profiles_updated_at ON public.doctor_profiles;
CREATE TRIGGER trg_doctor_profiles_updated_at
    BEFORE UPDATE ON public.doctor_profiles
    FOR EACH ROW EXECUTE FUNCTION public.set_updated_at();

DROP TRIGGER IF EXISTS trg_conversations_updated_at ON public.conversations;
CREATE TRIGGER trg_conversations_updated_at
    BEFORE UPDATE ON public.conversations
    FOR EACH ROW EXECUTE FUNCTION public.set_updated_at();

DROP TRIGGER IF EXISTS trg_assessments_updated_at ON public.assessments;
CREATE TRIGGER trg_assessments_updated_at
    BEFORE UPDATE ON public.assessments
    FOR EACH ROW EXECUTE FUNCTION public.set_updated_at();

DROP TRIGGER IF EXISTS trg_consultations_updated_at ON public.consultation_requests;
CREATE TRIGGER trg_consultations_updated_at
    BEFORE UPDATE ON public.consultation_requests
    FOR EACH ROW EXECUTE FUNCTION public.set_updated_at();

-- Enforce legal consultation status transitions
CREATE OR REPLACE FUNCTION public.enforce_consultation_transition()
RETURNS TRIGGER
LANGUAGE plpgsql
AS $$
BEGIN
    IF OLD.status = NEW.status THEN
        RETURN NEW;
    END IF;

    IF OLD.status = 'pending' AND NEW.status IN ('accepted', 'declined', 'cancelled') THEN
        IF NEW.status IN ('accepted', 'declined') AND NEW.responded_at IS NULL THEN
            NEW.responded_at := NOW();
        END IF;
        RETURN NEW;
    END IF;

    IF OLD.status = 'accepted' AND NEW.status IN ('completed', 'cancelled') THEN
        IF NEW.status = 'completed' AND NEW.completed_at IS NULL THEN
            NEW.completed_at := NOW();
        END IF;
        RETURN NEW;
    END IF;

    RAISE EXCEPTION 'Invalid consultation status transition from % to %', OLD.status, NEW.status;
END;
$$;

DROP TRIGGER IF EXISTS trg_consultation_transition ON public.consultation_requests;
CREATE TRIGGER trg_consultation_transition
    BEFORE UPDATE ON public.consultation_requests
    FOR EACH ROW EXECUTE FUNCTION public.enforce_consultation_transition();

-- Ensure consultation requests can only target approved doctors
CREATE OR REPLACE FUNCTION public.check_doctor_is_approved()
RETURNS TRIGGER
LANGUAGE plpgsql
AS $$
DECLARE
    doc_status TEXT;
BEGIN
    SELECT approval_status INTO doc_status
    FROM public.doctor_profiles
    WHERE user_id = NEW.doctor_id;

    IF doc_status IS DISTINCT FROM 'approved' THEN
        RAISE EXCEPTION 'Cannot send consultation request to an unapproved doctor';
    END IF;
    RETURN NEW;
END;
$$;

DROP TRIGGER IF EXISTS trg_consultation_doctor_approved ON public.consultation_requests;
CREATE TRIGGER trg_consultation_doctor_approved
    BEFORE INSERT ON public.consultation_requests
    FOR EACH ROW EXECUTE FUNCTION public.check_doctor_is_approved();
