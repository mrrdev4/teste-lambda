from datetime import datetime
from typing import Optional

"""
Utilitários para extração de informações dos arquivos Arbor
"""

def extract_arbor_info(arbor_content: str, filename: str, when: str) -> dict:
    """
    Extrai informações do arquivo Arbor
    
    Args:
        arbor_content: Conteúdo completo do arquivo Arbor
        filename: Nome do arquivo
        
    Returns:
        Dict com token, when, rows
    """
    lines = arbor_content.strip().split('\n')
    body_lines = [ln for ln in lines if ln.startswith('D|')]
    
    if not body_lines or len(body_lines) <= 0:
        raise ValueError("Arquivo Arbor inválido - corpo não encontrado")
    
    return {
        'token': filename,
        'when': when,
        'rows': len(body_lines)
    }
