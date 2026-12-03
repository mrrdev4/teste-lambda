import json
import os
import sys
from unittest.mock import Mock, patch

import pytest

sys.path.append(os.path.join(os.path.dirname(__file__), "..", "lambda"))
from cnab_batch_trigger import lambda_handler


class TestCnabBatchTrigger:
    """Testes para o Lambda trigger do processamento CNAB"""

    @pytest.fixture
    def s3_event(self):
        """Mock de evento S3 para testes"""
        return {
            "Records": [
                {
                    "s3": {
                        "bucket": {"name": "test-bucket"},
                        "object": {"key": "arbor/to_process/test-file.txt"},
                    }
                }
            ]
        }

    @pytest.fixture
    def context(self):
        """Mock do contexto Lambda"""
        context = Mock()
        context.aws_request_id = "test-request-id"
        context.function_name = "test-function"
        return context

    @patch("cnab_batch_trigger.boto3.client")
    def test_lambda_handler_success(self, mock_boto3_client, s3_event, context):
        """Teste de sucesso do lambda handler"""
        mock_batch_client = Mock()
        mock_batch_client.submit_job.return_value = {
            "jobId": "test-job-id-123",
            "jobName": "cnab-process-1234567890",
        }
        mock_boto3_client.return_value = mock_batch_client
        result = lambda_handler(s3_event, context)
        assert result["statusCode"] == 200
        body = json.loads(result["body"])
        assert body["message"] == "Processados 1 arquivos"
        assert len(body["results"]) == 1
        assert body["results"][0]["status"] == "submitted"
        assert body["results"][0]["jobId"] == "test-job-id-123"
        assert (
            body["results"][0]["file"]
            == "s3://test-bucket/arbor/to_process/test-file.txt"
        )
        mock_batch_client.submit_job.assert_called_once()
        call_args = mock_batch_client.submit_job.call_args
        assert call_args[1]["jobQueue"] == "cnab-processing-queue"
        assert call_args[1]["jobDefinition"] == "cnab-processing-job"
        assert call_args[1]["containerOverrides"]["environment"] == [
            {"name": "S3_BUCKET", "value": "test-bucket"},
            {"name": "S3_KEY", "value": "arbor/to_process/test-file.txt"},
        ]

    @patch("cnab_batch_trigger.boto3.client")
    def test_lambda_handler_batch_error(self, mock_boto3_client, s3_event, context):
        """Teste de erro no AWS Batch"""
        mock_batch_client = Mock()
        mock_batch_client.submit_job.side_effect = Exception("Batch service error")
        mock_boto3_client.return_value = mock_batch_client
        result = lambda_handler(s3_event, context)
        assert result["statusCode"] == 200
        body = json.loads(result["body"])
        assert body["message"] == "Processados 1 arquivos"
        assert len(body["results"]) == 1
        assert body["results"][0]["status"] == "failed"
        assert "Batch service error" in body["results"][0]["error"]
        result = lambda_handler(s3_event, context)
        assert result["statusCode"] == 200
        body = json.loads(result["body"])
        assert body["message"] == "Processados 1 arquivos"
        assert len(body["results"]) == 1
        assert body["results"][0]["status"] == "failed"
        assert "Batch service error" in body["results"][0]["error"]

    @patch("cnab_batch_trigger.boto3.client")
    def test_lambda_handler_multiple_files(self, mock_boto3_client, context):
        """Teste com múltiplos arquivos no evento S3"""
        multi_file_event = {
            "Records": [
                {
                    "s3": {
                        "bucket": {"name": "test-bucket"},
                        "object": {"key": "arbor/to_process/file1.txt"},
                    }
                },
                {
                    "s3": {
                        "bucket": {"name": "test-bucket"},
                        "object": {"key": "arbor/to_process/file2.txt"},
                    }
                },
            ]
        }

        mock_batch_client = Mock()
        mock_batch_client.submit_job.return_value = {
            "jobId": "test-job-id",
            "jobName": "cnab-process-123",
        }
        mock_boto3_client.return_value = mock_batch_client
        result = lambda_handler(multi_file_event, context)
        assert result["statusCode"] == 200
        body = json.loads(result["body"])
        assert body["message"] == "Processados 2 arquivos"
        assert len(body["results"]) == 2
        assert mock_batch_client.submit_job.call_count == 2

    @patch.dict(
        os.environ,
        {"BATCH_JOB_QUEUE": "custom-queue", "BATCH_JOB_DEFINITION": "custom-job-def"},
    )
    @patch("cnab_batch_trigger.boto3.client")
    def test_lambda_handler_custom_env_vars(self, mock_boto3_client, s3_event, context):
        """Teste com variáveis de ambiente customizadas"""
        mock_batch_client = Mock()
        mock_batch_client.submit_job.return_value = {
            "jobId": "test-job-id",
            "jobName": "cnab-process-123",
        }
        mock_boto3_client.return_value = mock_batch_client
        lambda_handler(s3_event, context)
        call_args = mock_batch_client.submit_job.call_args
        assert call_args[1]["jobQueue"] == "custom-queue"
        assert call_args[1]["jobDefinition"] == "custom-job-def"

    def test_url_decode_in_key(self):
        """Teste de decodificação de URL na chave S3"""
        event_with_encoded_key = {
            "Records": [
                {
                    "s3": {
                        "bucket": {"name": "test-bucket"},
                        "object": {"key": "arbor/to_process/file%20with%20spaces.txt"},
                    }
                }
            ]
        }

        with patch("cnab_batch_trigger.boto3.client") as mock_boto3_client:
            mock_batch_client = Mock()
            mock_batch_client.submit_job.return_value = {
                "jobId": "test-job-id",
                "jobName": "cnab-process-123",
            }
            mock_boto3_client.return_value = mock_batch_client
            call_args = mock_batch_client.submit_job.call_args
            s3_key_env = next(
                env
                for env in call_args[1]["containerOverrides"]["environment"]
                if env["name"] == "S3_KEY"
            )
            assert s3_key_env["value"] == "arbor/to_process/file with spaces.txt"
