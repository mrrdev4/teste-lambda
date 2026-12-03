import os
import sys
from datetime import datetime
from unittest.mock import patch

import pytest

sys.path.append(os.path.join(os.path.dirname(__file__), "..", "batch"))
from cnab_generator import (
    doc,
    generate_cnab_240,
    hoje_DDMMAAAA,
    money15_from_cents,
    only_numbers,
    pad_left,
    pad_right,
    to_DDMMAAAA,
)


class TestCnabGeneratorUtils:
    """Testes para funções utilitárias do gerador CNAB"""

    def test_only_numbers(self):
        """Teste da função only_numbers"""
        assert only_numbers("123abc456") == "123456"
        assert only_numbers("abc") == ""
        assert only_numbers("123.456,78") == "12345678"
        assert only_numbers("") == ""
        assert only_numbers("000123") == "000123"

    def test_doc(self):
        assert doc("123.456.789-01") == "12345678901"
        assert doc("AB12CD34") == "AB12CD34"
        assert doc("") == ""

    def test_pad_left(self):
        """Teste da função pad_left"""
        assert pad_left("123", 5, "0") == "00123"
        assert pad_left("12345", 3, "0") == "12345"
        assert pad_left("abc", 6, " ") == "   abc"
        assert pad_left("", 3, "0") == "000"

    def test_pad_right(self):
        """Teste da função pad_right"""
        assert pad_right("123", 5, "0") == "12300"
        assert pad_right("12345", 3, "0") == "12345"
        assert pad_right("abc", 6, " ") == "abc   "
        assert pad_right("", 3, "0") == "000"

    def test_to_DDMMAAAA(self):
        """Teste da conversão de data YYYYMMDD para DDMMAAAA"""
        assert to_DDMMAAAA("20240315") == "15032024"
        assert to_DDMMAAAA("2024-03-15") == "15032024"
        assert to_DDMMAAAA("invalid") == "00000000"
        assert to_DDMMAAAA("") == "00000000"
        assert to_DDMMAAAA("202403") == "00000000"

    def test_money15_from_cents(self):
        """Teste da conversão de centavos para formato monetário"""
        assert money15_from_cents("12345") == "000000000012345"
        assert money15_from_cents(12345) == "000000000012345"
        assert money15_from_cents("123.45") == "000000000012345"
        assert money15_from_cents("") == "000000000000000"
        assert money15_from_cents("0") == "000000000000000"

    @patch("cnab_generator.datetime")
    def test_hoje_DDMMAAAA(self, mock_datetime):
        """Teste da função hoje_DDMMAAAA"""
        mock_datetime.now.return_value.day = 15
        mock_datetime.now.return_value.month = 3
        mock_datetime.now.return_value.year = 2024
        result = hoje_DDMMAAAA()
        assert result == "15032024"


class TestCnabGenerator:
    """Testes para o gerador CNAB 240"""

    @pytest.fixture
    def sample_input_data(self):
        """Dados de entrada de exemplo para testes"""
        return """
        Nome: João Silva
        CPF: 123.456.789-00
        Valor: R$ 1.500,00
        Banco: 033
        Agencia: 1234
        Conta: 56789-0
        """

    def test_generate_cnab_240_basic(self, sample_input_data):
        """Teste básico de geração CNAB 240"""
        result = generate_cnab_240(sample_input_data)
        assert isinstance(result, str)
        assert len(result) > 0
        lines = result.strip().split("\n")
        assert len(lines) >= 2
        for line in lines:
            if line.strip():
                assert len(line) == 240, f"Linha deve ter 240 caracteres: {len(line)}"

    def test_generate_cnab_240_header_structure(self, sample_input_data):
        """Teste da estrutura do header do arquivo CNAB"""
        result = generate_cnab_240(sample_input_data)
        lines = result.strip().split("\n")
        header = lines[0]
        assert header[0:3] == "033"
        assert header[3:7] == "0000"
        assert header[7] == "0"

    def test_generate_cnab_240_empty_input(self):
        """Teste com entrada vazia"""
        result = generate_cnab_240("")
        assert isinstance(result, str)
        lines = result.strip().split("\n")
        assert len(lines) >= 2

    def test_generate_cnab_240_special_characters(self):
        """Teste com caracteres especiais na entrada"""
        input_with_special_chars = """
        Nome: José da Silva Ção
        Endereço: Rua das Açucenas, 123 - São Paulo
        Observação: Pagamento com acentuação
        """
        result = generate_cnab_240(input_with_special_chars)
        assert isinstance(result, str)
        lines = result.strip().split("\n")
        for line in lines:
            if line.strip():
                assert len(line) == 240

    @patch("cnab_generator.datetime")
    def test_generate_cnab_240_date_handling(self, mock_datetime, sample_input_data):
        """Teste do tratamento de datas no CNAB"""
        mock_datetime.now.return_value.day = 25
        mock_datetime.now.return_value.month = 12
        mock_datetime.now.return_value.year = 2024
        result = generate_cnab_240(sample_input_data)
        lines = result.strip().split("\n")
        header = lines[0]
        date_field = header[143:151]
        assert date_field == "25122024"

    def test_generate_cnab_240_multiple_records(self):
        """Teste com múltiplos registros"""
        multiple_records_input = """
        Registro 1:
        Nome: João Silva
        Valor: 1000.00

        Registro 2:
        Nome: Maria Santos
        Valor: 2000.00

        Registro 3:
        Nome: Pedro Oliveira
        Valor: 1500.00
        """
        result = generate_cnab_240(multiple_records_input)
        lines = result.strip().split("\n")
        assert len(lines) >= 3
        for line in lines:
            if line.strip():
                assert len(line) == 240

    def test_generate_cnab_240_numeric_values(self):
        """Teste de tratamento de valores numéricos"""
        numeric_input = """
        Valor1: 1234.56
        Valor2: R$ 2.500,00
        Valor3: 999,99
        CPF: 123.456.789-00
        """
        result = generate_cnab_240(numeric_input)
        assert isinstance(result, str)
        lines = result.strip().split("\n")
        assert len(lines) >= 2
        for line in lines:
            if line.strip():
                assert len(line) == 240

    def test_generate_cnab_240_consistency(self, sample_input_data):
        """Teste de consistência - mesma entrada deve gerar mesmo resultado"""
        result1 = generate_cnab_240(sample_input_data)
        result2 = generate_cnab_240(sample_input_data)
        lines1 = result1.strip().split("\n")
        lines2 = result2.strip().split("\n")
        assert len(lines1) == len(lines2)
        assert lines1[0][:10] == lines2[0][:10]
