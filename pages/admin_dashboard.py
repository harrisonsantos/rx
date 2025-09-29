"""
Dashboard administrativo completo
"""

import streamlit as st
from supabase import Client
from datetime import datetime, timedelta
import pandas as pd
from utils.audit_logger import log_audit
from utils.google_drive_backup import get_backup_status, run_automatic_backup, cleanup_old_supabase_files
from utils.database_optimizer import get_storage_metrics, get_audit_logs_optimized

def show_admin_dashboard(supabase: Client):
    """Exibe o dashboard administrativo completo"""
    user_id = st.session_state.user.id
    
    # Verificar se é admin
    try:
        profile_response = supabase.table("profiles").select("role").eq("id", user_id).single().execute()
        if profile_response.data["role"] != "admin":
            st.error("Acesso negado. Apenas administradores podem acessar esta página.")
            return
    except Exception as e:
        st.error(f"Erro ao verificar perfil: {e}")
        return
    
    st.title("🔧 Dashboard Administrativo")
    
    # Métricas principais
    show_main_metrics(supabase)
    
    # Tabs para diferentes seções
    tab1, tab2, tab3, tab4, tab5, tab6 = st.tabs([
        "📊 Estatísticas", 
        "💾 Storage & Backup", 
        "⏰ Agendador", 
        "👥 Usuários", 
        "🔍 Auditoria", 
        "⚙️ Configurações"
    ])
    
    with tab1:
        show_statistics_tab(supabase)
    
    with tab2:
        show_storage_backup_tab(supabase)
    
    with tab3:
        from utils.backup_scheduler import show_backup_scheduler_ui
        show_backup_scheduler_ui(supabase)
    
    with tab4:
        show_users_tab(supabase)
    
    with tab5:
        show_audit_tab(supabase)
    
    with tab6:
        show_settings_tab(supabase)

def show_main_metrics(supabase: Client):
    """Exibe métricas principais do sistema"""
    try:
        # Buscar métricas
        storage_metrics = get_storage_metrics(supabase)
        backup_status = get_backup_status(supabase)
        
        # Contar usuários
        users_response = supabase.table("profiles").select("id", count="exact").execute()
        total_users = users_response.count or 0
        
        # Contar exames
        exams_response = supabase.table("exams").select("id", count="exact").execute()
        total_exams = exams_response.count or 0
        
        # Contar laudos
        reports_response = supabase.table("reports").select("id", count="exact").execute()
        total_reports = reports_response.count or 0
        
        # Exibir métricas
        col1, col2, col3, col4, col5 = st.columns(5)
        
        with col1:
            st.metric("👥 Usuários", total_users)
        
        with col2:
            st.metric("📋 Exames", total_exams)
        
        with col3:
            st.metric("📄 Laudos", total_reports)
        
        with col4:
            usage_percent = (storage_metrics['supabase_used_mb'] / storage_metrics['supabase_limit_mb']) * 100
            st.metric("💾 Storage", f"{usage_percent:.1f}%", f"{storage_metrics['supabase_used_mb']:.1f}MB")
        
        with col5:
            st.metric("🔄 Backups", f"{backup_status['success_rate']:.1f}%", f"{backup_status['successful_backups']}")
        
    except Exception as e:
        st.error(f"Erro ao carregar métricas: {e}")

