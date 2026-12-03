import os
import runpy
from unittest.mock import MagicMock, patch

import cnab_batch_process as proc
import pytest

ITEMS = [{"token": "t"}]


@pytest.fixture
def env(monkeypatch):
    monkeypatch.setenv("S3_BUCKET", "bkt")
    monkeypatch.setenv("S3_KEY", "arbor/to_process/file.txt")


@pytest.fixture
def tmp(tmp_path, monkeypatch):
    """Isola tempfile para não tocar em /tmp compartilhado."""
    monkeypatch.setattr(proc.tempfile, "tempdir", str(tmp_path))
    return tmp_path


def _s3(content: bytes):
    s3 = MagicMock()

    def download(bucket, key, dest):
        with open(dest, "wb") as fh:
            fh.write(content)

    s3.download_file.side_effect = download
    return s3


def _run(s3, **patches):
    with patch("cnab_batch_process.boto3.client", return_value=s3), patch(
        "cnab_batch_process.save_to_dynamodb"
    ) as save_ddb, patch(
        "cnab_batch_process.generate_cnab_240", return_value=("CNAB", ITEMS)
    ) as gen, patch(
        "cnab_batch_process.save_hub_tables_batch"
    ) as save_hub, patch(
        "cnab_batch_process.os.listdir", return_value=patches.get("listing", [])
    ), patch(
        "cnab_batch_process.os.unlink", side_effect=patches.get("unlink")
    ) as unlink:
        with pytest.raises(SystemExit) as exc:
            proc.main()
    return exc.value.code, save_ddb, gen, save_hub, unlink


def test_iso():
    from datetime import datetime

    assert (
        proc._iso(datetime(2025, 1, 2, 3, 4, 5, 678000)) == "2025-01-02T03:04:05.678Z"
    )


def test_missing_env(monkeypatch):
    monkeypatch.delenv("S3_BUCKET", raising=False)
    monkeypatch.delenv("S3_KEY", raising=False)
    with patch("cnab_batch_process.os.listdir", return_value=[]):
        with pytest.raises(SystemExit) as exc:
            proc.main()
    assert exc.value.code == 1


def test_success_flow(env, tmp):
    s3 = _s3("conteúdo".encode("utf-8"))
    code, save_ddb, gen, save_hub, _ = _run(s3)
    assert code == 0
    assert save_ddb.call_args.args[0] == "conteúdo"
    up = s3.upload_file.call_args
    assert up.args[1] == "bkt" and up.args[2].startswith(
        "esales/remessa/CNAB_240_file_"
    )
    assert up.kwargs["ExtraArgs"] == {"ContentType": "text/plain"}
    assert save_hub.call_args.args[0] == ITEMS and save_hub.call_args.args[1] == "file"
    s3.copy_object.assert_called_once_with(
        CopySource={"Bucket": "bkt", "Key": "arbor/to_process/file.txt"},
        Bucket="bkt",
        Key="arbor/processed/file.txt",
    )
    s3.delete_object.assert_called_once_with(
        Bucket="bkt", Key="arbor/to_process/file.txt"
    )


def test_latin1_fallback(env, tmp):
    s3 = _s3("ação".encode("latin-1"))
    code, save_ddb, *_ = _run(s3)
    assert code == 0
    assert save_ddb.call_args.args[0] == "ação"


def test_error_returns_exit_1_and_cleanup(env, tmp):
    s3 = _s3(b"x")
    s3.upload_file.side_effect = RuntimeError("boom")
    code, _, _, save_hub, unlink = _run(s3, listing=["tmpabc", "other"])
    assert code == 1
    save_hub.assert_not_called()
    unlink.assert_called_once_with("/tmp/tmpabc")


def test_cleanup_ignores_unlink_errors(env, tmp):
    s3 = _s3(b"x")
    code, *_ = _run(s3, listing=["tmpabc"], unlink=OSError("nope"))
    assert code == 0


def test_script_entrypoint(monkeypatch):
    monkeypatch.delenv("S3_BUCKET", raising=False)
    monkeypatch.delenv("S3_KEY", raising=False)
    path = os.path.join(
        os.path.dirname(__file__), "..", "batch", "cnab_batch_process.py"
    )
    with patch("os.listdir", return_value=[]):
        with pytest.raises(SystemExit) as exc:
            runpy.run_path(path, run_name="__main__")
    assert exc.value.code == 1
