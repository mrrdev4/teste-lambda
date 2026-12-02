from arbor_utils import extract_arbor_info
from pathlib import Path
import boto3
import os

def save_to_dynamodb(origin_content: str, s3_key: str, when: str) -> bool:
    """Salva registro no DynamoDB"""
    try:
        # Preparando nome do arquivo
        filename = Path(s3_key).name
        
        # Preparando nome da tabela
        table_name = f'bolecode-batch-info-{os.getenv("AWS_ENV", "dev")}'
        
        # Extração do header do arquivo
        arbor_info = extract_arbor_info(origin_content, filename, when)
        
        # Inserindo no DynamoDB
        dynamodb = boto3.resource('dynamodb')
        table = dynamodb.Table(table_name)
        
        table.put_item(Item=arbor_info)
        print(f"Registro {arbor_info['token']} inserido na tabela")
        return True
    except Exception as e:
        print(f"Erro ao inserir registro na tabela: {e}")
        return False