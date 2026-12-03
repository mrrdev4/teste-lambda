from unittest.mock import MagicMock, patch

import save_to_dynamodb as mod


def test_save_success(monkeypatch):
    monkeypatch.setenv("AWS_ENV", "hom")
    table = MagicMock()
    ddb = MagicMock()
    ddb.Table.return_value = table
    with patch("save_to_dynamodb.boto3.resource", return_value=ddb):
        assert mod.save_to_dynamodb("D|1\n", "arbor/to_process/f.txt", "W") is True
    ddb.Table.assert_called_once_with("bolecode-batch-info-hom")
    table.put_item.assert_called_once_with(
        Item={"token": "f.txt", "when": "W", "rows": 1}
    )


def test_save_default_env(monkeypatch):
    monkeypatch.delenv("AWS_ENV", raising=False)
    ddb = MagicMock()
    with patch("save_to_dynamodb.boto3.resource", return_value=ddb):
        mod.save_to_dynamodb("D|1", "f.txt", "W")
    ddb.Table.assert_called_once_with("bolecode-batch-info-dev")


def test_save_returns_false_on_invalid_content(capsys):
    assert mod.save_to_dynamodb("no body", "f.txt", "W") is False
    assert "Erro" in capsys.readouterr().out
