import os
import sys
from unittest.mock import Mock, mock_open, patch

import pytest
from moto import mock_s3

sys.path.append(os.path.join(os.path.dirname(__file__), "..", "batch"))
from cnab_batch_process import main


class TestCnabBatchProcess:
    """Testes para o processamento CNAB em batch"""

    @pytest.fixture
    def mock_env_vars(self):
        """Mock das variáveis de ambiente necessárias"""
        return {"S3_BUCKET": "test-bucket", "S3_KEY": "arbor/to_process/test-file.txt"}

    @patch.dict(
        os.environ,
        {"S3_BUCKET": "test-bucket", "S3_KEY": "arbor/to_process/test-file.txt"},
    )
    @patch("cnab_batch_process.boto3.client")
    @patch("cnab_batch_process.generate_cnab_240")
    @patch("cnab_batch_process.tempfile.NamedTemporaryFile")
    def test_main_success_flow(
        self, mock_temp_file, mock_generate_cnab, mock_boto3_client
    ):
        """Teste do fluxo completo de sucesso"""
        mock_s3_client = Mock()
        mock_boto3_client.return_value = mock_s3_client
        mock_temp_input = Mock()
        mock_temp_input.name = "/tmp/test_input.txt"
        mock_temp_output = Mock()
        mock_temp_output.name = "/tmp/test_output.txt"
        mock_temp_file.side_effect = [mock_temp_input, mock_temp_output]
        original_content = "linha1\nlinha2\nlinha3"
        cnab_content = "CNAB240_linha1\nCNAB240_linha2"
        with patch("builtins.open", mock_open(read_data=original_content)):
            mock_generate_cnab.return_value = cnab_content
            main()
            mock_s3_client.download_file.assert_called_once_with(
                "test-bucket", "arbor/to_process/test-file.txt", "/tmp/test_input.txt"
            )
            mock_generate_cnab.assert_called_once_with(original_content)
            mock_s3_client.upload_file.assert_called_once()
            upload_call = mock_s3_client.upload_file.call_args
            assert upload_call[0][0] == "/tmp/test_output.txt"
            assert upload_call[0][1] == "test-bucket"
            assert "esales/remessa/CNAB_240_test-file_" in upload_call[0][2]
            mock_s3_client.copy_object.assert_called_once()
            copy_call = mock_s3_client.copy_object.call_args
            assert copy_call[1]["CopySource"] == {
                "Bucket": "test-bucket",
                "Key": "arbor/to_process/test-file.txt",
            }
            assert copy_call[1]["Bucket"] == "test-bucket"
            assert copy_call[1]["Key"] == "arbor/processed/test-file.txt"
            mock_s3_client.delete_object.assert_called_once_with(
                Bucket="test-bucket", Key="arbor/to_process/test-file.txt"
            )

    def test_main_missing_env_vars(self):
        """Teste com variáveis de ambiente ausentes"""
        with patch.dict(os.environ, {}, clear=True):
            with pytest.raises(SystemExit) as exc_info:
                main()
            assert exc_info.value.code == 1

    @patch.dict(
        os.environ,
        {"S3_BUCKET": "test-bucket", "S3_KEY": "arbor/to_process/test-file.txt"},
    )
    @patch("cnab_batch_process.boto3.client")
    def test_main_s3_download_error(self, mock_boto3_client):
        """Teste de erro no download do S3"""
        mock_s3_client = Mock()
        mock_s3_client.download_file.side_effect = Exception("S3 download failed")
        mock_boto3_client.return_value = mock_s3_client
        with pytest.raises(SystemExit) as exc_info:
            main()
        assert exc_info.value.code == 1

    @patch.dict(
        os.environ,
        {"S3_BUCKET": "test-bucket", "S3_KEY": "arbor/to_process/test-file.txt"},
    )
    @patch("cnab_batch_process.boto3.client")
    @patch("cnab_batch_process.generate_cnab_240")
    @patch("cnab_batch_process.tempfile.NamedTemporaryFile")
    def test_main_cnab_generation_error(
        self, mock_temp_file, mock_generate_cnab, mock_boto3_client
    ):
        """Teste de erro na geração do CNAB"""
        mock_s3_client = Mock()
        mock_boto3_client.return_value = mock_s3_client
        mock_temp_input = Mock()
        mock_temp_input.name = "/tmp/test_input.txt"
        mock_temp_file.return_value = mock_temp_input
        mock_generate_cnab.side_effect = Exception("CNAB generation failed")
        with patch("builtins.open", mock_open(read_data="test content")):
            with pytest.raises(SystemExit) as exc_info:
                main()
            assert exc_info.value.code == 1

    @patch.dict(
        os.environ,
        {
            "S3_BUCKET": "test-bucket",
            "S3_KEY": "arbor/to_process/arquivo-com-acentos.txt",
        },
    )
    @patch("cnab_batch_process.boto3.client")
    @patch("cnab_batch_process.generate_cnab_240")
    @patch("cnab_batch_process.tempfile.NamedTemporaryFile")
    def test_main_filename_handling(
        self, mock_temp_file, mock_generate_cnab, mock_boto3_client
    ):
        """Teste do tratamento de nomes de arquivo"""
        mock_s3_client = Mock()
        mock_boto3_client.return_value = mock_s3_client
        mock_temp_input = Mock()
        mock_temp_input.name = "/tmp/test_input.txt"
        mock_temp_output = Mock()
        mock_temp_output.name = "/tmp/test_output.txt"
        mock_temp_file.side_effect = [mock_temp_input, mock_temp_output]
        mock_generate_cnab.return_value = "CNAB content"

        with patch("builtins.open", mock_open(read_data="test")):
            main()
            upload_call = mock_s3_client.upload_file.call_args
            cnab_key = upload_call[0][2]
            assert "CNAB_240_arquivo-com-acentos_" in cnab_key
            assert cnab_key.startswith("esales/remessa/")
            copy_call = mock_s3_client.copy_object.call_args
            processed_key = copy_call[1]["Key"]
            assert processed_key == "arbor/processed/arquivo-com-acentos.txt"

    @patch("cnab_batch_process.os.listdir")
    @patch("cnab_batch_process.os.unlink")
    def test_cleanup_temp_files(self, mock_unlink, mock_listdir):
        """Teste da limpeza de arquivos temporários"""
        mock_listdir.return_value = ["tmp123abc", "tmp456def", "other_file"]
        with patch.dict(os.environ, {}):
            main()
            mock_listdir.assert_called_with("/tmp")
            assert mock_unlink.call_count == 2
            mock_unlink.assert_any_call("/tmp/tmp123abc")
            mock_unlink.assert_any_call("/tmp/tmp456def")

    @patch.dict(
        os.environ, {"S3_BUCKET": "test-bucket", "S3_KEY": "arbor/to_process/test.txt"}
    )
    @patch("cnab_batch_process.datetime")
    def test_timestamp_generation(self, mock_datetime):
        """Teste da geração de timestamp para nome do arquivo"""
        mock_datetime.now.return_value.strftime.return_value = "20240315_143022"
        with patch("cnab_batch_process.boto3.client"), patch(
            "cnab_batch_process.generate_cnab_240"
        ), patch("cnab_batch_process.tempfile.NamedTemporaryFile"), patch(
            "builtins.open", mock_open(read_data="test")
        ):
            main()
            mock_datetime.now.assert_called()
            mock_datetime.now.return_value.strftime.assert_called_with("%Y%m%d_%H%M%S")
