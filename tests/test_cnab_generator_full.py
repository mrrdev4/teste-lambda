import cnab_generator as g
import pytest

LINE = (
    "D|ARBOR|SEU123|acc|inv|ext|João da Silva|123.456.789-00|SP|São Paulo|01310100|"
    "Av. Paulista|Bela Vista|1000|00001500#x|20250110120000|5|desc"
)


def test_only_numbers_and_doc():
    assert g.only_numbers("a1-2.3") == "123"
    assert g.only_numbers(None) == ""
    assert g.doc("12.3-ab/") == "123ab"
    assert g.doc(None) == ""


def test_pad_and_ensure_len():
    assert g.pad_left("5", 3) == "005"
    assert g.pad_left("12345", 3) == "345"
    assert g.pad_left(None, 2) == "00"
    assert g.pad_right("a", 3) == "a  "
    assert g.pad_right("abcd", 2) == "ab"
    assert g.pad_right(None, 2) == "  "
    assert g.ensure_len("abcd", 2) == "ab"
    assert g.ensure_len("a", 3) == "a  "


def test_dates_and_money():
    assert g.to_DDMMAAAA("20250110") == "10012025"
    assert g.to_DDMMAAAA("2025") == "00000000"
    assert g.money15_from_cents("1500") == "000000000001500"
    assert g.money15_from_cents("") == "000000000000000"
    assert len(g.hoje_DDMMAAAA()) == 8
    assert g.convert_date_format("2025-01-10T12:00:00.000Z") == "10012025"


def test_normalize_special_characters():
    assert g.normalize_special_characters("") == ""
    assert g.normalize_special_characters(None) == ""
    assert g.normalize_special_characters("Ação nº 1 -- ok!") == "Acao no 1 ok"


def test_headers_trailers_have_240_chars():
    assert len(g.build_header_arquivo("10012025", "1")) == 240
    assert len(g.build_header_lote("1", "1", "10012025", {"AGENCIA": "1"})) == 240
    assert len(g.build_trailer_lote("1", 5)) == 240
    assert len(g.build_trailer_arquivo(1, 9)) == 240


def test_segments():
    p = g.build_segmento_p(1, "SEU", "NOSSO", "20250110", "1500")
    assert len(p) == 240
    q_cpf = g.build_segmento_q(
        2, "João", "123.456.789-00", "Rua A, 1", "Centro", "01310-100", "SP", "SP"
    )
    q_cnpj = g.build_segmento_q(
        2, "Empresa", "12.345.678/0001-90", None, None, "01310100", None, None
    )
    assert len(q_cpf) == 240 and len(q_cnpj) == 240
    y = g.build_segmento_y03(3, "5", "key", "txid")
    assert len(y) == 240
    assert len(g.build_segmento_y03(3, None, "key", None)) == 240


def test_parse_split_content():
    items = g.parse_split_content(LINE + "\n\nH|ignored\nD|short\n")
    assert len(items) == 1
    it = items[0]
    assert it["seu_numero"] == "SEU123"
    assert it["valor_cents"] == "00001500"
    assert it["endereco"] == "Av. Paulista, 1000"
    assert it["venc_aaaammdd"] == "20250110"
    assert it["transact_item"]["token"] == it["tx_id"]
    assert it["transact_item"]["request_row"] == LINE


def test_parse_split_content_without_number():
    line = LINE.replace("|1000|", "||")
    assert g.parse_split_content(line)[0]["endereco"] == "Av. Paulista"


def test_generate_cnab_240():
    content, transact = g.generate_cnab_240(
        LINE, "2025-01-10T12:00:00.000Z", {"AGENCIA": "1234"}
    )
    lines = content.split("\n")
    assert (
        len(lines) == 7
    )  # header arq, header lote, P, Q, Y03, trailer lote, trailer arq
    assert all(len(ln) == 240 for ln in lines)
    assert len(transact) == 1
    assert transact[0]["cnab_row"].count("\n") == 2


def test_generate_cnab_240_no_valid_records():
    with pytest.raises(ValueError):
        g.generate_cnab_240("nada", "2025-01-10T12:00:00.000Z")
