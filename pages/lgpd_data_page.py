"""
Página de gestão de dados pessoais conforme LGPD
"""

import streamlit as st
from supabase import Client
from datetime import datetime, timedelta
import json
from utils.audit_logger import log_audit
from utils.data_utils import mask_cpf
import pandas as pd

def get_user_data_stats(supabase: Client, user_id: str):
    try:
        exams_response = supabase.table("exams").select("id, total_size_mb").eq("radiologist_id", user_id).execute()
        reports_response = supabase.table("reports").select("id").eq("doctor_id", user_id).execute()

        exams_count = len(exams_response.data)
        reports_count = len(reports_response.data)
        storage_mb = sum(e["total_size_mb"] for e in exams_response.data if e["total_size_mb"] is not None)

        return {
            "exams_count": exams_count,
            "reports_count": reports_count,
            "storage_mb": storage_mb
        }
    except Exception as e:
        st.error(f"Erro ao carregar estatísticas do usuário: {e}")
        return {"exams_count": 0, "reports_count": 0, "storage_mb": 0}

def export_user_data(supabase: Client, user_id: str):
    export_data = {}
    try:
        # User Profile
        profile_response = supabase.table("profiles").select("*").eq("id", user_id).single().execute()
        export_data["profile"] = profile_response.data

        # Exams created by user
        exams_response = supabase.table("exams").select("*").eq("radiologist_id", user_id).execute()
        export_data["exams_created"] = exams_response.data

        # Reports made by user
        reports_response = supabase.table("reports").select("*").eq("doctor_id", user_id).execute()
        export_data["reports_made"] = reports_response.data

        # Audit logs for user
        audit_response = supabase.table("audit_log").select("*").eq("user_id", user_id).order("timestamp", desc=True).execute()
        export_data["audit_history"] = audit_response.data

    except Exception as e:
        st.error(f"Erro ao exportar dados: {e}")
        return {}
    return export_data

def delete_user_account(supabase: Client, user_id: str):
    try:
        # Delete profile (this should cascade delete auth.users and related exams/reports due to RLS and foreign keys)
        supabase.table("profiles").delete().eq("id", user_id).execute()
        # Supabase Auth delete user (requires admin key or RLS policy)
        # For simplicity, assuming RLS on profiles table handles auth.users deletion
        st.success("Conta excluída com sucesso.")
        log_audit(supabase, "DELETE_ACCOUNT", user_id)
    except Exception as e:
        st.error(f"Erro ao excluir conta: {e}")
        log_audit(supabase, "DELETE_ACCOUNT_FAILED", user_id, details={"error": str(e)})

