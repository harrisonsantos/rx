"""
Aplicação autenticada do sistema de laudos radiológicos
"""

import streamlit as st
from supabase import Client
from utils.audit_logger import log_audit

def show_authenticated_app(supabase: Client):
    user_id = st.session_state.user.id
    
    # Fetch user profile to determine role
    try:
        profile_response = supabase.table('profiles').select('role, full_name').eq('id', user_id).single().execute()
        user_role = profile_response.data['role']
        user_name = profile_response.data['full_name']
        st.session_state.user_role = user_role
        st.session_state.user_name = user_name
    except Exception as e:
        st.error(f"Erro ao carregar perfil do usuário: {e}")
        st.session_state.clear()
        st.rerun()
        return

    st.sidebar.title(f"Bem-vindo, {st.session_state.user_name}!")
    st.sidebar.write(f"Perfil: **{st.session_state.user_role.replace('_', ' ').title()}**")

    if st.sidebar.button("Sair", type="secondary"):
        try:
            supabase.auth.sign_out()
            log_audit(supabase, "LOGOUT", user_id)
            st.session_state.clear()
            st.rerun()
        except Exception as e:
            st.error(f"Erro ao fazer logout: {e}")

    st.sidebar.divider()

    if user_role == 'radiologist':
        menu_options = ["Novo Exame", "Meus Exames", "Exames Arquivados", "Meus Dados (LGPD)"]
        if st.session_state.user_role == 'admin': # Assuming admin can also be a radiologist
            menu_options.append("Auditoria")
        selected_menu = st.sidebar.radio("Menu", menu_options)

        if selected_menu == "Novo Exame":
            from pages.dashboard_radiologista import show_new_exam_form
            show_new_exam_form(supabase)
        elif selected_menu == "Meus Exames":
            from pages.dashboard_radiologista import show_exam_list
            show_exam_list(supabase)
        elif selected_menu == "Exames Arquivados":
            from pages.dashboard_radiologista import show_archived_exams
            show_archived_exams(supabase)
        elif selected_menu == "Meus Dados (LGPD)":
            from pages.lgpd_data_page import show_lgpd_data_page
            show_lgpd_data_page(supabase)
        elif selected_menu == "Auditoria":
            from pages.audit_dashboard import show_audit_dashboard
            show_audit_dashboard(supabase)

    elif user_role == 'medical_doctor':
        menu_options = ["Fila de Laudos", "Meus Laudos", "Meus Dados (LGPD)"]
        if st.session_state.user_role == 'admin':
            menu_options.append("Auditoria")
        selected_menu = st.sidebar.radio("Menu", menu_options)

        if selected_menu == "Fila de Laudos":
            from pages.dashboard_medico import show_pending_exams_queue
            show_pending_exams_queue(supabase)
        elif selected_menu == "Meus Laudos":
            from pages.dashboard_medico import show_my_reports
            show_my_reports(supabase)
        elif selected_menu == "Meus Dados (LGPD)":
            from pages.lgpd_data_page import show_lgpd_data_page
            show_lgpd_data_page(supabase)
        elif selected_menu == "Auditoria":
            from pages.audit_dashboard import show_audit_dashboard
            show_audit_dashboard(supabase)

    elif user_role == 'admin':
        menu_options = ["Dashboard Admin", "Auditoria", "Gestão de Usuários", "Meus Dados (LGPD)"]
        selected_menu = st.sidebar.radio("Menu", menu_options)

        if selected_menu == "Dashboard Admin":
            from pages.admin_dashboard import show_admin_dashboard
            show_admin_dashboard(supabase)
        elif selected_menu == "Auditoria":
            from pages.audit_dashboard import show_audit_dashboard
            show_audit_dashboard(supabase)
        elif selected_menu == "Gestão de Usuários":
            from pages.user_management import show_user_management
            show_user_management(supabase)
        elif selected_menu == "Meus Dados (LGPD)":
            from pages.lgpd_data_page import show_lgpd_data_page
            show_lgpd_data_page(supabase)

    else:
        st.error("Perfil de usuário desconhecido. Por favor, entre em contato com o suporte.")
        supabase.auth.sign_out()
        st.session_state.clear()
        st.rerun()

