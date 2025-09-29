"""
Gestão avançada de usuários para administradores
"""

import streamlit as st
from supabase import Client
from datetime import datetime, timedelta
import pandas as pd
from utils.audit_logger import log_audit
from utils.data_utils import mask_cpf

def show_user_management(supabase: Client):
    """Exibe a página de gestão de usuários"""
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
    
    st.title("👥 Gestão de Usuários")
    
    # Tabs para diferentes funcionalidades
    tab1, tab2, tab3, tab4 = st.tabs([
        "📋 Lista de Usuários", 
        "➕ Criar Usuário", 
        "✏️ Editar Usuário", 
        "📊 Relatórios"
    ])
    
    with tab1:
        show_users_list(supabase)
    
    with tab2:
        show_create_user(supabase)
    
    with tab3:
        show_edit_user(supabase)
    
    with tab4:
        show_user_reports(supabase)

def show_users_list(supabase: Client):
    """Lista todos os usuários com filtros e ações"""
    st.subheader("📋 Lista de Usuários")
    
    try:
        # Buscar todos os usuários
        users_response = supabase.table("profiles").select("*").order("created_at", desc=True).execute()
        
        if not users_response.data:
            st.info("Nenhum usuário encontrado.")
            return
        
        users_df = pd.DataFrame(users_response.data)
        users_df['created_at'] = pd.to_datetime(users_df['created_at'])
        
        # Filtros
        col1, col2, col3 = st.columns(3)
        
        with col1:
            role_filter = st.selectbox("Filtrar por Perfil", ["Todos"] + list(users_df['role'].unique()))
        
        with col2:
            lgpd_filter = st.selectbox("Filtrar por LGPD", ["Todos", "Com Consentimento", "Sem Consentimento"])
        
        with col3:
            search_user = st.text_input("🔍 Buscar usuário")
        
        # Aplicar filtros
        filtered_df = users_df.copy()
        
        if role_filter != "Todos":
            filtered_df = filtered_df[filtered_df['role'] == role_filter]
        
        if lgpd_filter == "Com Consentimento":
            filtered_df = filtered_df[filtered_df['lgpd_consent'] == True]
        elif lgpd_filter == "Sem Consentimento":
            filtered_df = filtered_df[filtered_df['lgpd_consent'] == False]
        
        if search_user:
            filtered_df = filtered_df[
                filtered_df['full_name'].str.contains(search_user, case=False, na=False) |
                filtered_df['email'].str.contains(search_user, case=False, na=False)
            ]
        
        # Exibir tabela
        st.write(f"**{len(filtered_df)} usuários encontrados**")
        
        for idx, user in filtered_df.iterrows():
            with st.expander(f"**{user['full_name']}** - {user['role'].replace('_', ' ').title()}"):
                col1, col2, col3 = st.columns([2, 1, 1])
                
                with col1:
                    st.write(f"**Email:** {user['email']}")
                    st.write(f"**CPF:** {mask_cpf(user['cpf'])}")
                    st.write(f"**Criado em:** {user['created_at'].strftime('%d/%m/%Y %H:%M')}")
                    st.write(f"**LGPD:** {'✅ Sim' if user['lgpd_consent'] else '❌ Não'}")
                
                with col2:
                    # Estatísticas do usuário
                    try:
                        exams_count = supabase.table("exams").select("id", count="exact").eq("radiologist_id", user['id']).execute()
                        reports_count = supabase.table("reports").select("id", count="exact").eq("doctor_id", user['id']).execute()
                        
                        st.metric("Exames", exams_count.count or 0)
                        st.metric("Laudos", reports_count.count or 0)
                    except:
                        st.write("Erro ao carregar estatísticas")
                
                with col3:
                    # Ações
                    if st.button("✏️ Editar", key=f"edit_{user['id']}"):
                        st.session_state.edit_user_id = user['id']
                        st.rerun()
                    
                    if st.button("🔒 Resetar Senha", key=f"reset_{user['id']}"):
                        reset_user_password(supabase, user['id'], user['email'])
                    
                    if st.button("🗑️ Excluir", key=f"delete_{user['id']}"):
                        if st.session_state.get('confirm_delete') == user['id']:
                            delete_user(supabase, user['id'])
                        else:
                            st.session_state.confirm_delete = user['id']
                            st.warning("Clique novamente para confirmar a exclusão")
                            st.rerun()
        
        # Estatísticas gerais
        st.write("---")
        st.write("#### 📊 Estatísticas Gerais")
        
        col1, col2, col3, col4 = st.columns(4)
        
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
        
        with col4:
            active_users = len(users_df[users_df['created_at'] >= datetime.now() - timedelta(days=7)])
            st.metric("Ativos (7 dias)", active_users)
    
    except Exception as e:
        st.error(f"Erro ao carregar usuários: {e}")

