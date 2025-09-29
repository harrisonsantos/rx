"""
Otimizador de queries e cache para o sistema de laudos radiológicos
"""

import streamlit as st
from supabase import Client
from datetime import datetime, timedelta
from typing import Dict, List, Optional
import pandas as pd

@st.cache_data(ttl=300)  # Cache por 5 minutos
def get_user_profile_cached(supabase: Client, user_id: str) -> Dict:
    """Busca perfil do usuário com cache"""
    try:
        response = supabase.table('profiles').select('*').eq('id', user_id).single().execute()
        return response.data
    except Exception as e:
        st.error(f"Erro ao carregar perfil: {e}")
        return {}

@st.cache_data(ttl=60)  # Cache por 1 minuto
def get_pending_exams_count(supabase: Client) -> int:
    """Conta exames pendentes com cache"""
    try:
        response = supabase.table('exams').select('id', count='exact').eq('status', 'pending').execute()
        return response.count or 0
    except Exception as e:
        return 0

@st.cache_data(ttl=300)  # Cache por 5 minutos
def get_storage_metrics(supabase: Client) -> Dict:
    """Busca métricas de storage com cache"""
    try:
        # Buscar métricas mais recentes
        response = supabase.table('storage_metrics').select('*').order('recorded_at', desc=True).limit(1).execute()
        
        if response.data:
            return response.data[0]
        
        # Se não há métricas, calcular on-the-fly
        exams_response = supabase.table('exams').select('total_size_mb').execute()
        total_used = sum(e['total_size_mb'] for e in exams_response.data if e['total_size_mb'])
        
        return {
            'supabase_used_mb': total_used,
            'supabase_limit_mb': 1024,
            'total_exams': len(exams_response.data),
            'pending_backup_count': 0
        }
    except Exception as e:
        return {
            'supabase_used_mb': 0,
            'supabase_limit_mb': 1024,
            'total_exams': 0,
            'pending_backup_count': 0
        }

def get_exams_with_optimized_query(supabase: Client, user_id: str, status_filter: str = None, limit: int = 50) -> List[Dict]:
    """Busca exames com query otimizada"""
    try:
        query = supabase.table('exams').select(
            'id, patient_name, patient_cpf, exam_type, status, created_at, image_count, total_size_mb, assigned_doctor_id, assigned_at'
        ).eq('radiologist_id', user_id)
        
        if status_filter and status_filter != "Todos":
            status_map = {
                "Pendente": "pending",
                "Em Análise": "in_progress", 
                "Concluído": "completed"
            }
            if status_filter in status_map:
                query = query.eq('status', status_map[status_filter])
        
        query = query.order('created_at', desc=True).limit(limit)
        response = query.execute()
        return response.data
    except Exception as e:
        st.error(f"Erro ao buscar exames: {e}")
        return []

def get_reports_with_optimized_query(supabase: Client, user_id: str, limit: int = 50) -> List[Dict]:
    """Busca laudos com query otimizada"""
    try:
        query = supabase.table('reports').select(
            'id, exam_id, report_text, status, version, report_completed_at, updated_at, exams(patient_name, exam_type, created_at)'
        ).eq('doctor_id', user_id).order('updated_at', desc=True).limit(limit)
        
        response = query.execute()
        return response.data
    except Exception as e:
        st.error(f"Erro ao buscar laudos: {e}")
        return []

def batch_update_exams(supabase: Client, updates: List[Dict]) -> bool:
    """Atualiza múltiplos exames em lote"""
    try:
        for update in updates:
            supabase.table('exams').update(update['data']).eq('id', update['id']).execute()
        return True
    except Exception as e:
        st.error(f"Erro ao atualizar exames em lote: {e}")
        return False

def get_audit_logs_optimized(supabase: Client, filters: Dict, limit: int = 1000) -> List[Dict]:
    """Busca logs de auditoria com query otimizada"""
    try:
        query = supabase.table('audit_log').select(
            'timestamp, action, user_id, exam_id, ip_address, details, profiles(full_name, email)'
        )
        
        if filters.get('date_range') and len(filters['date_range']) == 2:
            query = query.gte('timestamp', filters['date_range'][0].isoformat())
            query = query.lte('timestamp', filters['date_range'][1].isoformat())
        
        if filters.get('actions'):
            query = query.in_('action', filters['actions'])
        
        if filters.get('user_id'):
            query = query.eq('user_id', filters['user_id'])
        
        query = query.order('timestamp', desc=True).limit(limit)
        response = query.execute()
        return response.data
    except Exception as e:
        st.error(f"Erro ao buscar logs de auditoria: {e}")
        return []

def clear_cache():
    """Limpa todos os caches"""
    st.cache_data.clear()