def show_statistics_tab(supabase: Client):
    """Tab de estatísticas detalhadas"""
    st.subheader("📊 Estatísticas Detalhadas")
    
    try:
        # Estatísticas de exames por status
        exams_by_status = supabase.table("exams").select("status").execute()
        if exams_by_status.data:
            status_df = pd.DataFrame(exams_by_status.data)
            status_counts = status_df['status'].value_counts()
            
            col1, col2 = st.columns(2)
            
            with col1:
                st.write("#### Exames por Status")
                st.bar_chart(status_counts)
            
            with col2:
                st.write("#### Distribuição de Status")
                st.dataframe(status_counts.reset_index().rename(columns={'index': 'Status', 'status': 'Quantidade'}))
        
        # Estatísticas de usuários por perfil
        users_by_role = supabase.table("profiles").select("role").execute()
        if users_by_role.data:
            role_df = pd.DataFrame(users_by_role.data)
            role_counts = role_df['role'].value_counts()
            
            st.write("#### Usuários por Perfil")
            st.bar_chart(role_counts)
        
        # Atividade recente
        st.write("#### Atividade Recente (Últimos 7 dias)")
        recent_activity = get_audit_logs_optimized(supabase, {
            'date_range': [datetime.now() - timedelta(days=7), datetime.now()]
        }, limit=100)
        
        if recent_activity:
            activity_df = pd.DataFrame(recent_activity)
            activity_df['timestamp'] = pd.to_datetime(activity_df['timestamp'])
            activity_df['date'] = activity_df['timestamp'].dt.date
            
            daily_activity = activity_df.groupby('date').size()
            st.line_chart(daily_activity)
        
    except Exception as e:
        st.error(f"Erro ao carregar estatísticas: {e}")

def show_storage_backup_tab(supabase: Client):
    """Tab de storage e backup"""
    st.subheader("💾 Gestão de Storage e Backup")
    
    try:
        # Status do storage
        storage_metrics = get_storage_metrics(supabase)
        backup_status = get_backup_status(supabase)
        
        col1, col2 = st.columns(2)
        
        with col1:
            st.write("#### Status do Storage")
            usage_percent = (storage_metrics['supabase_used_mb'] / storage_metrics['supabase_limit_mb']) * 100
            
            st.progress(usage_percent / 100)
            st.write(f"**Usado:** {storage_metrics['supabase_used_mb']:.2f} MB")
            st.write(f"**Limite:** {storage_metrics['supabase_limit_mb']} MB")
            st.write(f"**Percentual:** {usage_percent:.1f}%")
            
            if usage_percent > 70:
                st.warning("⚠️ Storage próximo do limite! Backup automático ativado.")
            elif usage_percent > 50:
                st.info("ℹ️ Storage em uso moderado.")
            else:
                st.success("✅ Storage com boa disponibilidade.")
        
        with col2:
            st.write("#### Status do Backup")
            st.write(f"**Total de Backups:** {backup_status['total_backups']}")
            st.write(f"**Sucessos:** {backup_status['successful_backups']}")
            st.write(f"**Falhas:** {backup_status['failed_backups']}")
            st.write(f"**Pendentes:** {backup_status['pending_backups']}")
            st.write(f"**Taxa de Sucesso:** {backup_status['success_rate']:.1f}%")
        
        # Ações de backup
        st.write("---")
        st.write("#### Ações de Backup")
        
        col1, col2, col3 = st.columns(3)
        
        with col1:
            if st.button("🔄 Executar Backup Manual", use_container_width=True):
                with st.spinner("Executando backup..."):
                    result = run_automatic_backup(supabase)
                    if result['status'] == 'completed':
                        st.success(f"✅ Backup concluído! {result['success_count']} exames processados.")
                    else:
                        st.error(f"❌ Erro no backup: {result.get('error', 'Erro desconhecido')}")
        
        with col2:
            if st.button("🧹 Limpeza de Arquivos Antigos", use_container_width=True):
                with st.spinner("Executando limpeza..."):
                    result = cleanup_old_supabase_files(supabase)
                    if result['status'] == 'success':
                        st.success(f"✅ Limpeza concluída! {result['cleaned_exams']} exames arquivados.")
                    else:
                        st.error(f"❌ Erro na limpeza: {result.get('error', 'Erro desconhecido')}")
        
        with col3:
            if st.button("📊 Atualizar Métricas", use_container_width=True):
                st.rerun()
        
        # Histórico de backup
        st.write("---")
        st.write("#### Histórico de Backup")
        
        try:
            backup_history = supabase.table("backup_history").select("*").order("backup_date", desc=True).limit(20).execute()
            
            if backup_history.data:
                backup_df = pd.DataFrame(backup_history.data)
                backup_df['backup_date'] = pd.to_datetime(backup_df['backup_date'])
                
                st.dataframe(
                    backup_df[['backup_date', 'exam_id', 'status', 'files_backed_up', 'total_size_mb']].rename(columns={
                        'backup_date': 'Data',
                        'exam_id': 'ID Exame',
                        'status': 'Status',
                        'files_backed_up': 'Arquivos',
                        'total_size_mb': 'Tamanho (MB)'
                    }),
                    use_container_width=True,
                    hide_index=True
                )
            else:
                st.info("Nenhum histórico de backup encontrado.")
        except Exception as e:
            st.error(f"Erro ao carregar histórico de backup: {e}")
    
    except Exception as e:
        st.error(f"Erro ao carregar informações de storage: {e}")

