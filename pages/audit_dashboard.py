"""
Dashboard de auditoria para administradores
"""

import streamlit as st
from supabase import Client
from datetime import datetime, timedelta
import pandas as pd

def show_audit_dashboard(supabase: Client):
    st.title("🔍 Dashboard de Auditoria")
    user_id = st.session_state.user.id
    
    # Verificar se é admin
    try:
        profile_response = supabase.table("profiles").select("role").eq(
            "id", user_id
        ).single().execute()
        if profile_response.data["role"] != "admin":
            st.error("Acesso negado. Apenas administradores podem acessar esta página.")
            return
    except Exception as e:
        st.error(f"Erro ao verificar perfil do usuário: {e}")
        return
    
    # Filtros
    col1, col2, col3, col4 = st.columns(4)
    
    with col1:
        date_range = st.date_input(
            "Período",
            value=(datetime.now() - timedelta(days=7), datetime.now())
        )
    
    with col2:
        action_options = [
            "LOGIN_SUCCESS", "LOGIN_FAILED", "UPLOAD_EXAM", 
            "CREATE_REPORT", "EDIT_REPORT", "COMPLETE_REPORT",
            "BACKUP_TO_DRIVE", "RESTORE_FROM_DRIVE", "DELETE_FROM_SUPABASE", 
            "STORAGE_ALERT", "EXPORT_DATA", "DELETE_ACCOUNT", 
            "ANONYMIZE_EXAM", "CONSENT_GIVEN", "SAVE_DRAFT",
            "UPLOAD_EXAM_FAILED", "DELETE_ACCOUNT_AUTH_FAILED", "LOGOUT"
        ]
        action_filter = st.multiselect(
            "Ações",
            options=action_options,
            default=[]
        )
    
    with col3:
        # Buscar usuários
        users_response = supabase.table("profiles").select("id, full_name, email").execute()
        users_data = users_response.data
        user_options = {f"{u["full_name"]} ({u["email"]})": u["id"] for u in users_data}
        selected_user_display = st.selectbox("Usuário", ["Todos"] + list(user_options.keys()))
        selected_user_id = user_options[selected_user_display] if selected_user_display != "Todos" else None
    
    with col4:
        st.write("")  # spacing
        if st.button("🔄 Atualizar", use_container_width=True):
            st.rerun()
    
    # Buscar logs
    try:
        query = supabase.table("audit_log").select(
            "*, profiles(full_name, email)"
        )
        
        if len(date_range) == 2:
            query = query.gte("timestamp", date_range[0].isoformat())
            query = query.lte("timestamp", date_range[1].isoformat())
        
        if action_filter:
            query = query.in_("action", action_filter)
        
        if selected_user_id:
            query = query.eq("user_id", selected_user_id)
        
        logs_response = query.order("timestamp", desc=True).limit(1000).execute()
        logs = logs_response.data
    except Exception as e:
        st.error(f"Erro ao buscar logs de auditoria: {e}")
        logs = []

    # Métricas
    if logs:
        st.write("### 📊 Métricas do Período")
        
        df = pd.DataFrame(logs)
        
        col1, col2, col3, col4 = st.columns(4)
        
        col1.metric("Total de Eventos", len(df))
        col2.metric("Usuários Únicos", df["user_id"].nunique() if "user_id" in df else 0)
        col3.metric("Logins", len(df[df["action"] == "LOGIN_SUCCESS"]))
        col4.metric("Falhas de Login", len(df[df["action"] == "LOGIN_FAILED"]))
        
        # Gráficos
        st.write("---")
        
        col1, col2 = st.columns(2)
        
        with col1:
            st.write("#### Ações por Tipo")
            action_counts = df["action"].value_counts()
            st.bar_chart(action_counts)
        
        with col2:
            st.write("#### Atividade por Hora")
            df["timestamp"] = pd.to_datetime(df["timestamp"])
            df["hour"] = df["timestamp"].dt.hour
            hourly = df.groupby("hour").size()
            st.line_chart(hourly)
        
        # Tabela de logs
        st.write("---")
        st.write("### 📜 Logs Detalhados")
        
        display_df = df[["timestamp", "action", "profiles", "ip_address", "exam_id", "details"]].copy()
        display_df["user"] = display_df["profiles"].apply(
            lambda x: f"{x["full_name"]} ({x["email"]})" if x else "N/A"
        )
        display_df["timestamp"] = pd.to_datetime(display_df["timestamp"]).dt.strftime("%d/%m/%Y %H:%M:%S")
        
        st.dataframe(
            display_df[["timestamp", "user", "action", "exam_id", "ip_address", "details"]].rename(columns={
                "timestamp": "Data/Hora",
                "user": "Usuário",
                "action": "Ação",
                "exam_id": "ID Exame",
                "ip_address": "IP",
                "details": "Detalhes"
            }),
            use_container_width=True,
            hide_index=True
        )
    else:
        st.info("Nenhum log encontrado para os filtros selecionados.")

