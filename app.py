"""
Sistema de Laudos Radiológicos
Arquivo principal da aplicação Streamlit
"""

import streamlit as st
from utils.supabase_client import get_supabase_client

# Configuração da página
st.set_page_config(
    page_title="Sistema de Laudos Radiológicos",
    page_icon="🏥",
    layout="wide",
    initial_sidebar_state="expanded"
)

def main():
    """Função principal que gerencia o roteamento da aplicação"""
    try:
        # Inicializar cliente Supabase
        supabase = get_supabase_client()
        
        # Verificar se usuário está autenticado
        if 'user' not in st.session_state:
            # Exibir página de login
            from pages.login import show_login_page
            show_login_page(supabase)
        else:
            # Exibir aplicação autenticada
            from pages.authenticated_app import show_authenticated_app
            show_authenticated_app(supabase)
            
    except Exception as e:
        st.error(f"Erro ao inicializar a aplicação: {e}")
        st.stop()

if __name__ == "__main__":
    main()