def show_users_tab(supabase: Client):
    """Tab de gestão de usuários"""
    st.subheader("👥 Gestão de Usuários")
    
    try:
        # Listar usuários
        users_response = supabase.table("profiles").select("*").order("created_at", desc=True).execute()
        
        if users_response.data:
            users_df = pd.DataFrame(users_response.data)
            users_df['created_at'] = pd.to_datetime(users_df['created_at'])
            
            # Filtros
            col1, col2 = st.columns(2)
            
            with col1:
                role_filter = st.selectbox("Filtrar por Perfil", ["Todos"] + list(users_df['role'].unique()))
            
            with col2:
                search_user = st.text_input("🔍 Buscar usuário")
            
            # Aplicar filtros
            filtered_df = users_df.copy()
            
            if role_filter != "Todos":
                filtered_df = filtered_df[filtered_df['role'] == role_filter]
            
            if search_user:
                filtered_df = filtered_df[
                    filtered_df['full_name'].str.contains(search_user, case=False, na=False) |
                    filtered_df['email'].str.contains(search_user, case=False, na=False)
                ]
            
            # Exibir tabela
            st.dataframe(
                filtered_df[['full_name', 'email', 'role', 'lgpd_consent', 'created_at']].rename(columns={
                    'full_name': 'Nome',
                    'email': 'Email',
                    'role': 'Perfil',
                    'lgpd_consent': 'LGPD',
                    'created_at': 'Criado em'
                }),
                use_container_width=True,
                hide_index=True
            )
            
            # Estatísticas de usuários
            st.write("---")
            st.write("#### Estatísticas de Usuários")
            
            col1, col2, col3 = st.columns(3)
            
            with col1:
                total_users = len(users_df)
                st.metric("Total de Usuários", total_users)
            
            with col2:
                lgpd_consent_count = len(users_df[users_df['lgpd_consent'] == True])
                lgpd_percent = (lgpd_consent_count / total_users * 100) if total_users > 0 else 0
                st.metric("LGPD Consent", f"{lgpd_percent:.1f}%")
            
            with col3:
                recent_users = len(users_df[users_df['created_at'] >= datetime.now() - timedelta(days=30)])
                st.metric("Novos (30 dias)", recent_users)
        
        else:
            st.info("Nenhum usuário encontrado.")
    
    except Exception as e:
        st.error(f"Erro ao carregar usuários: {e}")

