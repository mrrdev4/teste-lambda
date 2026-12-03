from datetime import datetime
from unittest.mock import MagicMock, patch

import hub_update_tables as hut


def _content(**over):
    base = {
        "token": "tok",
        "id_faturamento": "123",
        "numero_documento_cliente": "doc",
        "item_boleto": "00001500#x&y",
        "dt_expiracao": "20250110120000",
        "validade": "5",
        "request_row": "R",
        "cnab_row": "C",
    }
    base.update(over)
    return base


def test_table_name(monkeypatch):
    monkeypatch.setenv("AWS_ENV", "hom")
    assert hut._table_name("t") == "t-hom"
    monkeypatch.delenv("AWS_ENV")
    assert hut._table_name("t") == "t-dev"


def test_iso():
    assert hut._iso(datetime(2025, 1, 2, 3, 4, 5, 678000)) == "2025-01-02T03:04:05.678Z"


def test_parse_dt_valid_and_invalid():
    assert hut._parse_dt_yyyymmddhhmmss("20250110120000") == datetime(
        2025, 1, 10, 12, 0, 0
    )
    assert isinstance(hut._parse_dt_yyyymmddhhmmss("bad"), datetime)


def test_add_days():
    base = datetime(2025, 1, 1)
    assert hut._add_days(base, "5") == datetime(2025, 1, 6)
    assert hut._add_days(base, " ") == base
    assert hut._add_days(base, "x") == base


def test_extract_value():
    assert hut._extract_value_from_item_boleto("") == "0"
    assert hut._extract_value_from_item_boleto("R$ 15,00#a&b") == "1500"
    assert hut._extract_value_from_item_boleto("abc") == "0"
    assert hut._extract_value_from_item_boleto(None) == "0"
    assert hut._extract_value_from_item_boleto(123) == "0"  # AttributeError tratado


def test_build_bolecode_request_status():
    item = hut._build_bolecode_request_status("tok", _content(), "f", "cf", "W")
    assert item["gatewayIdPix"] == {"S": "santander|tok"}
    assert item["gatewayIdBoleto"] == {"S": "santander|123"}
    assert item["originId"] == {"S": "arbor|123"}
    assert item["value"] == {"S": "00001500"}
    assert item["validUntil"] == {"S": "2025-01-15T12:00:00.000Z"}
    assert item["cnabRequestRow"] == {"S": "C"}


def test_build_boleto_request_status():
    item = hut._build_boleto_request_status(_content(), "f", "cf", "W")
    assert item["expire"] == {"S": "2025-01-10T12:00:00"}
    assert item["yourNumber"] == {"S": "123"}
    assert item["arborRequestFilename"] == {"S": "f"}


def test_build_pix_request_status():
    item = hut._build_pix_request_status("tok", _content(), "f", "cf", "W")
    assert item["gatewayId"] == {"S": "santander|tok"}
    assert item["cnabRequestFilename"] == {"S": "cf"}


def test_build_update_expression():
    out = hut._build_update_expression({"a": {"S": "1"}})
    assert out["UpdateExpression"] == "SET #a = :a"
    assert out["ExpressionAttributeNames"] == {"#a": "a"}
    assert out["ExpressionAttributeValues"] == {":a": {"S": "1"}}


def test_transact_write_chunk_ok_and_error(capsys):
    client = MagicMock()
    with patch("hub_update_tables.boto3.client", return_value=client):
        hut._transact_write_chunk([1])
    client.transact_write_items.assert_called_once_with(TransactItems=[1])
    client.transact_write_items.side_effect = RuntimeError("boom")
    with patch("hub_update_tables.boto3.client", return_value=client):
        hut._transact_write_chunk([1])
    assert "boom" in capsys.readouterr().out


def test_save_hub_tables_batch_chunks():
    items = [_content(token=f"t{i}") for i in range(9)]  # 27 updates
    with patch("hub_update_tables._transact_write_chunk") as chunk:
        hut.save_hub_tables_batch(items, "f", "cf", "W")
    assert [len(c.args[0]) for c in chunk.call_args_list] == [25, 2]
    first = chunk.call_args_list[0].args[0][0]["Update"]
    assert first["TableName"] == "bolecode-request-status-dev"
    assert first["Key"] == {"token": {"S": "t0"}}


def test_save_hub_tables_batch_empty_and_missing_token():
    with patch("hub_update_tables._transact_write_chunk") as chunk:
        hut.save_hub_tables_batch([], "f", "cf", "W")
        chunk.assert_not_called()
        hut.save_hub_tables_batch([{}], "f", "cf", "W")
    assert chunk.call_args.args[0][0]["Update"]["Key"] == {"token": {"S": ""}}
