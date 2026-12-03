import json
import os
import time
from urllib.parse import unquote_plus

import boto3


def lambda_handler(event, context):
    batch_client = boto3.client("batch")
    job_queue = os.environ.get("BATCH_JOB_QUEUE", "cnab-processing-queue")
    job_definition = os.environ.get("BATCH_JOB_DEFINITION", "cnab-processing-job")
    aws_env = os.environ.get("AWS_ENV", "dev")
    results = []
    for record in event["Records"]:
        try:
            bucket = record["s3"]["bucket"]["name"]
            key = unquote_plus(record["s3"]["object"]["key"])
            print(f"Processando arquivo: s3://{bucket}/{key}")
            timestamp = int(time.time())
            job_name = f"cnab-process-{timestamp}"
            response = batch_client.submit_job(
                jobName=job_name,
                jobQueue=job_queue,
                jobDefinition=job_definition,
                containerOverrides={
                    "environment": [
                        {"name": "S3_BUCKET", "value": bucket},
                        {"name": "S3_KEY", "value": key},
                        {"name": "AWS_ENV", "value": aws_env},
                    ]
                },
            )
            job_id = response["jobId"]
            print(f"Job {job_name} submetido com sucesso: {job_id}")
            results.append(
                {
                    "file": f"s3://{bucket}/{key}",
                    "jobId": job_id,
                    "jobName": job_name,
                    "status": "submitted",
                }
            )

        except Exception as e:
            print(f"Erro ao processar {key}: {str(e)}")
            results.append(
                {"file": f"s3://{bucket}/{key}", "error": str(e), "status": "failed"}
            )

    return {
        "statusCode": 200,
        "body": json.dumps(
            {"message": f"Processados {len(results)} arquivos", "results": results},
            indent=2,
        ),
    }


if __name__ == "__main__":
    # Evento de teste para debug local
    test_event = {
        "Records": [
            {
                "s3": {
                    "bucket": {"name": "bolecode-batch-dev"},
                    "object": {"key": "arbor/to_process/test.txt"},
                }
            }
        ]
    }

    class MockContext:
        def __init__(self):
            self.function_name = "test"

    # Mock do boto3 para não fazer chamadas reais
    import unittest.mock

    with unittest.mock.patch("boto3.client"):
        result = lambda_handler(test_event, MockContext())
        print(f"Resultado: {result}")
