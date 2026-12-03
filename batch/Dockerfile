# Imagem base Python slim (menor e mais segura)
FROM python:3.11-slim

# Metadados para documentação
LABEL maintainer="oi-hub"
LABEL description="AWS Batch job para processamento CNAB 240"

# Diretório de trabalho dentro do container
WORKDIR /app

# Instalar dependência essencial (boto3 para AWS S3/Batch)
RUN pip install --no-cache-dir --upgrade pip && \
    pip install --no-cache-dir boto3>=1.34.0

# Copiar arquivos Python da pasta atual (batch/)
COPY batch/cnab_generator.py .
COPY batch/cnab_batch_process.py .
COPY batch/save_to_dynamodb.py .
COPY batch/arbor_utils.py .
COPY batch/hub_update_tables.py .

# Comando executado quando container inicia
CMD ["python", "cnab_batch_process.py"]
