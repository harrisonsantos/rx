"""
Dashboard do radiologista - funcionalidades para criação e gestão de exames
"""

import streamlit as st
from supabase import Client
from datetime import datetime, timedelta
import uuid
from utils.audit_logger import log_audit
from utils.image_processing import compress_image
from utils.data_utils import mask_cpf, format_status, calculate_turnaround, format_time_ago

def get_radiologist_stats(supabase: Client, user_id: str):
    # Implementar busca de estatísticas do radiologista
    # Ex: total de exames, pendentes, concluídos, storage usado
    try:
        exams_response = supabase.table('exams').select('status, total_size_mb').eq('radiologist_id', user_id).execute()
        exams_data = exams_response.data

        total = len(exams_data)
        pending = sum(1 for e in exams_data if e['status'] == 'pending')
        completed = sum(1 for e in exams_data if e['status'] == 'completed')
        storage_mb = sum(e['total_size_mb'] for e in exams_data if e['total_size_mb'] is not None)

        return {
            'total': total,
            'pending': pending,
            'completed': completed,
            'storage_mb': storage_mb
        }
    except Exception as e:
        st.error(f"Erro ao carregar estatísticas do radiologista: {e}")
        return {'total': 0, 'pending': 0, 'completed': 0, 'storage_mb': 0}

def check_storage_availability(supabase: Client):
    # Implementar verificação de espaço de storage no Supabase
    # Retornar percentual usado e limite
    try:
        # Supondo que temos uma tabela 'storage_metrics' ou podemos calcular on-the-fly
        # Para simplificar, vamos simular um limite e uso
        # Em um sistema real, isso viria de uma query ao Supabase ou de uma tabela de métricas
        total_used_mb_response = supabase.table('exams').select('total_size_mb').execute()
        total_used_mb = sum(e['total_size_mb'] for e in total_used_mb_response.data if e['total_size_mb'] is not None)
        
        supabase_limit_mb = 1024 # 1GB free tier
        percentage_used = (total_used_mb / supabase_limit_mb) * 100

        return {
            'used_mb': total_used_mb,
            'limit_mb': supabase_limit_mb,
            'percentage': percentage_used
        }
    except Exception as e:
        st.error(f"Erro ao verificar disponibilidade de storage: {e}")
        return {'used_mb': 0, 'limit_mb': 1024, 'percentage': 0}

