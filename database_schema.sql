-- Extensões
CREATE EXTENSION IF NOT EXISTS "uuid-ossp";

-- Profiles (estende auth.users do Supabase)
CREATE TABLE profiles (
    id UUID PRIMARY KEY REFERENCES auth.users(id) ON DELETE CASCADE,
    full_name VARCHAR(255) NOT NULL,
    cpf VARCHAR(11) UNIQUE NOT NULL,
    role VARCHAR(20) CHECK (role IN (
        'radiologist',
        'medical_doctor',
        'admin'
    )),
    lgpd_consent BOOLEAN DEFAULT FALSE,
    lgpd_consent_date TIMESTAMPTZ,
    created_at TIMESTAMPTZ DEFAULT NOW(),
    updated_at TIMESTAMPTZ DEFAULT NOW()
);

-- Exames
CREATE TABLE exams (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    radiologist_id UUID REFERENCES profiles(id) NOT NULL,
    patient_name VARCHAR(255) NOT NULL,
    patient_cpf VARCHAR(11) NOT NULL,
    exam_type VARCHAR(100) NOT NULL,
    clinical_description TEXT NOT NULL,
    clinical_justification TEXT NOT NULL, -- LGPD: finalidade
    status VARCHAR(20) DEFAULT 'pending' CHECK (status IN (
        'pending',
        'in_progress',
        'completed',
        'archived'
    )),
    assigned_doctor_id UUID REFERENCES profiles(id),
    storage_path TEXT, -- path no Supabase Storage
    backup_path TEXT, -- path no Google Drive
    image_count INTEGER DEFAULT 0,
    total_size_mb DECIMAL(10,2),
    created_at TIMESTAMPTZ DEFAULT NOW(),
    images_uploaded_at TIMESTAMPTZ,
    assigned_at TIMESTAMPTZ,
    archived_at TIMESTAMPTZ,
    backup_completed_at TIMESTAMPTZ,
    last_modified_at TIMESTAMPTZ DEFAULT NOW()
);

-- Laudos
CREATE TABLE reports (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    exam_id UUID REFERENCES exams(id) ON DELETE CASCADE NOT NULL,
    doctor_id UUID REFERENCES profiles(id) NOT NULL,
    report_text TEXT NOT NULL,
    version INTEGER DEFAULT 1,
    status VARCHAR(20) DEFAULT 'draft' CHECK (status IN (
        'draft',
        'completed'
    )),
    report_started_at TIMESTAMPTZ DEFAULT NOW(),
    report_completed_at TIMESTAMPTZ,
    time_to_complete_minutes INTEGER,
    created_at TIMESTAMPTZ DEFAULT NOW(),
    updated_at TIMESTAMPTZ DEFAULT NOW()
);

-- Auditoria
CREATE TABLE audit_log (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    timestamp TIMESTAMPTZ DEFAULT NOW(),
    action VARCHAR(50) NOT NULL,
    user_id UUID REFERENCES profiles(id) ON DELETE SET NULL,
    exam_id UUID REFERENCES exams(id) ON DELETE SET NULL,
    ip_address INET,
    user_agent TEXT,
    details JSONB,
    before_state JSONB,
    after_state JSONB,
    session_id UUID
);

-- Backup tracking
CREATE TABLE backup_history (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    exam_id UUID REFERENCES exams(id) ON DELETE CASCADE NOT NULL,
    backup_date TIMESTAMPTZ DEFAULT NOW(),
    drive_folder_id VARCHAR(255),
    files_backed_up INTEGER,
    total_size_mb DECIMAL(10,2),
    status VARCHAR(20) CHECK (status IN (
        'success',
        'failed',
        'in_progress'
    )),
    error_message TEXT
);

-- Storage metrics
CREATE TABLE storage_metrics (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    recorded_at TIMESTAMPTZ DEFAULT NOW(),
    supabase_used_mb DECIMAL(10,2),
    supabase_limit_mb DECIMAL(10,2) DEFAULT 1024,
    drive_used_mb DECIMAL(10,2),
    total_exams INTEGER,
    pending_backup_count INTEGER
);

-- Índices para performance
CREATE INDEX idx_exams_status ON exams(status);
CREATE INDEX idx_exams_radiologist ON exams(radiologist_id);
CREATE INDEX idx_exams_doctor ON exams(assigned_doctor_id);
CREATE INDEX idx_exams_created ON exams(created_at);
CREATE INDEX idx_reports_exam ON reports(exam_id);
CREATE INDEX idx_audit_timestamp ON audit_log(timestamp DESC);
CREATE INDEX idx_audit_user ON audit_log(user_id);

