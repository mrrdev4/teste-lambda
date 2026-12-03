import os
import uuid
from datetime import datetime, timedelta
from typing import Any, Dict, List

import boto3


def _table_name(base: str) -> str:
    env = os.getenv("AWS_ENV", "dev")
    return f"{base}-{env}"


def _iso(dt: datetime) -> str:
    return dt.strftime("%Y-%m-%dT%H:%M:%S.%f")[:-3] + "Z"


def _parse_dt_yyyymmddhhmmss(s: str) -> datetime:
    try:
        return datetime.strptime(s, "%Y%m%d%H%M%S")
    except Exception:
        return datetime.utcnow()


def _add_days(dt: datetime, days_str: str) -> datetime:
    try:
        days = int(days_str.strip() or "0")
    except Exception:
        days = 0
    return dt + timedelta(days=days)


def _extract_value_from_item_boleto(item_boleto: str) -> str:
    if not item_boleto:
        return "0"
    try:
        first = item_boleto.split("&", 1)[0]
        value_part = first.split("#", 1)[0]
        digits = "".join(ch for ch in value_part if ch.isdigit())
        return digits or "0"
    except Exception:
        return "0"


# def _build_bolecode_request(content: Dict[str, Any], when: str) -> Dict[str, Any]:
#     our_number = content.get('id_faturamento', '')
#     row = content.get('request_row', '')

#     return {
#         'createdAt': {'S': when},
#         'document': {'S': content.get('numero_documento_cliente', '')},
#         'originId':  {'S': f"arbor|{our_number}"},
#         'requestAsync': {'S': 'false'},
#         'requestGatewayBoleto': {'S': "default" },
#         'requestGatewayPix': {'S': "default" },
#         'requestId': {'S': our_number},
#         'requestOrigin': {'S': 'arbor'},
#         'requestPriority': {'S': 'true'},
#         'updatedAt': {'S': when},
#         'validateDate': {'S': when},
#         'validateRequest': {'S': row},
#         'validateResponse': "[]",
#         'validateStatus': "valid"
#     }


def _build_bolecode_request_status(
    token: str, content: Dict[str, Any], filename: str, cnab_filename: str, when: str
) -> Dict[str, Any]:
    expires_dt = _parse_dt_yyyymmddhhmmss(content.get("dt_expiracao", ""))
    valid_until_dt = _add_days(expires_dt, content.get("validade", "0"))
    our_number = content.get("id_faturamento", "")
    value = _extract_value_from_item_boleto(content.get("item_boleto", ""))
    row = content.get("request_row", "")
    cnab_row = content.get("cnab_row", "")

    return {
        "async": {"S": "false"},
        "bolecode": {"S": "true"},
        "date": {"S": when},
        "document": {"S": content.get("numero_documento_cliente", "")},
        "expiresAt": {"S": _iso(expires_dt)},
        "gatewayDateBoleto": {"S": when},
        "gatewayDatePix": {"S": when},
        "gatewayIdBoleto": {"S": f"santander|{our_number}"},
        "gatewayIdPix": {"S": f"santander|{token}"},
        "originId": {"S": f"arbor|{our_number}"},
        "ourNumber": {"S": our_number},
        "priority": {"S": "true"},
        "status": {"S": "valid"},
        "syncResponseDate": {"S": when},
        "validUntil": {"S": _iso(valid_until_dt)},
        "value": {"S": value},
        "arborRequestFilename": {"S": filename},
        "arborRequestRow": {"S": row},
        "cnabRequestFilename": {"S": cnab_filename},
        "cnabRequestRow": {"S": cnab_row},
    }


def _build_boleto_request_status(
    content: Dict[str, Any], filename: str, cnab_filename: str, when: str
) -> Dict[str, Any]:
    expires_dt = _parse_dt_yyyymmddhhmmss(content.get("dt_expiracao", ""))
    valid_until_dt = _add_days(expires_dt, content.get("validade", "0"))
    our_number = content.get("id_faturamento", "")
    value = _extract_value_from_item_boleto(content.get("item_boleto", ""))
    row = content.get("request_row", "")
    cnab_row = content.get("cnab_row", "")

    return {
        "async": {"S": "false"},
        "bolecode": {"S": "true"},
        "date": {"S": when},
        "expire": {"S": expires_dt.strftime("%Y-%m-%dT%H:%M:%S")},
        "gatewayAlternateId": {"S": f"santander|{our_number}"},
        "gatewayDate": {"S": when},
        "gatewayId": {"S": f"santander|{our_number}"},
        "originId": {"S": f"arbor|{our_number}"},
        "ourNumber": {"S": our_number},
        "priority": {"S": "true"},
        "requestOurNumber": {"S": our_number},
        "status": {"S": "valid"},
        "syncResponseDate": {"S": when},
        "validUntil": {"S": _iso(valid_until_dt)},
        "value": {"S": value},
        "yourNumber": {"S": our_number},
        "arborRequestFilename": {"S": filename},
        "arborRequestRow": {"S": row},
        "cnabRequestFilename": {"S": cnab_filename},
        "cnabRequestRow": {"S": cnab_row},
    }