def show_new_exam_form(supabase: Client):
    st.subheader("📤 Novo Exame")
    
    with st.form("new_exam_form"):
        col1, col2 = st.columns(2)
        
        with col1:
            patient_name = st.text_input("Nome do Paciente*")
            patient_cpf = st.text_input("CPF do Paciente*", max_chars=11)
            exam_type = st.selectbox("Tipo de Exame*", [
                "Raio-X",
                "Tomografia",
                "Ressonância Magnética",
                "Ultrassom",
                "Mamografia",
                "Outro"
            ])
        
        with col2:
            clinical_description = st.text_area(
                "Descrição Clínica*",
                height=100,
                help="Descreva os sintomas e histórico relevante"
            )
            clinical_justification = st.text_area(
                "Justificativa Clínica (LGPD)*",
                height=100,
                help="Finalidade do exame conforme Art. 6º da LGPD"
            )
        
        st.divider()
        
        # Upload de imagens
        st.write("### 📸 Upload de Imagens")
        uploaded_files = st.file_uploader(
            "Selecione as imagens do exame",
            type=['jpg', 'jpeg', 'png', 'dcm'],
            accept_multiple_files=True,
            help="Máximo 10MB por arquivo. Serão comprimidas automaticamente."
        )
        
        if uploaded_files:
            st.info(f"✓ {len(uploaded_files)} arquivo(s) selecionado(s)")
            
            # Preview das imagens
            # cols = st.columns(min(len(uploaded_files), 4))
            # for idx, file in enumerate(uploaded_files[:4]):
            #     with cols[idx]:
            #         st.image(file, use_container_width=True)
            
            # if len(uploaded_files) > 4:
            #     st.caption(f"+ {len(uploaded_files) - 4} imagens adicionais")
        
        # Checkbox de consentimento
        st.divider()
        consent = st.checkbox(
            "Confirmo que o paciente autorizou o compartilhamento dessas imagens "
            "para fins de diagnóstico médico (LGPD Art. 11)"
        )
        
        submitted = st.form_submit_button("📤 Enviar Exame", use_container_width=True)
        
        if submitted:
            if not all([patient_name, patient_cpf, clinical_description, 
                       clinical_justification, uploaded_files, consent]):
                st.error("⚠️ Preencha todos os campos obrigatórios")
                return
            
            if not validate_cpf(patient_cpf):
                st.error("⚠️ CPF inválido")
                return
            
            # Verificar espaço disponível
            storage_info = check_storage_availability(supabase)
            if storage_info['percentage'] > 95:
                st.error("⚠️ Storage cheio! Aguarde a reciclagem automática.")
                return
            
            try:
                with st.spinner("Processando e enviando imagens..."):
                    # Criar registro no banco
                    exam_id = str(uuid.uuid4())
                    
                    exam_data = {
                        'id': exam_id,
                        'radiologist_id': st.session_state.user.id,
                        'patient_name': patient_name,
                        'patient_cpf': patient_cpf,
                        'exam_type': exam_type,
                        'clinical_description': clinical_description,
                        'clinical_justification': clinical_justification,
                        'status': 'pending',
                        'image_count': len(uploaded_files),
                        'created_at': datetime.now().isoformat()
                    }
                    
                    # Inserir no Supabase
                    supabase.table('exams').insert(exam_data).execute()
                    
                    # Upload das imagens com compressão
                    total_size = 0
                    progress_bar = st.progress(0)
                    
                    for idx, file in enumerate(uploaded_files):
                        # Comprimir imagem
                        compressed_file_data = compress_image(file, quality=60, max_size_kb=200)
                        
                        # Upload para Supabase Storage
                        storage_path = f"{st.session_state.user.id}/{exam_id}/{file.name}"
                        
                        supabase.storage.from_('exam-images').upload(
                            storage_path,
                            compressed_file_data,
                            file_options={"content-type": file.type}
                        )
                        
                        total_size += len(compressed_file_data) / (1024 * 1024)  # MB
                        progress_bar.progress((idx + 1) / len(uploaded_files))
                    
                    # Atualizar registro com informações de storage
                    supabase.table('exams').update({
                        'storage_path': f"{st.session_state.user.id}/{exam_id}",
                        'total_size_mb': round(total_size, 2),
                        'images_uploaded_at': datetime.now().isoformat()
                    }).eq('id', exam_id).execute()
                    
                    # Log de auditoria
                    log_audit(supabase, 'UPLOAD_EXAM', st.session_state.user.id, exam_id, {
                        'image_count': len(uploaded_files),
                        'total_size_mb': round(total_size, 2)
                    })
                    
                    st.success(f"✅ Exame enviado com sucesso! ID: {exam_id}")
                    st.balloons()
                    
            except Exception as e:
                st.error(f"❌ Erro ao enviar exame: {str(e)}")
                log_audit(supabase, 'UPLOAD_EXAM_FAILED', st.session_state.user.id, None, {
                    'error': str(e)
                })

