-- ============================================================
-- TeleACTIV Row-Level Security (RLS) Policies
-- Run AFTER database/schema.sql in Supabase SQL Editor.
-- ============================================================

-- Helper functions (SECURITY DEFINER to avoid recursive RLS lookups)
CREATE OR REPLACE FUNCTION public.current_user_role()
RETURNS TEXT
LANGUAGE sql
STABLE
SECURITY DEFINER
SET search_path = public
AS $$
    SELECT role FROM public.profiles WHERE id = auth.uid();
$$;

CREATE OR REPLACE FUNCTION public.is_admin()
RETURNS BOOLEAN
LANGUAGE sql
STABLE
SECURITY DEFINER
SET search_path = public
AS $$
    SELECT EXISTS (
        SELECT 1 FROM public.profiles
        WHERE id = auth.uid() AND role = 'admin'
    );
$$;

CREATE OR REPLACE FUNCTION public.doctor_has_patient_request(p_patient_id UUID)
RETURNS BOOLEAN
LANGUAGE sql
STABLE
SECURITY DEFINER
SET search_path = public
AS $$
    SELECT EXISTS (
        SELECT 1 FROM public.consultation_requests
        WHERE doctor_id = auth.uid() AND patient_id = p_patient_id
    );
$$;

CREATE OR REPLACE FUNCTION public.is_approved_doctor(p_user_id UUID)
RETURNS BOOLEAN
LANGUAGE sql
STABLE
SECURITY DEFINER
SET search_path = public
AS $$
    SELECT EXISTS (
        SELECT 1 FROM public.doctor_profiles
        WHERE user_id = p_user_id AND approval_status = 'approved'
    );
$$;

-- Enable RLS on every application table
ALTER TABLE public.profiles ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.doctor_profiles ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.conversations ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.conversation_messages ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.assessments ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.consultation_requests ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.notifications ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.audit_logs ENABLE ROW LEVEL SECURITY;

-- Force RLS even for table owners during testing? Keep default so service_role / postgres migrations work,
-- while authenticated role is strictly governed by RLS.
GRANT USAGE ON SCHEMA public TO anon, authenticated, service_role;
GRANT SELECT, INSERT, UPDATE, DELETE ON ALL TABLES IN SCHEMA public TO authenticated;
GRANT ALL PRIVILEGES ON ALL TABLES IN SCHEMA public TO service_role;
GRANT USAGE, SELECT ON ALL SEQUENCES IN SCHEMA public TO authenticated, service_role;

-- ------------------------------------------------------------
-- 1. profiles policies
-- ------------------------------------------------------------
DROP POLICY IF EXISTS profiles_select_self ON public.profiles;
CREATE POLICY profiles_select_self ON public.profiles
    FOR SELECT TO authenticated
    USING (id = auth.uid());

DROP POLICY IF EXISTS profiles_select_approved_doctors ON public.profiles;
CREATE POLICY profiles_select_approved_doctors ON public.profiles
    FOR SELECT TO authenticated
    USING (public.is_approved_doctor(id));

DROP POLICY IF EXISTS profiles_select_requested_patients ON public.profiles;
CREATE POLICY profiles_select_requested_patients ON public.profiles
    FOR SELECT TO authenticated
    USING (public.doctor_has_patient_request(id));

DROP POLICY IF EXISTS profiles_select_admin ON public.profiles;
CREATE POLICY profiles_select_admin ON public.profiles
    FOR SELECT TO authenticated
    USING (public.is_admin());

DROP POLICY IF EXISTS profiles_insert_self ON public.profiles;
CREATE POLICY profiles_insert_self ON public.profiles
    FOR INSERT TO authenticated
    WITH CHECK (id = auth.uid() AND role IN ('patient', 'doctor'));

DROP POLICY IF EXISTS profiles_update_self ON public.profiles;
CREATE POLICY profiles_update_self ON public.profiles
    FOR UPDATE TO authenticated
    USING (id = auth.uid())
    WITH CHECK (id = auth.uid() AND role = public.current_user_role());

DROP POLICY IF EXISTS profiles_admin_update ON public.profiles;
CREATE POLICY profiles_admin_update ON public.profiles
    FOR UPDATE TO authenticated
    USING (public.is_admin())
    WITH CHECK (public.is_admin());

-- ------------------------------------------------------------
-- 2. doctor_profiles policies
-- ------------------------------------------------------------
DROP POLICY IF EXISTS doctor_profiles_select_approved ON public.doctor_profiles;
CREATE POLICY doctor_profiles_select_approved ON public.doctor_profiles
    FOR SELECT TO authenticated
    USING (approval_status = 'approved');

DROP POLICY IF EXISTS doctor_profiles_select_self ON public.doctor_profiles;
CREATE POLICY doctor_profiles_select_self ON public.doctor_profiles
    FOR SELECT TO authenticated
    USING (user_id = auth.uid());

DROP POLICY IF EXISTS doctor_profiles_select_admin ON public.doctor_profiles;
CREATE POLICY doctor_profiles_select_admin ON public.doctor_profiles
    FOR SELECT TO authenticated
    USING (public.is_admin());

DROP POLICY IF EXISTS doctor_profiles_insert_self ON public.doctor_profiles;
CREATE POLICY doctor_profiles_insert_self ON public.doctor_profiles
    FOR INSERT TO authenticated
    WITH CHECK (user_id = auth.uid() AND approval_status = 'pending');

