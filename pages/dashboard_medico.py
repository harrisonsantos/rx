"""
Dashboard do médico radiologista - funcionalidades para laudagem de exames
"""

import streamlit as st
from supabase import Client
from datetime import datetime, timedelta
import uuid
from utils.audit_logger import log_audit
from utils.data_utils import mask_cpf, format_status, calculate_turnaround, format_time_ago

def get_report_templates(exam_type: str):
    # Simulação de templates de laudo
    templates = {
        "Raio-X": {
            "Normal": "IMPRESSÃO DIAGNÓSTICA: Ausência de alterações significativas.",
            "Pneumonia": "IMPRESSÃO DIAGNÓSTICA: Consolidação pulmonar compatível com pneumonia."
        },
        "Tomografia": {
            "Normal": "IMPRESSÃO DIAGNÓSTICA: Exame sem alterações agudas.",
            "AVC": "IMPRESSÃO DIAGNÓSTICA: Sinais de acidente vascular cerebral isquêmico em fase aguda."
        },
        "Ressonância Magnética": {
            "Normal": "IMPRESSÃO DIAGNÓSTICA: Sem alterações de sinal ou morfológicas relevantes."
        },
        "Ultrassom": {
            "Normal": "IMPRESSÃO DIAGNÓSTICA: Estruturas avaliadas dentro dos limites da normalidade."
        },
        "Mamografia": {
            "Normal": "IMPRESSÃO DIAGNÓSTICA: BIRADS 1 - Negativo."
        },
        "Outro": {
            "Vazio": ""
        }
    }
    return templates.get(exam_type, templates["Outro"])

def load_exam_images(supabase: Client, storage_path: str):
    # Carregar imagens do Supabase Storage
    try:
        # O storage_path é user_id/exam_id
        bucket_name = "exam-images"
        files = supabase.storage.from_(bucket_name).list(storage_path + "/")
        
        image_urls = []
        for file in files:
            if file["name"].lower().endswith((".jpg", ".jpeg", ".png")):
                # Gerar URL pública temporária para exibição
                url_response = supabase.storage.from_(bucket_name).create_signed_url(
                    f"{storage_path}/{file["name"]}", 60 # URL válida por 60 segundos
                )
                image_urls.append(url_response["signedURL"])
        return image_urls
    except Exception as e:
        st.error(f"Erro ao carregar imagens do storage: {e}")
        return []

def save_report_draft(supabase: Client, exam_id: str, report_id: str, report_text: str):
    user_id = st.session_state.user.id
    current_time = datetime.now().isoformat()

    if report_id:
        # Update existing report (draft or completed being edited)
        try:
            # Fetch current report to get before_state for audit
            old_report_response = supabase.table("reports").select("*").eq("id", report_id).single().execute()
            old_report_data = old_report_response.data

            supabase.table("reports").update({
                "report_text": report_text,
                "updated_at": current_time,
                "version": old_report_data["version"] + 1 # Increment version on update
            }).eq("id", report_id).execute()
            log_audit(supabase, "SAVE_DRAFT", user_id, exam_id, before_state=old_report_data, after_state={"report_text": report_text, "version": old_report_data["version"] + 1})
        except Exception as e:
            st.error(f"Erro ao salvar rascunho: {e}")
    else:
        # Create new report draft
        try:
            new_report_data = {
                "id": str(uuid.uuid4()),
                "exam_id": exam_id,
                "doctor_id": user_id,
                "report_text": report_text,
                "status": "draft",
                "report_started_at": current_time,
                "created_at": current_time,
                "updated_at": current_time
            }
            supabase.table("reports").insert(new_report_data).execute()
            log_audit(supabase, "START_REPORT", user_id, exam_id, after_state=new_report_data)
        except Exception as e:
            st.error(f"Erro ao criar rascunho: {e}")

