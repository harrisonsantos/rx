"""
Sistema de backup automático para Google Drive
"""

import streamlit as st
from supabase import Client
from datetime import datetime, timedelta
import json
import os
from typing import Dict, List, Optional
import io

# Configuração do Google Drive (será configurada via secrets)
def get_google_drive_config() -> Dict:
    """Obtém configuração do Google Drive"""
    try:
        return {
            'credentials': st.secrets.get("GOOGLE_DRIVE_CREDENTIALS", {}),
            'folder_id': st.secrets.get("GOOGLE_DRIVE_FOLDER_ID", ""),
            'enabled': st.secrets.get("GOOGLE_DRIVE_ENABLED", False)
        }
    except:
        return {'enabled': False}

def check_storage_threshold(supabase: Client, threshold_percent: float = 70.0) -> bool:
    """Verifica se o storage atingiu o threshold para backup"""
    try:
        metrics = supabase.table('storage_metrics').select('*').order('recorded_at', desc=True).limit(1).execute()
        
        if not metrics.data:
            return False
        
        current_metrics = metrics.data[0]
        used_mb = current_metrics.get('supabase_used_mb', 0)
        limit_mb = current_metrics.get('supabase_limit_mb', 1024)
        
        usage_percent = (used_mb / limit_mb) * 100
        
        return usage_percent >= threshold_percent
    except Exception as e:
        st.error(f"Erro ao verificar threshold de storage: {e}")
        return False

def get_exams_for_backup(supabase: Client, limit: int = 10) -> List[Dict]:
    """Busca exames que precisam de backup"""
    try:
        # Buscar exames concluídos que ainda não foram feitos backup
        response = supabase.table('exams').select('*').eq('status', 'completed').is_('backup_completed_at', 'null').order('created_at', desc=True).limit(limit).execute()
        return response.data
    except Exception as e:
        st.error(f"Erro ao buscar exames para backup: {e}")
        return []

def simulate_google_drive_upload(exam_data: Dict, images_data: List[bytes]) -> Dict:
    """
    Simula upload para Google Drive
    Em produção, aqui seria a integração real com a API do Google Drive
    """
    try:
        # Simular upload
        folder_name = f"exame_{exam_data['id']}_{datetime.now().strftime('%Y%m%d')}"
        
        # Simular estrutura de pastas
        backup_info = {
            'folder_id': f"drive_folder_{exam_data['id']}",
            'folder_name': folder_name,
            'files_uploaded': len(images_data),
            'total_size_mb': exam_data.get('total_size_mb', 0),
            'upload_date': datetime.now().isoformat(),
            'status': 'success'
        }
        
        return backup_info
    except Exception as e:
        return {
            'status': 'failed',
            'error': str(e),
            'upload_date': datetime.now().isoformat()
        }

def backup_exam_to_drive(supabase: Client, exam_data: Dict) -> bool:
    """Faz backup de um exame para o Google Drive"""
    try:
        # Verificar se Google Drive está configurado
        config = get_google_drive_config()
        if not config['enabled']:
            return False
        
        # Buscar imagens do exame
        storage_path = exam_data.get('storage_path')
        if not storage_path:
            return False
        
        # Simular download das imagens (em produção seria real)
        images_data = []  # Aqui seria o download real das imagens
        
        # Fazer upload para Google Drive
        backup_info = simulate_google_drive_upload(exam_data, images_data)
        
        if backup_info['status'] == 'success':
            # Atualizar registro do exame
            supabase.table('exams').update({
                'backup_path': backup_info['folder_id'],
                'backup_completed_at': datetime.now().isoformat()
            }).eq('id', exam_data['id']).execute()
            
            # Registrar no histórico de backup
            backup_history = {
                'exam_id': exam_data['id'],
                'backup_date': datetime.now().isoformat(),
                'drive_folder_id': backup_info['folder_id'],
                'files_backed_up': backup_info['files_uploaded'],
                'total_size_mb': backup_info['total_size_mb'],
                'status': 'success'
            }
            
            supabase.table('backup_history').insert(backup_history).execute()
            
            return True
        else:
            # Registrar falha
            backup_history = {
                'exam_id': exam_data['id'],
                'backup_date': datetime.now().isoformat(),
                'status': 'failed',
                'error_message': backup_info.get('error', 'Erro desconhecido')
            }
            
            supabase.table('backup_history').insert(backup_history).execute()
            return False
            
    except Exception as e:
        st.error(f"Erro ao fazer backup do exame {exam_data['id']}: {e}")
        return False

def run_automatic_backup(supabase: Client) -> Dict:
    """Executa backup automático baseado no threshold de storage"""
    try:
        # Verificar se deve fazer backup
        if not check_storage_threshold(supabase, 70.0):
            return {'status': 'skipped', 'reason': 'Storage abaixo do threshold'}
        
        # Buscar exames para backup
        exams = get_exams_for_backup(supabase, 5)  # Backup de 5 exames por vez
        
        if not exams:
            return {'status': 'no_exams', 'reason': 'Nenhum exame pendente de backup'}
        
        # Fazer backup dos exames
        success_count = 0
        failed_count = 0
        
        for exam in exams:
            if backup_exam_to_drive(supabase, exam):
                success_count += 1
            else:
                failed_count += 1
        
        return {
            'status': 'completed',
            'exams_processed': len(exams),
            'success_count': success_count,
            'failed_count': failed_count
        }
        
    except Exception as e:
        return {
            'status': 'error',
            'error': str(e)
        }

def get_backup_status(supabase: Client) -> Dict:
    """Obtém status do sistema de backup"""
    try:
        # Buscar estatísticas de backup
        backup_stats = supabase.table('backup_history').select('status').execute()
        
        total_backups = len(backup_stats.data)
        successful_backups = len([b for b in backup_stats.data if b['status'] == 'success'])
        failed_backups = len([b for b in backup_stats.data if b['status'] == 'failed'])
        
        # Buscar exames pendentes de backup
        pending_exams = supabase.table('exams').select('id', count='exact').eq('status', 'completed').is_('backup_completed_at', 'null').execute()
        
        return {
            'total_backups': total_backups,
            'successful_backups': successful_backups,
            'failed_backups': failed_backups,
            'pending_backups': pending_exams.count or 0,
            'success_rate': (successful_backups / total_backups * 100) if total_backups > 0 else 0
        }
    except Exception as e:
        return {
            'total_backups': 0,
            'successful_backups': 0,
            'failed_backups': 0,
            'pending_backups': 0,
            'success_rate': 0
        }

def cleanup_old_supabase_files(supabase: Client, days_old: int = 60) -> Dict:
    """Remove arquivos antigos do Supabase após backup bem-sucedido"""
    try:
        cutoff_date = datetime.now() - timedelta(days=days_old)
        
        # Buscar exames com backup concluído há mais de 60 dias
        old_exams = supabase.table('exams').select('*').eq('status', 'completed').not_.is_('backup_completed_at', 'null').lt('backup_completed_at', cutoff_date.isoformat()).execute()
        
        cleaned_count = 0
        
        for exam in old_exams.data:
            # Simular remoção dos arquivos do Supabase Storage
            # Em produção, aqui seria a remoção real dos arquivos
            
            # Marcar como arquivado
            supabase.table('exams').update({
                'status': 'archived',
                'archived_at': datetime.now().isoformat()
            }).eq('id', exam['id']).execute()
            
            cleaned_count += 1
        
        return {
            'status': 'success',
            'cleaned_exams': cleaned_count
        }
        
    except Exception as e:
        return {
            'status': 'error',
            'error': str(e)
        }