def show_exam_list(supabase: Client):
    st.subheader("📋 Meus Exames")
    
    # Filtros
    col1, col2, col3 = st.columns(3)
    
    with col1:
        status_filter = st.selectbox("Status", [
            "Todos", "Pendente", "Em Análise", "Concluído"
        ])
    
    with col2:
        date_range = st.date_input(
            "Período",
            value=(datetime.now() - timedelta(days=30), datetime.now())
        )
    
    with col3:
        search = st.text_input("🔍 Buscar paciente/CPF")
    
    # Buscar exames
    query = supabase.table('exams').select(
        '*, reports(*), profiles!exams_assigned_doctor_id_fkey(full_name)'
    ).eq('radiologist_id', st.session_state.user.id)
    
    if status_filter != "Todos":
        status_map = {
            "Pendente": "pending",
            "Em Análise": "in_progress",
            "Concluído": "completed"
        }
        query = query.eq('status', status_map[status_filter])
    
    if len(date_range) == 2:
        query = query.gte('created_at', date_range[0].isoformat())
        query = query.lte('created_at', date_range[1].isoformat())
    
    exams = query.order('created_at', desc=True).execute()
    
    if not exams.data:
        st.info("Nenhum exame encontrado")
        return
    
    # Filtro de busca local
    if search:
        exams.data = [e for e in exams.data if 
                     search.lower() in e['patient_name'].lower() or
                     search in e['patient_cpf']]
    
    # Exibir tabela
    for exam in exams.data:
        with st.expander(
            f"**{exam['patient_name']}** | {exam['exam_type']} | "
            f"{format_status(exam['status'])} | "
            f"{datetime.fromisoformat(exam['created_at']).strftime('%d/%m/%Y %H:%M')}"
        ):
            col1, col2 = st.columns([2, 1])
            
            with col1:
                st.write(f"**ID:** `{exam['id']}`")
                st.write(f"**CPF:** {mask_cpf(exam['patient_cpf'])}")
                st.write(f"**Descrição:** {exam['clinical_description']}")
                st.write(f"**Imagens:** {exam['image_count']} ({exam['total_size_mb']} MB)")
                
                if exam['assigned_doctor_id']:
                    doctor_name = exam['profiles']['full_name']
                    st.write(f"**Médico:** {doctor_name}")
                
                if exam['reports']:
                    report = exam['reports'][0]
                    turnaround = calculate_turnaround(exam, report)
                    st.write(f"**Tempo de laudagem:** {turnaround}")
            
            with col2:
                # Ações
                if exam['status'] == 'completed':
                    if st.button("📄 Ver Laudo", key=f"view_{exam['id']}"):
                        # show_report_modal(exam['id']) # Implementar modal
                        st.info("Funcionalidade de visualização de laudo em desenvolvimento.")
                    
                    if st.button("⬇️ Download", key=f"dl_{exam['id']}"):
                        try:
                            # Buscar o laudo do exame
                            report_response = supabase.table("reports").select("*").eq("exam_id", exam['id']).eq("status", "completed").single().execute()
                            report = report_response.data
                            
                            # Buscar dados do médico que fez o laudo
                            doctor_response = supabase.table("profiles").select("*").eq("id", report['doctor_id']).single().execute()
                            doctor_data = doctor_response.data
                            
                            from utils.pdf_generator import generate_report_pdf
                            
                            # Gerar PDF
                            pdf_data = generate_report_pdf(exam, report, doctor_data)
                            
                            # Download
                            st.download_button(
                                label="📄 Baixar Laudo PDF",
                                data=pdf_data,
                                file_name=f"laudo_{exam['patient_name'].replace(' ', '_')}_{datetime.now().strftime('%Y%m%d')}.pdf",
                                mime="application/pdf",
                                use_container_width=True
                            )
                            
                            log_audit(supabase, "DOWNLOAD_REPORT_PDF", st.session_state.user.id, exam['id'])
                            
                        except Exception as e:
                            st.error(f"Erro ao gerar PDF: {e}")
                            log_audit(supabase, "DOWNLOAD_PDF_FAILED", st.session_state.user.id, exam['id'], details={"error": str(e)})

