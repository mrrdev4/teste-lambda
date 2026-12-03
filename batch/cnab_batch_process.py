import os
import sys
import tempfile
from datetime import datetime
from pathlib import Path

import boto3
from cnab_generator import generate_cnab_240
from hub_update_tables import save_hub_tables_batch
from save_to_dynamodb import save_to_dynamodb


def _iso(dt: datetime) -> str:
    return dt.strftime("%Y-%m-%dT%H:%M:%S.%f")[:-3] + "Z"


def main():
    # Variáveis de ambiente
    s3_bucket = os.getenv("S3_BUCKET")
    s3_key = os.getenv("S3_KEY")

    # Prefixos
    remessa_prefix = "esales/remessa/"
    processed_prefix = "arbor/processed/"

    # Validação de variáveis de ambiente
    if not s3_bucket or not s3_key:
        print("Erro: As variáveis S3_BUCKET e S3_KEY devem ser informadas")
        sys.exit(1)

    try:
        # Iniciando processamento CNAB
        s3_client = boto3.client("s3")

        # Baixando arquivo de origem
        with tempfile.NamedTemporaryFile(delete=False, suffix=".txt") as temp_input:
            s3_client.download_file(s3_bucket, s3_key, temp_input.name)

        try:
            with open(temp_input.name, "r", encoding="utf-8") as f:
                origin_content = f.read()
        except UnicodeDecodeError:
            # CNAB geralmente não é UTF-8
            with open(temp_input.name, "r", encoding="latin-1") as f:
                origin_content = f.read()

        print(f"Arquivo baixado em s3://{s3_bucket}/{s3_key}")

        # Inserindo no DynamoDB
        when = _iso(datetime.utcnow())
        save_to_dynamodb(origin_content, s3_key, when)

        # Gerando arquivo CNAB 240
        cnab_content, transact_items = generate_cnab_240(origin_content, when)

        # Preparando nome do arquivo
        timestamp = datetime.strptime(
            when.rstrip("Z"), "%Y-%m-%dT%H:%M:%S.%f"
        ).strftime("%Y%m%d_%H%M%S")
        filename = Path(s3_key).stem
        cnab_filename = f"CNAB_240_{filename}_{timestamp}.txt"
        cnab_output_key = f"{remessa_prefix}{cnab_filename}"

        # Fazendo upload do CNAB
        with tempfile.NamedTemporaryFile(
            mode="w", delete=False, suffix=".txt"
        ) as temp_output:
            temp_output.write(cnab_content)
            temp_output.flush()
            s3_client.upload_file(
                temp_output.name,
                s3_bucket,
                cnab_output_key,
                ExtraArgs={"ContentType": "text/plain"},
            )
        print(f"Arquivo CNAB gerado em s3://{s3_bucket}/{cnab_output_key}")

        # Salvando nas tabelas do HUB
        save_hub_tables_batch(transact_items, filename, cnab_filename, when)

        # Movendo arquivo original para processed
        processed_key = f"{processed_prefix}{Path(s3_key).name}"
        s3_client.copy_object(
            CopySource={"Bucket": s3_bucket, "Key": s3_key},
            Bucket=s3_bucket,
            Key=processed_key,
        )
        s3_client.delete_object(Bucket=s3_bucket, Key=s3_key)

        print(f"Arquivo Arbor movido para s3://{s3_bucket}/{processed_key}")
        sys.exit(0)

    except Exception as e:
        print(f"Erro durante o processamento: {str(e)}")
        import traceback

        traceback.print_exc()
        sys.exit(1)

    finally:
        for temp_file in [f for f in os.listdir("/tmp") if f.startswith("tmp")]:
            try:
                os.unlink(f"/tmp/{temp_file}")
            except:
                pass


if __name__ == "__main__":
    main()