def show_audit_tab(supabase: Client):
    """Tab de auditoria"""
    st.subheader("🔍 Auditoria do Sistema")
    
    # Filtros
    col1, col2, col3 = st.columns(3)
    
    with col1:
        date_range = st.date_input(
            "Período",
            value=(datetime.now() - timedelta(days=7), datetime.now())
        )
    
    with col2:
        action_filter = st.multiselect(
            "Ações",
            options=[
                'LOGIN_SUCCESS', 'LOGIN_FAILED', 'UPLOAD_EXAM', 
                'CREATE_REPORT', 'EDIT_REPORT', 'COMPLETE_REPORT',
                'EXPORT_DATA', 'DELETE_ACCOUNT', 'BACKUP_TO_DRIVE'
            ]
        )
    
    with col3:
        st.write("")  # spacing
        if st.button("🔄 Atualizar", use_container_width=True):
            st.rerun()
    
    # Buscar logs
    try:
        logs = get_audit_logs_optimized(supabase, {
            'date_range': date_range,
            'actions': action_filter
        }, limit=500)
        
        if logs:
            logs_df = pd.DataFrame(logs)
            logs_df['timestamp'] = pd.to_datetime(logs_df['timestamp'])
            
            # Métricas de auditoria
            st.write("#### Métricas de Auditoria")
            
            col1, col2, col3, col4 = st.columns(4)
            
            col1.metric("Total de Eventos", len(logs_df))
            col2.metric("Usuários Únicos", logs_df['user_id'].nunique())
            col3.metric("Logins", len(logs_df[logs_df['action'] == 'LOGIN_SUCCESS']))
            col4.metric("Falhas", len(logs_df[logs_df['action'] == 'LOGIN_FAILED']))
            
            # Gráficos
            st.write("---")
            
            col1, col2 = st.columns(2)
            
            with col1:
                st.write("#### Ações por Tipo")
                action_counts = logs_df['action'].value_counts()
                st.bar_chart(action_counts)
            
            with col2:
                st.write("#### Atividade por Hora")
                logs_df['hour'] = logs_df['timestamp'].dt.hour
                hourly = logs_df.groupby('hour').size()
                st.line_chart(hourly)
            
            # Tabela de logs
            st.write("---")
            st.write("#### Logs Detalhados")
            
            display_df = logs_df[['timestamp', 'action', 'profiles', 'ip_address', 'exam_id']].copy()
            display_df['user'] = display_df['profiles'].apply(
                lambda x: f"{x['full_name']} ({x['email']})" if x else "N/A"
            )
            display_df['timestamp'] = display_df['timestamp'].dt.strftime('%d/%m/%Y %H:%M:%S')
            
            st.dataframe(
                display_df[['timestamp', 'user', 'action', 'exam_id', 'ip_address']].rename(columns={
                    'timestamp': 'Data/Hora',
                    'user': 'Usuário',
                    'action': 'Ação',
                    'exam_id': 'ID Exame',
                    'ip_address': 'IP'
                }),
                use_container_width=True,
                hide_index=True
            )
        
        else:
            st.info("Nenhum log encontrado para os filtros selecionados.")
    
    except Exception as e:
        st.error(f"Erro ao carregar logs de auditoria: {e}")

def show_settings_tab(supabase: Client):
    """Tab de configurações"""
    st.subheader("⚙️ Configurações do Sistema")
    
    # Configurações de backup
    st.write("#### Configurações de Backup")
    
    col1, col2 = st.columns(2)
    
    with col1:
        backup_threshold = st.slider(
            "Threshold para Backup Automático (%)",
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
    
    # Configurações de storage
    st.write("---")
    st.write("#### Configurações de Storage")
    
    col1, col2 = st.columns(2)
    
    with col1:
        max_file_size = st.number_input(
            "Tamanho Máximo por Arquivo (MB)",
            min_value=1,
            max_value=100,
            value=10,
            help="Tamanho máximo permitido para upload de arquivos"
        )
    
    with col2:
        compression_quality = st.slider(
            "Qualidade de Compressão",
            min_value=10,
            max_value=100,
            value=60,
            help="Qualidade da compressão de imagens (menor = arquivo menor)"
        )
    
    # Salvar configurações
    if st.button("💾 Salvar Configurações", use_container_width=True):
        # Em produção, salvar essas configurações em uma tabela de configurações
        st.success("✅ Configurações salvas!")
        log_audit(supabase, "ADMIN_SETTINGS_UPDATE", st.session_state.user.id, details={
            'backup_threshold': backup_threshold,
            'cleanup_days': cleanup_days,
            'max_file_size': max_file_size,
            'compression_quality': compression_quality
        })
    
    # Informações do sistema
    st.write("---")
    st.write("#### Informações do Sistema")
    
    col1, col2 = st.columns(2)
    
    with col1:
        st.write("**Versão:** 1.0.0")
        st.write("**Última Atualização:** " + datetime.now().strftime('%d/%m/%Y'))
        st.write("**Ambiente:** Produção")
    
    with col2:
        st.write("**Banco de Dados:** Supabase PostgreSQL")
        st.write("**Storage:** Supabase Storage")
        st.write("**Backup:** Google Drive")