-- Doctors can update their own availability/profile, but CANNOT approve themselves
DROP POLICY IF EXISTS doctor_profiles_update_self ON public.doctor_profiles;
CREATE POLICY doctor_profiles_update_self ON public.doctor_profiles
    FOR UPDATE TO authenticated
    USING (user_id = auth.uid())
    WITH CHECK (
        user_id = auth.uid()
        AND approval_status = (SELECT dp.approval_status FROM public.doctor_profiles dp WHERE dp.user_id = auth.uid())
    );

DROP POLICY IF EXISTS doctor_profiles_update_admin ON public.doctor_profiles;
CREATE POLICY doctor_profiles_update_admin ON public.doctor_profiles
    FOR UPDATE TO authenticated
    USING (public.is_admin())
    WITH CHECK (public.is_admin());

-- ------------------------------------------------------------
-- 3. conversations policies (strictly patient-owned)
-- ------------------------------------------------------------
DROP POLICY IF EXISTS conversations_patient_all ON public.conversations;
CREATE POLICY conversations_patient_all ON public.conversations
    FOR ALL TO authenticated
    USING (patient_id = auth.uid())
    WITH CHECK (patient_id = auth.uid());

-- ------------------------------------------------------------
-- 4. conversation_messages policies (strictly patient-owned)
-- ------------------------------------------------------------
DROP POLICY IF EXISTS conv_messages_patient_all ON public.conversation_messages;
CREATE POLICY conv_messages_patient_all ON public.conversation_messages
    FOR ALL TO authenticated
    USING (
        EXISTS (
            SELECT 1 FROM public.conversations c
            WHERE c.id = conversation_messages.conversation_id
              AND c.patient_id = auth.uid()
        )
    )
    WITH CHECK (
        EXISTS (
            SELECT 1 FROM public.conversations c
            WHERE c.id = conversation_messages.conversation_id
              AND c.patient_id = auth.uid()
        )
    );

-- ------------------------------------------------------------
-- 5. assessments policies (patient-owned; doctors see only linked requests)
-- ------------------------------------------------------------
DROP POLICY IF EXISTS assessments_patient_all ON public.assessments;
CREATE POLICY assessments_patient_all ON public.assessments
    FOR ALL TO authenticated
    USING (patient_id = auth.uid())
    WITH CHECK (patient_id = auth.uid());

DROP POLICY IF EXISTS assessments_doctor_linked ON public.assessments;
CREATE POLICY assessments_doctor_linked ON public.assessments
    FOR SELECT TO authenticated
    USING (
        EXISTS (
            SELECT 1 FROM public.consultation_requests cr
            WHERE cr.assessment_id = assessments.id
              AND cr.doctor_id = auth.uid()
        )
    );

-- ------------------------------------------------------------
-- 6. consultation_requests policies
-- ------------------------------------------------------------
DROP POLICY IF EXISTS consultations_patient_select ON public.consultation_requests;
CREATE POLICY consultations_patient_select ON public.consultation_requests
    FOR SELECT TO authenticated
    USING (patient_id = auth.uid());

DROP POLICY IF EXISTS consultations_patient_insert ON public.consultation_requests;
CREATE POLICY consultations_patient_insert ON public.consultation_requests
    FOR INSERT TO authenticated
    WITH CHECK (
        patient_id = auth.uid()
        AND status = 'pending'
        AND patient_consent_shared = TRUE
    );

DROP POLICY IF EXISTS consultations_patient_cancel ON public.consultation_requests;
CREATE POLICY consultations_patient_cancel ON public.consultation_requests
    FOR UPDATE TO authenticated
    USING (patient_id = auth.uid() AND status = 'pending')
    WITH CHECK (patient_id = auth.uid() AND status = 'cancelled');

DROP POLICY IF EXISTS consultations_doctor_select ON public.consultation_requests;
CREATE POLICY consultations_doctor_select ON public.consultation_requests
    FOR SELECT TO authenticated
    USING (doctor_id = auth.uid());

DROP POLICY IF EXISTS consultations_doctor_update ON public.consultation_requests;
CREATE POLICY consultations_doctor_update ON public.consultation_requests
    FOR UPDATE TO authenticated
    USING (doctor_id = auth.uid() AND status IN ('pending', 'accepted'))
    WITH CHECK (doctor_id = auth.uid() AND status IN ('accepted', 'declined', 'completed'));

-- ------------------------------------------------------------
-- 7. notifications policies
-- ------------------------------------------------------------
DROP POLICY IF EXISTS notifications_self_select ON public.notifications;
CREATE POLICY notifications_self_select ON public.notifications
    FOR SELECT TO authenticated
    USING (user_id = auth.uid());

DROP POLICY IF EXISTS notifications_self_update ON public.notifications;
CREATE POLICY notifications_self_update ON public.notifications
    FOR UPDATE TO authenticated
    USING (user_id = auth.uid())
    WITH CHECK (user_id = auth.uid());

-- ------------------------------------------------------------
-- 8. audit_logs policies
-- ------------------------------------------------------------
DROP POLICY IF EXISTS audit_logs_admin_select ON public.audit_logs;
CREATE POLICY audit_logs_admin_select ON public.audit_logs
    FOR SELECT TO authenticated
    USING (public.is_admin());
