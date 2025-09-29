"""
Utilitários de dados para o sistema de laudos radiológicos
"""

from datetime import datetime

def mask_cpf(cpf: str) -> str:
    """
    Mascarar o CPF exibindo apenas os 3 primeiros e 2 últimos dígitos.
    """
    if cpf and len(cpf) == 11:
        return f"{cpf[:3]}.***.***-{cpf[9:]}"
    return cpf

def format_status(status: str) -> str:
    """
    Formata o status para exibição amigável.
    """
    status_map = {
        "pending": "Pendente",
        "in_progress": "Em Análise",
        "completed": "Concluído",
        "archived": "Arquivado",
        "draft": "Rascunho"
    }
    return status_map.get(status, status.replace("_", " ").title())

def calculate_turnaround(exam: dict, report: dict) -> str:
    """
    Calcula o tempo de laudagem (turnaround time).
    """
    if exam.get("assigned_at") and report.get("report_completed_at"):
        assigned_time = datetime.fromisoformat(exam["assigned_at"])
        completed_time = datetime.fromisoformat(report["report_completed_at"])
        turnaround = completed_time - assigned_time
        total_seconds = int(turnaround.total_seconds())
        hours = total_seconds // 3600
        minutes = (total_seconds % 3600) // 60
        return f"{hours}h {minutes}m"
    return "N/A"

def format_time_ago(dt: datetime) -> str:
    """
    Formata um datetime para "X horas/dias atrás".
    """
    now = datetime.now()
    diff = now - dt
    seconds = int(diff.total_seconds())
    
    if seconds < 60:
        return f"{seconds} segundos atrás"
    elif seconds < 3600:
        minutes = seconds // 60
        return f"{minutes} minutos atrás"
    elif seconds < 86400:
        hours = seconds // 3600
        return f"{hours} horas atrás"
    else:
        days = seconds // 86400
        return f"{days} dias atrás"

def validate_cpf(cpf: str) -> bool:
    """
    Valida um número de CPF com dígito verificador.
    """
    if not cpf or not cpf.isdigit() or len(cpf) != 11:
        return False
    
    # Verificar se todos os dígitos são iguais
    if cpf == cpf[0] * 11:
        return False
    
    # Calcular primeiro dígito verificador
    soma = sum(int(cpf[i]) * (10 - i) for i in range(9))
    resto = soma % 11
    digito1 = 0 if resto < 2 else 11 - resto
    
    if int(cpf[9]) != digito1:
        return False
    
    # Calcular segundo dígito verificador
    soma = sum(int(cpf[i]) * (11 - i) for i in range(10))
    resto = soma % 11
    digito2 = 0 if resto < 2 else 11 - resto
    
    return int(cpf[10]) == digito2