def show_archived_exams(supabase: Client):
    """Exibe exames arquivados com opções de recuperação"""
    st.subheader("🗄️ Exames Arquivados")
    
    try:
        # Buscar exames arquivados
        archived_response = supabase.table("exams").select(
            "*, reports(*), profiles!exams_assigned_doctor_id_fkey(full_name)"
        ).eq("status", "archived").order("archived_at", desc=True).execute()
        
        if not archived_response.data:
            st.info("Nenhum exame arquivado encontrado.")
            return
        
        st.write(f"**{len(archived_response.data)} exames arquivados**")
        
        # Filtros
        col1, col2 = st.columns(2)
        
        with col1:
            date_filter = st.date_input(
                "Filtrar por data de arquivamento",
                value=(datetime.now() - timedelta(days=90), datetime.now())
            )
        
        with col2:
            search_filter = st.text_input("🔍 Buscar paciente/CPF")
        
        # Aplicar filtros
        filtered_exams = archived_response.data.copy()
        
        if len(date_filter) == 2:
            start_date = date_filter[0].isoformat()
            end_date = date_filter[1].isoformat()
            filtered_exams = [e for e in filtered_exams if start_date <= e['archived_at'] <= end_date]
        
        if search_filter:
            filtered_exams = [e for e in filtered_exams if 
                            search_filter.lower() in e['patient_name'].lower() or
                            search_filter in e['patient_cpf']]
        
        # Exibir exames arquivados
        for exam in filtered_exams:
            archived_date = datetime.fromisoformat(exam['archived_at'])
            
            with st.expander(
                f"**{exam['patient_name']}** | {exam['exam_type']} | "
                f"Arquivado em {archived_date.strftime('%d/%m/%Y %H:%M')}"
            ):
                col1, col2 = st.columns([2, 1])
                
                with col1:
                    st.write(f"**ID:** `{exam['id']}`")
                    st.write(f"**CPF:** {mask_cpf(exam['patient_cpf'])}")
                    st.write(f"**Descrição:** {exam['clinical_description']}")
                    st.write(f"**Imagens:** {exam['image_count']} ({exam['total_size_mb']} MB)")
                    st.write(f"**Criado em:** {datetime.fromisoformat(exam['created_at']).strftime('%d/%m/%Y %H:%M')}")
                    
                    if exam['assigned_doctor_id']:
                        doctor_name = exam['profiles']['full_name']
                        st.write(f"**Médico:** {doctor_name}")
                    
                    if exam['reports']:
                        report = exam['reports'][0]
                        turnaround = calculate_turnaround(exam, report)
                        st.write(f"**Tempo de laudagem:** {turnaround}")
                        st.write(f"**Laudo concluído em:** {datetime.fromisoformat(report['report_completed_at']).strftime('%d/%m/%Y %H:%M')}")
                
                with col2:
                    # Ações
                    if st.button("📄 Ver Laudo", key=f"view_archived_{exam['id']}"):
                        show_archived_report_modal(exam)
                    
                    if st.button("⬇️ Download", key=f"dl_archived_{exam['id']}"):
                        download_archived_report(supabase, exam)
                    
                    if st.button("🔄 Restaurar", key=f"restore_{exam['id']}"):
                        restore_archived_exam(supabase, exam['id'])
                    
                    if st.button("🗑️ Excluir Permanentemente", key=f"delete_archived_{exam['id']}"):
                        permanently_delete_exam(supabase, exam['id'])
        
        # Estatísticas
        st.write("---")
        st.write("#### 📊 Estatísticas de Arquivos")
        
        col1, col2, col3 = st.columns(3)
        
        with col1:
            total_archived = len(archived_response.data)
            st.metric("Total Arquivados", total_archived)
        
        with col2:
            total_size = sum(e['total_size_mb'] for e in archived_response.data if e['total_size_mb'])
            st.metric("Tamanho Total", f"{total_size:.2f} MB")
        
        with col3:
            oldest_archived = min(archived_response.data, key=lambda x: x['archived_at'])
            days_old = (datetime.now() - datetime.fromisoformat(oldest_archived['archived_at'])).days
            st.metric("Mais Antigo", f"{days_old} dias")
    
    except Exception as e:
        st.error(f"Erro ao carregar exames arquivados: {e}")

