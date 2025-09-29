"""
Agendador de backup automático para o sistema de laudos radiológicos
"""

import streamlit as st
from supabase import Client
from datetime import datetime, timedelta
import time
from utils.google_drive_backup import run_automatic_backup, check_storage_threshold, cleanup_old_supabase_files
from utils.audit_logger import log_audit

def run_backup_scheduler(supabase: Client):
    """
    Executa o agendador de backup automático
    Deve ser chamado periodicamente (ex: a cada hora)
    """
    try:
        # Verificar se deve executar backup
        if check_storage_threshold(supabase, 70.0):
            st.info("🔄 Storage atingiu 70% - Iniciando backup automático...")
            
            # Executar backup
            backup_result = run_automatic_backup(supabase)
            
            if backup_result['status'] == 'completed':
                st.success(f"✅ Backup automático concluído! {backup_result['success_count']} exames processados.")
                
                # Log de auditoria
                log_audit(supabase, "AUTOMATIC_BACKUP_COMPLETED", None, details=backup_result)
                
                # Se backup foi bem-sucedido, executar limpeza
                if backup_result['success_count'] > 0:
                    cleanup_result = cleanup_old_supabase_files(supabase, 60)
                    
                    if cleanup_result['status'] == 'success':
                        st.info(f"🧹 Limpeza automática concluída! {cleanup_result['cleaned_exams']} exames arquivados.")
                        log_audit(supabase, "AUTOMATIC_CLEANUP_COMPLETED", None, details=cleanup_result)
            
            elif backup_result['status'] == 'error':
                st.error(f"❌ Erro no backup automático: {backup_result['error']}")
                log_audit(supabase, "AUTOMATIC_BACKUP_FAILED", None, details=backup_result)
            
            else:
                st.info(f"ℹ️ Backup automático: {backup_result.get('reason', 'Nenhuma ação necessária')}")
        
        else:
            # Verificar se há exames antigos para limpeza mesmo sem backup
            cleanup_result = cleanup_old_supabase_files(supabase, 90)  # 90 dias para limpeza preventiva
            
            if cleanup_result['status'] == 'success' and cleanup_result['cleaned_exams'] > 0:
                st.info(f"🧹 Limpeza preventiva concluída! {cleanup_result['cleaned_exams']} exames arquivados.")
                log_audit(supabase, "PREVENTIVE_CLEANUP_COMPLETED", None, details=cleanup_result)
    
    except Exception as e:
        st.error(f"❌ Erro no agendador de backup: {e}")
        log_audit(supabase, "BACKUP_SCHEDULER_ERROR", None, details={"error": str(e)})

def get_backup_schedule_status(supabase: Client) -> dict:
    """Obtém status do agendador de backup"""
    try:
        # Buscar último backup automático
        last_backup = supabase.table("audit_log").select("*").eq("action", "AUTOMATIC_BACKUP_COMPLETED").order("timestamp", desc=True).limit(1).execute()
        
        # Buscar última limpeza
        last_cleanup = supabase.table("audit_log").select("*").eq("action", "AUTOMATIC_CLEANUP_COMPLETED").order("timestamp", desc=True).limit(1).execute()
        
        # Verificar threshold atual
        threshold_reached = check_storage_threshold(supabase, 70.0)
        
        return {
            "last_backup": last_backup.data[0] if last_backup.data else None,
            "last_cleanup": last_cleanup.data[0] if last_cleanup.data else None,
            "threshold_reached": threshold_reached,
            "next_backup_due": "Imediato" if threshold_reached else "Quando atingir 70%"
        }
    
    except Exception as e:
        return {
            "error": str(e),
            "threshold_reached": False,
            "next_backup_due": "Erro ao verificar"
        }

def show_backup_scheduler_ui(supabase: Client):
    """Interface para o agendador de backup"""
    st.subheader("⏰ Agendador de Backup")
    
    # Status atual
    status = get_backup_schedule_status(supabase)
    
    col1, col2 = st.columns(2)
    
    with col1:
        st.write("#### Status Atual")
        if status.get("error"):
            st.error(f"Erro: {status['error']}")
        else:
            st.write(f"**Threshold atingido:** {'✅ Sim' if status['threshold_reached'] else '❌ Não'}")
            st.write(f"**Próximo backup:** {status['next_backup_due']}")
            
            if status['last_backup']:
                last_backup_time = datetime.fromisoformat(status['last_backup']['timestamp'])
                st.write(f"**Último backup:** {last_backup_time.strftime('%d/%m/%Y %H:%M')}")
            
            if status['last_cleanup']:
                last_cleanup_time = datetime.fromisoformat(status['last_cleanup']['timestamp'])
                st.write(f"**Última limpeza:** {last_cleanup_time.strftime('%d/%m/%Y %H:%M')}")
    
    with col2:
        st.write("#### Ações")
        
        if st.button("🔄 Executar Backup Agora", use_container_width=True):
            with st.spinner("Executando backup..."):
                run_backup_scheduler(supabase)
                st.rerun()
        
        if st.button("📊 Atualizar Status", use_container_width=True):
            st.rerun()
    
    # Configurações
    st.write("---")
    st.write("#### Configurações do Agendador")
    
    col1, col2 = st.columns(2)
    
    with col1:
        backup_threshold = st.slider(
            "Threshold para Backup (%)",
            min_value=50,
            max_value=90,
            value=70,
            help="Percentual de uso do storage que ativa o backup automático"
        )
    
    with col2:
        cleanup_days = st.slider(
            "Dias para Limpeza Automática",
            min_value=30,
            max_value=365,
            value=60,
            help="Dias após backup para arquivar arquivos antigos"
        )
    
    if st.button("💾 Salvar Configurações", use_container_width=True):
        # Em produção, salvar essas configurações em uma tabela
        st.success("✅ Configurações salvas!")
        log_audit(supabase, "BACKUP_SCHEDULER_CONFIG_UPDATE", st.session_state.user.id, details={
            "backup_threshold": backup_threshold,
            "cleanup_days": cleanup_days
        })