def finalize_report(supabase: Client, exam_id: str, report_id: str, report_text: str):
    user_id = st.session_state.user.id
    current_time = datetime.now().isoformat()

    try:
        # Fetch current report to get before_state for audit and calculate time_to_complete
        old_report_response = supabase.table("reports").select("*").eq("id", report_id).single().execute()
        old_report_data = old_report_response.data

        report_started_at = datetime.fromisoformat(old_report_data["report_started_at"])
        time_to_complete_minutes = int((datetime.now() - report_started_at).total_seconds() / 60)

        supabase.table("reports").update({
            "report_text": report_text,
            "status": "completed",
            "report_completed_at": current_time,
            "time_to_complete_minutes": time_to_complete_minutes,
            "updated_at": current_time,
            "version": old_report_data["version"] + 1
        }).eq("id", report_id).execute()

        # Update exam status
        supabase.table("exams").update({
            "status": "completed",
            "last_modified_at": current_time
        }).eq("id", exam_id).execute()

        log_audit(supabase, "COMPLETE_REPORT", user_id, exam_id, before_state=old_report_data, after_state={
            "report_text": report_text,
            "status": "completed",
            "report_completed_at": current_time,
            "time_to_complete_minutes": time_to_complete_minutes
        })
    except Exception as e:
        st.error(f"Erro ao finalizar laudo: {e}")

def show_report_editor(supabase: Client):
    exam_id = st.session_state.current_exam
    user_id = st.session_state.user.id
    
    # Buscar dados do exame
    try:
        exam_response = supabase.table("exams").select("*").eq("id", exam_id).single().execute()
        exam_data = exam_response.data
    except Exception as e:
        st.error(f"Erro ao carregar dados do exame: {e}")
        st.session_state.current_exam = None
        st.rerun()
        return
    
    st.divider()
    st.subheader("📝 Editor de Laudo")
    
    # Layout em duas colunas
    col_left, col_right = st.columns([1, 1])
    
    with col_left:
        st.write("### 🖼️ Imagens do Exame")
        
        # Carregar imagens do Supabase Storage
        images = load_exam_images(supabase, exam_data["storage_path"])
            
        if images:
            # Navegação entre imagens
            if 'current_img_idx' not in st.session_state or st.session_state.current_img_idx >= len(images):
                st.session_state.current_img_idx = 0
            current_img_idx = st.session_state.current_img_idx
            
            st.image(images[current_img_idx], use_container_width=True)
            
            col1, col2, col3 = st.columns([1, 2, 1])
            with col1:
                if st.button("⬅️ Anterior", key="prev_img"):
                    if current_img_idx > 0:
                        st.session_state.current_img_idx = current_img_idx - 1
                        st.rerun()
            
            with col2:
                st.write(f"Imagem {current_img_idx + 1} de {len(images)}")
            
            with col3:
                if st.button("Próxima ➡️", key="next_img"):
                    if current_img_idx < len(images) - 1:
                        st.session_state.current_img_idx = current_img_idx + 1
                        st.rerun()
            
            # Thumbnails
            st.write("---")
            thumb_cols = st.columns(min(len(images), 5))
            for idx, img in enumerate(images[:5]):
                with thumb_cols[idx]:
                    if st.button("📷", key=f"thumb_{idx}"):
                        st.session_state.current_img_idx = idx
                        st.rerun()
        else:
            st.warning("Nenhuma imagem disponível")
        
        # Informações do exame
        st.write("---")
        st.write("### 📋 Informações do Exame")
        st.write(f"**Paciente:** {exam_data["patient_name"]}")
        st.write(f"**CPF:** {mask_cpf(exam_data["patient_cpf"])}")
        st.write(f"**Tipo:** {exam_data["exam_type"]}")
        st.write(f"**Descrição Clínica:** {exam_data["clinical_description"]}")
    
    with col_right:
        st.write("### ✍️ Laudo Médico")
        
        # Verificar se já existe laudo draft
        existing_report_response = supabase.table("reports").select("*").eq(
            "exam_id", exam_id
        ).eq("doctor_id", user_id).order("version", desc=True).limit(1).execute()
        
        current_text = ""
        report_id = None
        
        if existing_report_response.data:
            current_text = existing_report_response.data[0]["report_text"]
            report_id = existing_report_response.data[0]["id"]
            st.info(f"📝 Editando laudo - Versão {existing_report_response.data[0]["version"]}")
        
        # Templates
        with st.expander("📑 Templates de Laudo"):
            templates = get_report_templates(exam_data["exam_type"])
            template_options = list(templates.keys())
            selected_template_name = st.selectbox("Escolha um template", template_options)
            if st.button("Aplicar Template", key="apply_template"):
                current_text = templates[selected_template_name]
                # st.rerun() # Rerun here would clear the text_area input, so we update the value directly
        
        # Editor
        report_text = st.text_area(
            "Texto do Laudo",
            value=current_text,
            height=400,
            help="Use Markdown para formatação",
            key="report_editor_text_area"
        )
        
        # Preview
        with st.expander("👁️ Preview do Laudo"):
            st.markdown(report_text)
        
        # Ações
        col1, col2, col3 = st.columns(3)
        
        with col1:
            if st.button("💾 Salvar Rascunho", use_container_width=True):
                save_report_draft(supabase, exam_id, report_id, report_text)
                st.success("Rascunho salvo!")
                log_audit(supabase, "SAVE_DRAFT", user_id, exam_id)
        
        with col2:
            if st.button("✅ Finalizar Laudo", use_container_width=True):
                if len(report_text.strip()) < 50:
                    st.error("Laudo muito curto!")
                else:
                    finalize_report(supabase, exam_id, report_id, report_text)
                    st.success("✅ Laudo finalizado!")
                    st.balloons()
                    log_audit(supabase, "COMPLETE_REPORT", user_id, exam_id)
                    del st.session_state.current_exam
                    # time.sleep(2) # Avoid using time.sleep in Streamlit apps as it blocks the UI
                    st.rerun()
        
        with col3:
            if st.button("❌ Cancelar", use_container_width=True):
                del st.session_state.current_exam
                st.rerun()