def show_lgpd_data_page(supabase: Client):
    st.subheader("🔒 Meus Dados - LGPD")
    user_id = st.session_state.user.id

    st.info(
        "Conforme a Lei Geral de Proteção de Dados (Lei 13.709/2018), "
        "você tem direito a acessar, corrigir, exportar e excluir seus dados."
    )
    
    tab1, tab2, tab3, tab4 = st.tabs([
        "Meus Dados", 
        "Histórico de Acessos", 
        "Exportar Dados", 
        "Excluir Conta"
    ])
    
    with tab1:
        st.write("### 📊 Seus Dados Armazenados")
        
        # Buscar dados do usuário
        try:
            profile_response = supabase.table("profiles").select("*").eq(
                "id", user_id
            ).single().execute()
            user_data = profile_response.data
        except Exception as e:
            st.error(f"Erro ao carregar dados do perfil: {e}")
            user_data = {}

        if user_data:
            col1, col2 = st.columns(2)
            
            with col1:
                st.write("**Informações Pessoais:**")
                st.write(f"- Nome: {user_data.get("full_name", "N/A")}")
                st.write(f"- Email: {st.session_state.user.email}")
                st.write(f"- CPF: {mask_cpf(user_data.get("cpf", "N/A"))}")
                st.write(f"- Perfil: {user_data.get("role", "N/A")}")
            
            with col2:
                st.write("**Consentimento LGPD:**")
                if user_data.get("lgpd_consent"):
                    consent_date = datetime.fromisoformat(user_data["lgpd_consent_date"])
                    st.success(f"✓ Concedido em {consent_date.strftime("%d/%m/%Y")}")
                else:
                    st.warning("✗ Não concedido")
            
            # Estatísticas de dados
            st.write("---")
            st.write("### 📈 Volume de Dados")
            
            stats = get_user_data_stats(supabase, user_id)
            
            col1, col2, col3 = st.columns(3)
            col1.metric("Exames Criados", stats["exams_count"])
            col2.metric("Laudos Feitos", stats["reports_count"])
            col3.metric("Storage Usado", f"{stats["storage_mb"]:.2f} MB")
        else:
            st.info("Não foi possível carregar seus dados de perfil.")
    
    with tab2:
        st.write("### 📜 Histórico de Acessos (Últimos 30 dias)")
        
        # Buscar logs de auditoria
        try:
            logs_response = supabase.table("audit_log").select("*").eq(
                "user_id", user_id
            ).gte(
                "timestamp", 
                (datetime.now() - timedelta(days=30)).isoformat()
            ).order("timestamp", desc=True).limit(100).execute()
            logs = logs_response.data
        except Exception as e:
            st.error(f"Erro ao carregar histórico de acessos: {e}")
            logs = []

        if logs:
            # Criar DataFrame
            df = pd.DataFrame(logs)
            df["timestamp"] = pd.to_datetime(df["timestamp"])
            df["data"] = df["timestamp"].dt.strftime("%d/%m/%Y")
            df["hora"] = df["timestamp"].dt.strftime("%H:%M:%S")
            
            # Exibir tabela
            st.dataframe(
                df[["data", "hora", "action", "ip_address"]].rename(columns={
                    "data": "Data",
                    "hora": "Hora",
                    "action": "Ação",
                    "ip_address": "IP"
                }),
                use_container_width=True,
                hide_index=True
            )
        else:
            st.info("Nenhum acesso registrado nos últimos 30 dias")
    
    with tab3:
        st.write("### 📦 Exportar Todos os Seus Dados")
        
        st.write(
            "Você pode exportar todos os seus dados em formato JSON. "
            "Isso inclui: perfil, exames, laudos e histórico de acessos."
        )
        
        if st.button("📥 Exportar Dados (JSON)", use_container_width=True):
            with st.spinner("Preparando exportação..."):
                export_data_json = export_user_data(supabase, user_id)
                
                st.download_button(
                    label="⬇️ Download JSON",
                    data=json.dumps(export_data_json, indent=2, ensure_ascii=False),
                    file_name=f"meus_dados_{datetime.now().strftime("%Y%m%d")}.json",
                    mime="application/json",
                    use_container_width=True
                )
                
                log_audit(supabase, "EXPORT_DATA", user_id)
                
                st.success("✅ Dados exportados com sucesso!")
    
    with tab4:
        st.write("### ⚠️ Excluir Minha Conta")
        
        st.error(
            "**ATENÇÃO:** Esta ação é irreversível! "
            "Todos os seus dados pessoais serão permanentemente excluídos."
        )
        
        st.write("**O que será excluído:**")
        st.write("- Seus dados de cadastro (nome, email, CPF)")
        st.write("- Imagens de exames que você enviou")
        st.write("- Histórico de acessos")
        
        st.write("**O que será mantido (anonimizado):**")
        st.write("- Laudos médicos (obrigação legal - CFM)")
        st.write("- Estatísticas agregadas do sistema")
        
        st.write("---")
        
        with st.form("delete_account_form"):
            st.write("Para confirmar, digite sua senha:")
            password = st.text_input("Senha", type="password")
            
            confirm = st.checkbox(
                "Confirmo que li e entendo que esta ação é irreversível"
            )
            
            submitted = st.form_submit_button(
                "🗑️ EXCLUIR MINHA CONTA PERMANENTEMENTE",
                type="primary"
            )
            
            if submitted:
                if not confirm:
                    st.error("Você precisa confirmar a exclusão")
                elif not password:
                    st.error("Digite sua senha para confirmar")
                else:
                    try:
                        # Verificar senha
                        # Supabase sign_in_with_password will raise an exception for invalid credentials
                        supabase.auth.sign_in_with_password({
                            "email": st.session_state.user.email,
                            "password": password
                        })
                        
                        # Executar exclusão
                        delete_user_account(supabase, user_id)
                        
                        st.success("Conta excluída com sucesso. Você será desconectado.")
                        # time.sleep(3) # Avoid blocking UI
                        
                        supabase.auth.sign_out()
                        st.session_state.clear()
                        st.rerun()
                        
                    except Exception as e:
                        st.error("Senha incorreta ou erro na exclusão")
                        log_audit(supabase, "DELETE_ACCOUNT_AUTH_FAILED", user_id, details={"error": str(e)})

