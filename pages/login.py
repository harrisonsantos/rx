"""
Página de login do sistema de laudos radiológicos
"""

import streamlit as st
from supabase import Client
from utils.audit_logger import log_audit

def show_login_page(supabase: Client):
    st.title("🏥 Sistema de Laudos Radiológicos")
    
    tab1, tab2, tab3 = st.tabs(["Login", "Cadastro", "Recuperar Senha"])
    
    with tab1:
        with st.form("login_form"):
            email = st.text_input("Email")
            password = st.text_input("Senha", type="password")
            submit = st.form_submit_button("Entrar")
            
            if submit:
                try:
                    response = supabase.auth.sign_in_with_password({
                        "email": email,
                        "password": password
                    })
                    
                    st.session_state.user = response.user
                    st.session_state.session = response.session
                    
                    # Log de auditoria
                    log_audit(supabase, "LOGIN_SUCCESS", response.user.id)
                    
                    st.rerun()
                except Exception as e:
                    log_audit(supabase, "LOGIN_FAILED", None, {"email": email, "error": str(e)})
                    st.error("Credenciais inválidas")
    
    with tab2:
        from pages.signup import show_signup_form
        show_signup_form(supabase)
    
    with tab3:
        from pages.password_recovery import show_password_recovery
        show_password_recovery(supabase)

