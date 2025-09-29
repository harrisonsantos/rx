"""
Sistema de auditoria para o sistema de laudos radiológicos
"""

from supabase import Client
from datetime import datetime
import streamlit as st

def log_audit(supabase: Client, action: str, user_id: str = None, exam_id: str = None, details: dict = None, before_state: dict = None, after_state: dict = None):
    """
    Registra um evento de auditoria no banco de dados Supabase.
    """
    try:
        # Tenta obter o IP e User-Agent da requisição Streamlit, se disponível
        # Isso pode variar dependendo do ambiente de deploy do Streamlit
        ip_address = "N/A"
        user_agent = "N/A"
        if st.runtime.exists():
            ctx = st.runtime.get_instance().script_run_ctx
            if ctx and ctx.request_data and ctx.request_data.headers:
                headers = ctx.request_data.headers
                ip_address = headers.get("X-Forwarded-For", headers.get("Remote-Addr", "N/A"))
                user_agent = headers.get("User-Agent", "N/A")

        audit_data = {
            "action": action,
            "user_id": user_id if user_id else (st.session_state.user.id if 'user' in st.session_state else None),
            "exam_id": exam_id,
            "ip_address": ip_address,
            "user_agent": user_agent,
            "details": details,
            "before_state": before_state,
            "after_state": after_state,
            "timestamp": datetime.now().isoformat() # Supabase will convert to TIMESTAMPTZ
        }
        
        # Remove chaves com valores None para evitar erros de inserção no Supabase
        audit_data = {k: v for k, v in audit_data.items() if v is not None}

        supabase.table("audit_log").insert(audit_data).execute()
    except Exception as e:
        # Em um ambiente de produção, você pode querer logar isso em um sistema de monitoramento
        print(f"Erro ao registrar auditoria: {e}")
        # st.warning(f"Erro interno ao registrar auditoria: {e}") # Evitar mostrar isso ao usuário final

