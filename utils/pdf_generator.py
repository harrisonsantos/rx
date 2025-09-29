"""
Gerador de PDF para laudos médicos
"""

from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import inch
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_LEFT, TA_JUSTIFY
from datetime import datetime
import io

def generate_report_pdf(exam_data: dict, report_data: dict, doctor_data: dict) -> bytes:
    """
    Gera um PDF do laudo médico
    """
    buffer = io.BytesIO()
    doc = SimpleDocTemplate(buffer, pagesize=A4, topMargin=1*inch)
    
    # Estilos
    styles = getSampleStyleSheet()
    
    # Estilo personalizado para título
    title_style = ParagraphStyle(
        'CustomTitle',
        parent=styles['Heading1'],
        fontSize=16,
        spaceAfter=30,
        alignment=TA_CENTER,
        textColor=colors.darkblue
    )
    
    # Estilo para cabeçalho
    header_style = ParagraphStyle(
        'Header',
        parent=styles['Normal'],
        fontSize=12,
        spaceAfter=12,
        alignment=TA_LEFT
    )
    
    # Estilo para o texto do laudo
    report_style = ParagraphStyle(
        'Report',
        parent=styles['Normal'],
        fontSize=11,
        spaceAfter=12,
        alignment=TA_JUSTIFY,
        leftIndent=0.5*inch,
        rightIndent=0.5*inch
    )
    
    # Conteúdo do PDF
    story = []
    
    # Título
    story.append(Paragraph("LAUDO RADIOLÓGICO", title_style))
    story.append(Spacer(1, 20))
    
    # Informações do exame
    exam_info = [
        ["Paciente:", exam_data.get('patient_name', 'N/A')],
        ["CPF:", exam_data.get('patient_cpf', 'N/A')],
        ["Tipo de Exame:", exam_data.get('exam_type', 'N/A')],
        ["Data do Exame:", format_date(exam_data.get('created_at'))],
        ["Descrição Clínica:", exam_data.get('clinical_description', 'N/A')]
    ]
    
    exam_table = Table(exam_info, colWidths=[2*inch, 4*inch])
    exam_table.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (0, -1), colors.lightgrey),
        ('TEXTCOLOR', (0, 0), (-1, -1), colors.black),
        ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
        ('FONTNAME', (0, 0), (0, -1), 'Helvetica-Bold'),
        ('FONTSIZE', (0, 0), (-1, -1), 10),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 12),
        ('BACKGROUND', (1, 0), (1, -1), colors.beige),
        ('GRID', (0, 0), (-1, -1), 1, colors.black)
    ]))
    
    story.append(exam_table)
    story.append(Spacer(1, 20))
    
    # Laudo médico
    story.append(Paragraph("LAUDO MÉDICO", header_style))
    story.append(Spacer(1, 10))
    
    # Dividir o texto do laudo em parágrafos
    report_text = report_data.get('report_text', '')
    paragraphs = report_text.split('\n\n')
    
    for para in paragraphs:
        if para.strip():
            story.append(Paragraph(para.strip(), report_style))
            story.append(Spacer(1, 6))
    
    story.append(Spacer(1, 30))
    
    # Informações do médico
    doctor_info = [
        ["Médico Responsável:", doctor_data.get('full_name', 'N/A')],
        ["Data do Laudo:", format_date(report_data.get('report_completed_at'))],
        ["Versão:", str(report_data.get('version', 1))]
    ]
    
    doctor_table = Table(doctor_info, colWidths=[2*inch, 4*inch])
    doctor_table.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (0, -1), colors.lightblue),
        ('TEXTCOLOR', (0, 0), (-1, -1), colors.black),
        ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
        ('FONTNAME', (0, 0), (0, -1), 'Helvetica-Bold'),
        ('FONTSIZE', (0, 0), (-1, -1), 10),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 12),
        ('BACKGROUND', (1, 0), (1, -1), colors.lightgrey),
        ('GRID', (0, 0), (-1, -1), 1, colors.black)
    ]))
    
    story.append(doctor_table)
    
    # Rodapé
    story.append(Spacer(1, 20))
    footer_text = f"Documento gerado em {datetime.now().strftime('%d/%m/%Y às %H:%M')}"
    story.append(Paragraph(footer_text, styles['Normal']))
    
    # Construir PDF
    doc.build(story)
    buffer.seek(0)
    
    return buffer.getvalue()

def format_date(date_str: str) -> str:
    """Formata uma string de data ISO para formato brasileiro"""
    if not date_str:
        return 'N/A'
    
    try:
        dt = datetime.fromisoformat(date_str.replace('Z', '+00:00'))
        return dt.strftime('%d/%m/%Y às %H:%M')
    except:
        return date_str