def show_create_user(supabase: Client):
    """Formulário para criar novo usuário"""
    st.subheader("➕ Criar Novo Usuário")
    
    with st.form("create_user_form"):
        col1, col2 = st.columns(2)
        
        with col1:
            full_name = st.text_input("Nome Completo*")
            email = st.text_input("Email*")
            cpf = st.text_input("CPF*", max_chars=11, help="Apenas números")
        
        with col2:
            password = st.text_input("Senha*", type="password", help="Mínimo 6 caracteres")
            role = st.selectbox("Perfil*", [
                "radiologist",
                "medical_doctor",
                "admin"
            ], format_func=lambda x: {
                "radiologist": "Radiologista",
                "medical_doctor": "Médico Radiologista",
                "admin": "Administrador"
            }[x])
        
        lgpd_consent = st.checkbox("Consentimento LGPD*")
        
        submitted = st.form_submit_button("Criar Usuário", use_container_width=True)
        
        if submitted:
            create_user(supabase, {
                'full_name': full_name,
                'email': email,
                'cpf': cpf,
                'password': password,
                'role': role,
                'lgpd_consent': lgpd_consent
            })

def show_edit_user(supabase: Client):
    """Formulário para editar usuário"""
    st.subheader("✏️ Editar Usuário")
    
    if 'edit_user_id' not in st.session_state:
        st.info("Selecione um usuário na lista para editar.")
        return
    
    try:
        # Buscar dados do usuário
        user_response = supabase.table("profiles").select("*").eq("id", st.session_state.edit_user_id).single().execute()
        user_data = user_response.data
        
        with st.form("edit_user_form"):
            col1, col2 = st.columns(2)
            
            with col1:
                full_name = st.text_input("Nome Completo*", value=user_data['full_name'])
                email = st.text_input("Email*", value=user_data['email'])
                cpf = st.text_input("CPF*", value=user_data['cpf'], max_chars=11)
            
            with col2:
                role = st.selectbox("Perfil*", [
                    "radiologist",
                    "medical_doctor", 
                    "admin"
                ], index=[
                    "radiologist",
                    "medical_doctor",
                    "admin"
                ].index(user_data['role']), format_func=lambda x: {
                    "radiologist": "Radiologista",
                    "medical_doctor": "Médico Radiologista",
                    "admin": "Administrador"
                }[x])
                
                lgpd_consent = st.checkbox("Consentimento LGPD", value=user_data['lgpd_consent'])
            
            col1, col2 = st.columns(2)
            
            with col1:
                submitted = st.form_submit_button("Salvar Alterações", use_container_width=True)
            
            with col2:
                if st.form_submit_button("Cancelar", use_container_width=True):
                    del st.session_state.edit_user_id
                    st.rerun()
            
            if submitted:
                update_user(supabase, st.session_state.edit_user_id, {
                    'full_name': full_name,
                    'email': email,
                    'cpf': cpf,
                    'role': role,
                    'lgpd_consent': lgpd_consent
                })
    
    except Exception as e:
        st.error(f"Erro ao carregar dados do usuário: {e}")

def show_user_reports(supabase: Client):
    """Relatórios de usuários"""
    st.subheader("📊 Relatórios de Usuários")
    
    try:
        # Relatório de atividade por usuário
        st.write("#### Atividade por Usuário (Últimos 30 dias)")
        
        # Buscar logs de auditoria dos últimos 30 dias
        logs_response = supabase.table("audit_log").select(
            "user_id, action, timestamp, profiles(full_name, email)"
        ).gte("timestamp", (datetime.now() - timedelta(days=30)).isoformat()).execute()
        
        if logs_response.data:
            logs_df = pd.DataFrame(logs_response.data)
            logs_df['timestamp'] = pd.to_datetime(logs_df['timestamp'])
            
            # Agrupar por usuário
            user_activity = logs_df.groupby('user_id').agg({
                'action': 'count',
                'profiles': 'first'
            }).rename(columns={'action': 'total_actions'})
            
            user_activity['user_name'] = user_activity['profiles'].apply(
                lambda x: f"{x['full_name']} ({x['email']})" if x else "N/A"
            )
            
            st.dataframe(
                user_activity[['user_name', 'total_actions']].rename(columns={
                    'user_name': 'Usuário',
                    'total_actions': 'Total de Ações'
                }),
                use_container_width=True,
                hide_index=True
            )
        
        # Relatório de conformidade LGPD
        st.write("---")
        st.write("#### Relatório de Conformidade LGPD")
        
        profiles_response = supabase.table("profiles").select("*").execute()
        
        if profiles_response.data:
            profiles_df = pd.DataFrame(profiles_response.data)
            
            lgpd_summary = profiles_df.groupby('role').agg({
                'lgpd_consent': ['count', 'sum']
            }).round(2)
            
            lgpd_summary.columns = ['Total', 'Com_Consentimento']
            lgpd_summary['Percentual'] = (lgpd_summary['Com_Consentimento'] / lgpd_summary['Total'] * 100).round(1)
            
            st.dataframe(lgpd_summary, use_container_width=True)
        
    except Exception as e:
        st.error(f"Erro ao gerar relatórios: {e}")

