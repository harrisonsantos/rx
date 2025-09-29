"""
Página de cadastro de usuários
"""

import streamlit as st
from supabase import Client
from utils.audit_logger import log_audit
from utils.data_utils import validate_cpf

def show_signup_form(supabase: Client):
    """Exibe o formulário de cadastro de usuários"""
    
    st.subheader("📝 Cadastro de Usuário")
    
    with st.form("signup_form"):
        col1, col2 = st.columns(2)
        
        with col1:
            full_name = st.text_input("Nome Completo*")
            email = st.text_input("Email*")
            cpf = st.text_input("CPF*", max_chars=11, help="Apenas números")
        
        with col2:
            password = st.text_input("Senha*", type="password", help="Mínimo 6 caracteres")
            confirm_password = st.text_input("Confirmar Senha*", type="password")
            role = st.selectbox("Perfil*", [
                "radiologist",
                "medical_doctor"
            ], format_func=lambda x: {
                "radiologist": "Radiologista",
                "medical_doctor": "Médico Radiologista"
            }[x])
        
        # Consentimento LGPD
        st.divider()
        lgpd_consent = st.checkbox(
            "Concordo com o processamento dos meus dados pessoais conforme a LGPD*",
            help="Lei Geral de Proteção de Dados (Lei 13.709/2018)"
        )
        
        submitted = st.form_submit_button("Criar Conta", use_container_width=True)
        
        if submitted:
            # Validações
            if not all([full_name, email, cpf, password, confirm_password, lgpd_consent]):
                st.error("⚠️ Preencha todos os campos obrigatórios")
                return
            
            if not validate_cpf(cpf):
                st.error("⚠️ CPF inválido")
                return
            
            if len(password) < 6:
                st.error("⚠️ Senha deve ter pelo menos 6 caracteres")
                return
            
            if password != confirm_password:
                st.error("⚠️ Senhas não coincidem")
                return
            
            try:
                # Criar usuário no Supabase Auth
                auth_response = supabase.auth.sign_up({
                    "email": email,
                    "password": password,
                    "options": {
                        "data": {
                            "full_name": full_name,
                            "cpf": cpf,
                            "role": role
                        }
                    }
                })
                
                if auth_response.user:
                    # Criar perfil na tabela profiles
                    profile_data = {
                        "id": auth_response.user.id,
                        "full_name": full_name,
                        "cpf": cpf,
                        "role": role,
                        "lgpd_consent": lgpd_consent,
                        "lgpd_consent_date": st.session_state.get("current_time", "2024-01-01T00:00:00")
                    }
                    
                    supabase.table("profiles").insert(profile_data).execute()
                    
                    # Log de auditoria
                    log_audit(supabase, "USER_SIGNUP", auth_response.user.id, details={
                        "role": role,
                        "lgpd_consent": lgpd_consent
                    })
                    
                    st.success("✅ Conta criada com sucesso! Verifique seu email para confirmar.")
                    st.info("Após confirmar o email, você poderá fazer login.")
                    
            except Exception as e:
                error_msg = str(e)
                if "already registered" in error_msg.lower():
                    st.error("⚠️ Este email já está cadastrado")
                else:
                    st.error(f"❌ Erro ao criar conta: {error_msg}")
                
                log_audit(supabase, "SIGNUP_FAILED", None, details={
                    "email": email,
                    "error": error_msg
                })