def show_pending_exams_queue(supabase: Client):
    st.subheader("⏳ Fila de Laudos Pendentes")
    user_id = st.session_state.user.id

    # Buscar exames com status 'pending' ou 'in_progress' e não atribuídos ou atribuídos ao médico atual
    try:
        exams_response = supabase.table("exams").select("*").or_(
            f"status.eq.pending,status.eq.in_progress"
        ).order("created_at", desc=False).execute()
        
        # Filter for exams not assigned or assigned to current doctor
        # and also filter out exams where the current doctor has already started a report
        pending_exams = []
        for exam in exams_response.data:
            if exam["assigned_doctor_id"] is None or exam["assigned_doctor_id"] == user_id:
                # Check if current doctor has already started a report for this exam
                report_exists_response = supabase.table("reports").select("id").eq("exam_id", exam["id"]).eq("doctor_id", user_id).execute()
                if not report_exists_response.data or exam["assigned_doctor_id"] == user_id: # Allow if already assigned to them
                    pending_exams.append(exam)

    except Exception as e:
        st.error(f"Erro ao carregar fila de exames: {e}")
        pending_exams = []

    if not pending_exams:
        st.info("🎉 Nenhum exame pendente no momento!")
        return
    
    # Lista de exames
    for exam in pending_exams:
        created_date = datetime.fromisoformat(exam["created_at"])
        age_hours = (datetime.now() - created_date).total_seconds() / 3600
        
        # Destacar urgentes
        if age_hours > 48:
            border_color = "red"
            urgency = "🔴 URGENTE"
        elif age_hours > 24:
            border_color = "orange"
            urgency = "🟡 Atenção"
        else:
            border_color = "green"
            urgency = "🟢 Normal"
        
        with st.container(border=True):
            col1, col2, col3 = st.columns([3, 1, 1])
            
            with col1:
                st.write(f"### {exam["patient_name"]} | {exam["exam_type"]}")
                st.write(f"**Criado há:** {format_time_ago(created_date)} | {urgency}")
                st.write(f"**Descrição:** {exam["clinical_description"]}")
            
            with col2:
                st.metric("Imagens", exam["image_count"])
                st.write(f"{exam["total_size_mb"]} MB")
            
            with col3:
                if st.button("📝 Laudar", key=f"start_{exam["id"]}", 
                            use_container_width=True):
                    st.session_state.current_exam = exam["id"]
                    
                    # Atualizar status e atribuir médico
                    if exam["status"] == "pending":
                        supabase.table("exams").update({
                            "status": "in_progress",
                            "assigned_doctor_id": user_id,
                            "assigned_at": datetime.now().isoformat()
                        }).eq("id", exam["id"]).execute()
                        
                        log_audit(supabase, "START_REPORT", user_id, exam["id"])
                    
                    st.rerun()
    
    # Editor de Laudo (se exame selecionado)
    if "current_exam" in st.session_state:
        show_report_editor(supabase)