-- Row Level Security (RLS)
ALTER TABLE profiles ENABLE ROW LEVEL SECURITY;
ALTER TABLE exams ENABLE ROW LEVEL SECURITY;
ALTER TABLE reports ENABLE ROW LEVEL SECURITY;
ALTER TABLE audit_log ENABLE ROW LEVEL SECURITY;

-- Policies para profiles
CREATE POLICY "Allow all authenticated users to view their own profile"
ON profiles FOR SELECT
USING (auth.uid() = id);

CREATE POLICY "Allow authenticated users to update their own profile"
ON profiles FOR UPDATE
USING (auth.uid() = id);

-- Policies para exams
CREATE POLICY "Radiologists can view own exams"
ON exams FOR SELECT
USING (radiologist_id = auth.uid());

CREATE POLICY "Doctors can view assigned exams"
ON exams FOR SELECT
USING (assigned_doctor_id = auth.uid());

CREATE POLICY "Radiologists can insert exams"
ON exams FOR INSERT
WITH CHECK (radiologist_id = auth.uid());

CREATE POLICY "Admins can view all exams"
ON exams FOR SELECT
USING (EXISTS (SELECT 1 FROM profiles WHERE id = auth.uid() AND role = 'admin'));

-- Policies para reports
CREATE POLICY "Doctors can create reports for assigned exams"
ON reports FOR INSERT
WITH CHECK (
    doctor_id = auth.uid() AND
    EXISTS (SELECT 1 FROM exams WHERE id = exam_id AND assigned_doctor_id = auth.uid())
);

CREATE POLICY "Doctors can view own reports"
ON reports FOR SELECT
USING (doctor_id = auth.uid());

CREATE POLICY "Doctors can update own reports"
ON reports FOR UPDATE
USING (doctor_id = auth.uid());

CREATE POLICY "Admins can view all reports"
ON reports FOR SELECT
USING (EXISTS (SELECT 1 FROM profiles WHERE id = auth.uid() AND role = 'admin'));

-- Policies para audit_log
CREATE POLICY "Users can view their own audit logs"
ON audit_log FOR SELECT
USING (user_id = auth.uid());

CREATE POLICY "Admins can view all audit logs"
ON audit_log FOR SELECT
USING (EXISTS (SELECT 1 FROM profiles WHERE id = auth.uid() AND role = 'admin'));

-- Trigger para logar automaticamente edições em reports
CREATE OR REPLACE FUNCTION log_report_changes()
RETURNS TRIGGER AS $$
BEGIN
    INSERT INTO audit_log (action, user_id, exam_id, before_state, after_state)
    VALUES (
        'EDIT_REPORT',
        auth.uid(),
        NEW.exam_id,
        row_to_json(OLD),
        row_to_json(NEW)
    );
    RETURN NEW;
END;
$$ LANGUAGE plpgsql SECURITY DEFINER;

CREATE TRIGGER report_audit_trigger
AFTER UPDATE ON reports
FOR EACH ROW EXECUTE FUNCTION log_report_changes();

-- Função para calcular métricas de storage (a ser chamada por um worker ou manualmente)
CREATE OR REPLACE FUNCTION update_storage_metrics()
RETURNS void AS $$
BEGIN
    INSERT INTO storage_metrics (
        supabase_used_mb,
        total_exams,
        pending_backup_count
    )
    SELECT
        COALESCE(SUM(total_size_mb), 0),
        COUNT(*),
        COUNT(*) FILTER (WHERE status = 'completed' AND backup_completed_at IS NULL)
    FROM exams
    WHERE archived_at IS NULL;
END;
$$ LANGUAGE plpgsql;

-- Função para anonimizar exames antigos (a ser chamada por um worker ou manualmente)
CREATE OR REPLACE FUNCTION anonymize_old_exams()
RETURNS INTEGER AS $$
DECLARE
    affected_rows INTEGER;
BEGIN
    UPDATE exams
    SET
        patient_name = 'ANONIMIZADO',
        patient_cpf = '***********',
        clinical_description = 'Dados anonimizados conforme LGPD'
    WHERE
        created_at < NOW() - INTERVAL '5 years'
        AND status = 'archived'
    RETURNING COUNT(*) INTO affected_rows;
    
    RETURN affected_rows;
END;
$$ LANGUAGE plpgsql;