def create_user(supabase: Client, user_data: dict):
    """Cria um novo usuário"""
    try:
        # Validar dados
        if not all([user_data['full_name'], user_data['email'], user_data['cpf'], user_data['password']]):
            st.error("⚠️ Preencha todos os campos obrigatórios")
            return
        
        if len(user_data['password']) < 6:
            st.error("⚠️ Senha deve ter pelo menos 6 caracteres")
            return
        
        # Criar usuário no Supabase Auth
        auth_response = supabase.auth.sign_up({
            "email": user_data['email'],
            "password": user_data['password'],
            "options": {
                "data": {
                    "full_name": user_data['full_name'],
                    "cpf": user_data['cpf'],
                    "role": user_data['role']
                }
            }
        })
        
        if auth_response.user:
            # Criar perfil na tabela profiles
            profile_data = {
                "id": auth_response.user.id,
                "full_name": user_data['full_name'],
                "cpf": user_data['cpf'],
                "role": user_data['role'],
                "lgpd_consent": user_data['lgpd_consent'],
                "lgpd_consent_date": datetime.now().isoformat()
            }
            
            supabase.table("profiles").insert(profile_data).execute()
            
            # Log de auditoria
            log_audit(supabase, "ADMIN_CREATE_USER", st.session_state.user.id, details={
                "created_user_id": auth_response.user.id,
                "role": user_data['role']
            })
            
            st.success("✅ Usuário criado com sucesso!")
            st.rerun()
        
    except Exception as e:
        error_msg = str(e)
        if "already registered" in error_msg.lower():
            st.error("⚠️ Este email já está cadastrado")
        else:
            st.error(f"❌ Erro ao criar usuário: {error_msg}")
        
        log_audit(supabase, "ADMIN_CREATE_USER_FAILED", st.session_state.user.id, details={
            "email": user_data['email'],
            "error": error_msg
        })

def update_user(supabase: Client, user_id: str, user_data: dict):
    """Atualiza dados de um usuário"""
    try:
        # Atualizar perfil
        supabase.table("profiles").update({
            "full_name": user_data['full_name'],
            "cpf": user_data['cpf'],
            "role": user_data['role'],
            "lgpd_consent": user_data['lgpd_consent'],
            "updated_at": datetime.now().isoformat()
        }).eq("id", user_id).execute()
        
        # Log de auditoria
        log_audit(supabase, "ADMIN_UPDATE_USER", st.session_state.user.id, user_id, details={
            "updated_fields": list(user_data.keys())
        })
        
        st.success("✅ Usuário atualizado com sucesso!")
        del st.session_state.edit_user_id
        st.rerun()
        
    except Exception as e:
        st.error(f"❌ Erro ao atualizar usuário: {e}")
        log_audit(supabase, "ADMIN_UPDATE_USER_FAILED", st.session_state.user.id, user_id, details={
            "error": str(e)
        })

def reset_user_password(supabase: Client, user_id: str, email: str):
    """Reseta senha de um usuário"""
    try:
        # Enviar email de reset de senha
        supabase.auth.reset_password_email(email)
        
        # Log de auditoria
        log_audit(supabase, "ADMIN_RESET_PASSWORD", st.session_state.user.id, details={
            "target_user_id": user_id,
            "email": email
        })
        
        st.success("✅ Email de reset de senha enviado!")
        
    except Exception as e:
        st.error(f"❌ Erro ao resetar senha: {e}")
        log_audit(supabase, "ADMIN_RESET_PASSWORD_FAILED", st.session_state.user.id, details={
            "target_user_id": user_id,
            "error": str(e)
        })

def delete_user(supabase: Client, user_id: str):
    """Exclui um usuário"""
    try:
        # Excluir perfil (cascade delete)
        supabase.table("profiles").delete().eq("id", user_id).execute()
        
        # Log de auditoria
        log_audit(supabase, "ADMIN_DELETE_USER", st.session_state.user.id, details={
            "deleted_user_id": user_id
        })
        
        st.success("✅ Usuário excluído com sucesso!")
        st.rerun()
        
    except Exception as e:
        st.error(f"❌ Erro ao excluir usuário: {e}")
        log_audit(supabase, "ADMIN_DELETE_USER_FAILED", st.session_state.user.id, details={
            "target_user_id": user_id,
            "error": str(e)
        })
