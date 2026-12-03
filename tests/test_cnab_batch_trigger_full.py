import json
import os
import runpy
from unittest.mock import MagicMock, patch

import cnab_batch_trigger as trg

EVENT = {
    "Records": [
        {
            "s3": {
                "bucket": {"name": "bkt"},
                "object": {"key": "arbor/to_process/a%20b.txt"},
            }
        }
    ]
}


def test_handler_success(monkeypatch):
    monkeypatch.setenv("BATCH_JOB_QUEUE", "q")
    monkeypatch.setenv("BATCH_JOB_DEFINITION", "d")
    monkeypatch.setenv("AWS_ENV", "hom")
    client = MagicMock()
    client.submit_job.return_value = {"jobId": "j1"}
    with patch("cnab_batch_trigger.boto3.client", return_value=client):
        out = trg.lambda_handler(EVENT, None)
    res = json.loads(out["body"])["results"][0]
    assert (
        res["status"] == "submitted"
        and res["file"] == "s3://bkt/arbor/to_process/a b.txt"
    )
    kw = client.submit_job.call_args.kwargs
    assert kw["jobQueue"] == "q" and kw["jobDefinition"] == "d"
    env = {e["name"]: e["value"] for e in kw["containerOverrides"]["environment"]}
    assert env == {
        "S3_BUCKET": "bkt",
        "S3_KEY": "arbor/to_process/a b.txt",
        "AWS_ENV": "hom",
    }


def test_handler_defaults(monkeypatch):
    for v in ("BATCH_JOB_QUEUE", "BATCH_JOB_DEFINITION", "AWS_ENV"):
        monkeypatch.delenv(v, raising=False)
    client = MagicMock()
    client.submit_job.return_value = {"jobId": "j1"}
    with patch("cnab_batch_trigger.boto3.client", return_value=client):
        trg.lambda_handler(EVENT, None)
    assert client.submit_job.call_args.kwargs["jobQueue"] == "cnab-processing-queue"


def test_handler_failure():
    client = MagicMock()
    client.submit_job.side_effect = RuntimeError("fail")
    with patch("cnab_batch_trigger.boto3.client", return_value=client):
        out = trg.lambda_handler(EVENT, None)
    res = json.loads(out["body"])["results"][0]
    assert res["status"] == "failed" and res["error"] == "fail"


def test_main_block_debug_event(capsys):
    """O bloco __main__ (debug local) mocka boto3; o jobId resultante é um MagicMock, que json.dumps
    não serializa. Substituímos json.dumps apenas para exercitar o fluxo de debug."""
    path = os.path.join(
        os.path.dirname(__file__), "..", "lambda", "cnab_batch_trigger.py"
    )
    with patch("json.dumps", return_value="{}"):
        runpy.run_path(path, run_name="__main__")
    assert "Resultado" in capsys.readouterr().out