def show_my_reports(supabase: Client):
    st.subheader("📄 Meus Laudos")
    user_id = st.session_state.user.id

    try:
        reports_response = supabase.table("reports").select(
            "*, exams(patient_name, exam_type, created_at)"
        ).eq("doctor_id", user_id).order("updated_at", desc=True).execute()
        my_reports = reports_response.data
    except Exception as e:
        st.error(f"Erro ao carregar meus laudos: {e}")
        my_reports = []

    if not my_reports:
        st.info("Você ainda não laudou nenhum exame.")
        return

    for report in my_reports:
        exam = report["exams"]
        with st.expander(
            f"**{exam["patient_name"]}** | {exam["exam_type"]} | "
            f"Status: {format_status(report["status"])} | "
            f"Última atualização: {datetime.fromisoformat(report["updated_at"]).strftime("%d/%m/%Y %H:%M")}"
        ):
            st.write(f"**ID do Laudo:** `{report["id"]}`")
            st.write(f"**Exame:** {exam["patient_name"]} ({exam["exam_type"]})")
            st.write(f"**Criado em:** {datetime.fromisoformat(exam["created_at"]).strftime("%d/%m/%Y %H:%M")}")
            st.write(f"**Versão:** {report["version"]}")
            st.write("### Texto do Laudo")
            st.markdown(report["report_text"])

            col1, col2 = st.columns(2)
            with col1:
                if st.button("✏️ Editar Laudo", key=f"edit_report_{report["id"]}"):
                    st.session_state.current_exam = report["exam_id"]
                    st.session_state.current_report_id = report["id"]
                    st.rerun()
            with col2:
                if st.button("⬇️ Download PDF", key=f"download_report_{report["id"]}"):
                    try:
                        from utils.pdf_generator import generate_report_pdf
                        
                        # Buscar dados do médico
                        doctor_response = supabase.table("profiles").select("*").eq("id", user_id).single().execute()
                        doctor_data = doctor_response.data
                        
                        # Gerar PDF
                        pdf_data = generate_report_pdf(exam, report, doctor_data)
                        
                        # Download
                        st.download_button(
                            label="📄 Baixar PDF",
                            data=pdf_data,
                            file_name=f"laudo_{exam['patient_name'].replace(' ', '_')}_{datetime.now().strftime('%Y%m%d')}.pdf",
                            mime="application/pdf",
                            use_container_width=True
                        )
                        
                        log_audit(supabase, "DOWNLOAD_REPORT_PDF", user_id, report["exam_id"])
                        
                    except Exception as e:
                        st.error(f"Erro ao gerar PDF: {e}")
                        log_audit(supabase, "DOWNLOAD_PDF_FAILED", user_id, report["exam_id"], details={"error": str(e)})