def _build_pix_request_status(
    token: str, content: Dict[str, Any], filename: str, cnab_filename: str, when: str
) -> Dict[str, Any]:
    expires_dt = _parse_dt_yyyymmddhhmmss(content.get("dt_expiracao", ""))
    valid_until_dt = _add_days(expires_dt, content.get("validade", "0"))
    our_number = content.get("id_faturamento", "")
    value = _extract_value_from_item_boleto(content.get("item_boleto", ""))
    row = content.get("request_row", "")
    cnab_row = content.get("cnab_row", "")

    return {
        "async": {"S": "false"},
        "bolecode": {"S": "true"},
        "date": {"S": when},
        "expire": {"S": expires_dt.strftime("%Y-%m-%dT%H:%M:%S")},
        "gatewayDate": {"S": when},
        "gatewayId": {"S": f"santander|{token}"},
        "originId": {"S": f"arbor|{our_number}"},
        "priority": {"S": "true"},
        "status": {"S": "valid"},
        "syncResponseDate": {"S": when},
        "validUntil": {"S": _iso(valid_until_dt)},
        "value": {"S": value},
        "arborRequestFilename": {"S": filename},
        "arborRequestRow": {"S": row},
        "cnabRequestFilename": {"S": cnab_filename},
        "cnabRequestRow": {"S": cnab_row},
    }


def _build_update_expression(item: Dict[str, Any]) -> Dict[str, Any]:
    """
    Monta dinamicamente a UpdateExpression e ExpressionAttributeValues
    para o formato usado no transact_write_items.
    """
    update_expr = "SET " + ", ".join([f"#{k} = :{k}" for k in item.keys()])
    expr_names = {f"#{k}": k for k in item.keys()}
    expr_values = {f":{k}": v for k, v in item.items()}
    return {
        "UpdateExpression": update_expr,
        "ExpressionAttributeNames": expr_names,
        "ExpressionAttributeValues": expr_values,
    }


def _transact_write_chunk(chunk: List[Dict[str, Any]]):
    ddb = boto3.client("dynamodb")
    try:
        response = ddb.transact_write_items(TransactItems=chunk)
        print(f"Transação concluída com sucesso: {response}")
    except Exception as e:
        print(f"Erro no transact_write_items: {e}")


def save_hub_tables_batch(
    transact_items: List[Dict[str, Any]], filename: str, cnab_filename: str, when: str
):
    """
    Processa lista de conteúdos, dividindo em chunks de até 25 updates.
    Cada item da transação usa Update, podendo criar novos registros se não existirem.
    """
    bolecode_tbl = _table_name("bolecode-request-status")
    boleto_tbl = _table_name("boleto-request-status")
    pix_tbl = _table_name("pix-request-status")

    transact_items_all: List[Dict[str, Any]] = []

    for content in transact_items:

        token = content.get("token", "")

        bolecode_item = _build_bolecode_request_status(
            token, content, filename, cnab_filename, when
        )
        boleto_item = _build_boleto_request_status(
            content, filename, cnab_filename, when
        )
        pix_item = _build_pix_request_status(
            token, content, filename, cnab_filename, when
        )

        # Monta UpdateExpression dinamicamente
        bolecode_update = _build_update_expression(bolecode_item)
        boleto_update = _build_update_expression(boleto_item)
        pix_update = _build_update_expression(pix_item)

        transact_items_all.extend(
            [
                {
                    "Update": {
                        "TableName": bolecode_tbl,
                        "Key": {"token": {"S": token}},
                        **bolecode_update,
                    }
                },
                {
                    "Update": {
                        "TableName": boleto_tbl,
                        "Key": {"token": {"S": token}},
                        **boleto_update,
                    }
                },
                {
                    "Update": {
                        "TableName": pix_tbl,
                        "Key": {"token": {"S": token}},
                        **pix_update,
                    }
                },
            ]
        )

    # DynamoDB permite no máximo 25 operações por transação
    batch_size = 25
    for i in range(0, len(transact_items_all), batch_size):
        chunk = transact_items_all[i : i + batch_size]
        _transact_write_chunk(chunk)