def show_archived_report_modal(exam: dict):
    """Exibe modal com laudo arquivado"""
    if exam['reports']:
        report = exam['reports'][0]
        
        st.write("### 📄 Laudo Arquivado")
        st.write(f"**Paciente:** {exam['patient_name']}")
        st.write(f"**Exame:** {exam['exam_type']}")
        st.write(f"**Data do Laudo:** {datetime.fromisoformat(report['report_completed_at']).strftime('%d/%m/%Y %H:%M')}")
        st.write("---")
        st.markdown(report['report_text'])
    else:
        st.warning("Nenhum laudo encontrado para este exame.")

def download_archived_report(supabase: Client, exam: dict):
    """Download de laudo arquivado"""
    try:
        if exam['reports']:
            report = exam['reports'][0]
            
            # Buscar dados do médico
            doctor_response = supabase.table("profiles").select("*").eq("id", report['doctor_id']).single().execute()
            doctor_data = doctor_response.data
            
            from utils.pdf_generator import generate_report_pdf
            
            # Gerar PDF
            pdf_data = generate_report_pdf(exam, report, doctor_data)
            
            # Download
            st.download_button(
                label="📄 Baixar Laudo Arquivado",
                data=pdf_data,
                file_name=f"laudo_arquivado_{exam['patient_name'].replace(' ', '_')}_{datetime.now().strftime('%Y%m%d')}.pdf",
                mime="application/pdf",
                use_container_width=True
            )
            
            log_audit(supabase, "DOWNLOAD_ARCHIVED_REPORT", st.session_state.user.id, exam['id'])
        else:
            st.warning("Nenhum laudo encontrado para download.")
    
    except Exception as e:
        st.error(f"Erro ao gerar PDF: {e}")
        log_audit(supabase, "DOWNLOAD_ARCHIVED_PDF_FAILED", st.session_state.user.id, exam['id'], details={"error": str(e)})

def restore_archived_exam(supabase: Client, exam_id: str):
    """Restaura um exame arquivado"""
    try:
        # Atualizar status para completed
        supabase.table("exams").update({
            "status": "completed",
            "archived_at": None,
            "last_modified_at": datetime.now().isoformat()
        }).eq("id", exam_id).execute()
        
        log_audit(supabase, "RESTORE_ARCHIVED_EXAM", st.session_state.user.id, exam_id)
        st.success("✅ Exame restaurado com sucesso!")
        st.rerun()
    
    except Exception as e:
        st.error(f"Erro ao restaurar exame: {e}")
        log_audit(supabase, "RESTORE_ARCHIVED_EXAM_FAILED", st.session_state.user.id, exam_id, details={"error": str(e)})

def permanently_delete_exam(supabase: Client, exam_id: str):
    """Exclui permanentemente um exame arquivado"""
    try:
        # Confirmar exclusão
        if st.session_state.get('confirm_permanent_delete') == exam_id:
            # Excluir exame (cascade delete dos reports)
            supabase.table("exams").delete().eq("id", exam_id).execute()
            
            log_audit(supabase, "PERMANENTLY_DELETE_EXAM", st.session_state.user.id, exam_id)
            st.success("✅ Exame excluído permanentemente!")
            st.rerun()
        else:
            st.session_state.confirm_permanent_delete = exam_id
            st.warning("⚠️ Esta ação é irreversível! Clique novamente para confirmar.")
            st.rerun()
    
    except Exception as e:
        st.error(f"Erro ao excluir exame: {e}")
        log_audit(supabase, "PERMANENTLY_DELETE_EXAM_FAILED", st.session_state.user.id, exam_id, details={"error": str(e)})

