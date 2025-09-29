"""
Página de recuperação de senha
"""

import streamlit as st
from supabase import Client
from utils.audit_logger import log_audit

def show_password_recovery(supabase: Client):
    """Exibe o formulário de recuperação de senha"""
    
    st.subheader("🔑 Recuperar Senha")
    
    st.info(
        "Digite seu email para receber um link de recuperação de senha. "
        "Verifique sua caixa de entrada e spam."
    )
    
    with st.form("password_recovery_form"):
        email = st.text_input("Email*")
        
        submitted = st.form_submit_button("Enviar Link de Recuperação", use_container_width=True)
        
        if submitted:
            if not email:
                st.error("⚠️ Digite seu email")
                return
            
            try:
                # Enviar email de recuperação
                supabase.auth.reset_password_email(email)
                
                # Log de auditoria
                log_audit(supabase, "PASSWORD_RECOVERY_REQUESTED", None, details={
                    "email": email
                })
                
                st.success("✅ Link de recuperação enviado para seu email!")
                st.info("Verifique sua caixa de entrada e siga as instruções.")
                
            except Exception as e:
                error_msg = str(e)
                st.error(f"❌ Erro ao enviar email: {error_msg}")
                
                log_audit(supabase, "PASSWORD_RECOVERY_FAILED", None, details={
                    "email": email,
                    "error": error_msg
                })
