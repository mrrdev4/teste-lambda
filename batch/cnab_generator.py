from __future__ import annotations
import re
import unicodedata
from datetime import datetime
from typing import List, Dict, Any
import uuid

# Configurações Padrão
DEFAULT_CONFIG = {
    'BENEFICIARY_NAME': 'CLIENT CO',
    # 'CODIGO_TRANSMISSAO_BASE': '227100000547668',
    'CODIGO_TRANSMISSAO_BASE': '227100000684550',
    'TIPO_INSCR_EMPRESA': '2',
    'INSCR_EMPRESA': '53420564000140',
    'AGENCIA': '2271',
    'AGENCIA_DV': '3',
    'CONTA': '013015485',
    'CONTA_DV': '1',
    'CARTEIRA': '5',
    'ESPECIE': '02',
    'ACEITE': 'N',
    'COD_MOEDA': '00',
    'PIX_TYPE': '5',
    # 'PIX_KEY': '68888c34-b753-4269-bc8a-8761fbafe9f6',
    'PIX_KEY': 'd932d32d-5a77-4a7d-acee-4b25fa5f5b5d',
    'PIX_TXID': '',
}

def only_numbers(s: str) -> str:
    return re.sub(r'\D+', '', s or '')

def doc(s: str) -> str:
    return re.sub(r'[^A-Za-z0-9]+', '', s or '')

def pad_left(s: str, length: int, ch: str = '0') -> str:
    s = '' if s is None else str(s)
    return (ch * (length - len(s))) + s if len(s) < length else s[-length:]

def pad_right(s: str, length: int, ch: str = ' ') -> str:
    s = '' if s is None else str(s)
    return s + (ch * (length - len(s))) if len(s) < length else s[:length]

def ensure_len(s: str, length: int) -> str:
    return s[:length] if len(s) > length else s + (' ' * (length - len(s)))

def to_DDMMAAAA(yyyymmdd: str) -> str:
    d = only_numbers(yyyymmdd)[:8]
    if len(d) != 8:
        return '00000000'
    return d[6:8] + d[4:6] + d[0:4]

def money15_from_cents(cents: str | int) -> str:
    v = int(only_numbers(str(cents)) or '0')
    return pad_left(str(v), 15, '0')

def hoje_DDMMAAAA() -> str:
    now = datetime.now()
    return f"{now.day:02d}{now.month:02d}{now.year:04d}"

def convert_date_format(yyyymmdd: str) -> str:
    """Converte uma data no formato YYYYMMDD para DDMMAAAA"""
    return f"{yyyymmdd[8:10]}{yyyymmdd[5:7]}{yyyymmdd[:4]}"

def normalize_special_characters(value: str) -> str:
    # Handle None or empty string
    if not value:
        return ''
    # Normalize and remove accents (é -> e, ç -> c)
    normalized_value = unicodedata.normalize('NFKD', value).encode('ASCII', 'ignore').decode('utf-8', 'ignore')
    # Substitui tudo que não seja letra, número, espaço, vírgula ou ponto por espaço
    # Inclui º e ª porque eles são removidos na normalização e acabam fora do ASCII
    cleaned_value = re.sub(r'[^a-zA-Z0-9\s,\.]', ' ', normalized_value)
    # Remove múltiplos espaços
    return re.sub(r'\s+', ' ', cleaned_value).strip()


def build_header_arquivo(data_geracao: str, seq_arq: str, config: Dict = None) -> str:
    cfg = {**DEFAULT_CONFIG, **(config or {})}
    codigo_transmissao = cfg['CODIGO_TRANSMISSAO_BASE'].rjust(15, '0')
    
    l = ''
    l += '033'                    # 001-003 Código do Banco
    l += '0000'                   # 004-007 Lote de serviço
    l += '0'                      # 008 Tipo de registro
    l += pad_right('', 8, ' ')    # 009-016 Reservado (uso Banco)
    l += cfg['TIPO_INSCR_EMPRESA']       # 017 Tipo de inscrição da empresa
    l += pad_left(cfg['INSCR_EMPRESA'], 15, '0')  # 018-032 Nº de inscrição da empresa
    l += pad_left(codigo_transmissao, 15, '0')  # 033-047 Código de Transmissão
    l += pad_right('', 25, ' ')   # 048-072 Reservado (uso Banco)
    l += pad_right(cfg['BENEFICIARY_NAME'].upper(), 30, ' ')  # 073-102 Nome da empresa
    l += pad_right('Banco Santander', 30, ' ')         # 103-132 Nome do Banco
    l += pad_right('', 10, ' ')   # 133-142 Reservado (uso Banco)
    l += '1'                      # 143 Código remessa
    l += data_geracao             # 144-151 Data de geração DDMMAAAA
    l += pad_right('', 6, ' ')    # 152-157 Reservado (uso Banco)
    l += pad_left(seq_arq, 6, '0')  # 158-163 Nº sequencial do arquivo
    l += '040'                    # 164-166 Versão layout do arquivo
    l += pad_right('', 74, ' ')   # 167-240 Reservado (uso Banco)
    return ensure_len(l, 240)

def build_header_lote(num_lote: str, num_remessa: str, data_gravacao: str, config: Dict = None) -> str:
    cfg = {**DEFAULT_CONFIG, **(config or {})}
    codigo_transmissao = cfg['CODIGO_TRANSMISSAO_BASE'].rjust(15, '0')
    
    l = ''
    l += '033'                    # 001-003 Código do Banco
    l += pad_left(num_lote, 4, '0')  # 004-007 Número do lote
    l += '1'                      # 008 Tipo de registro
    l += 'R'                      # 009 Tipo de operação (Remessa)
    l += '01'                     # 010-011 Tipo de serviço (Cobrança)
    l += pad_right('', 2, ' ')    # 012-013 Reservado (uso Banco)
    l += '030'                    # 014-016 Versão do layout do lote
    l += ' '                      # 017 Reservado (uso Banco)
    l += cfg['TIPO_INSCR_EMPRESA']       # 018 Tipo de inscrição da empresa
    l += pad_left(cfg['INSCR_EMPRESA'], 15, '0')  # 019-033 Nº de inscrição da empresa
    l += pad_right('', 20, ' ')   # 034-053 Reservado (uso Banco)
    l += pad_left(codigo_transmissao, 15, '0')  # 054-068 Código de Transmissão
    l += pad_right('', 5, ' ')    # 069-073 Reservado (uso Banco)
    l += pad_right(cfg['BENEFICIARY_NAME'].upper(), 30, ' ')  # 074-103 Nome do Beneficiário
    l += pad_right('', 40, ' ')   # 104-143 Mensagem 1 (brancos)
    l += pad_right('', 40, ' ')   # 144-183 Mensagem 2 (brancos)
    l += pad_left(num_remessa, 8, '0')  # 184-191 Número remessa/retorno
    l += data_gravacao            # 192-199 Data da gravação DDMMAAAA
    l += pad_right('', 41, ' ')   # 200-240 Reservado (uso Banco)
    return ensure_len(l, 240)

def build_segmento_p(seq: int, seu_numero: str, nosso_numero: str, venc_aaaammdd: str, valor_cents: str, config: Dict = None) -> str:
    cfg = {**DEFAULT_CONFIG, **(config or {})}
    venc = to_DDMMAAAA(venc_aaaammdd)
    emissao = hoje_DDMMAAAA()
    agencia = cfg['AGENCIA'].rjust(4, '0')
    conta = cfg['CONTA'].rjust(9, '0')
    
    l = ''
    l += '033'                            # 001-003 Código do Banco
    l += '0001'                           # 004-007 Número do lote
    l += '3'                              # 008 Tipo de registro (detalhe)
    l += pad_left(str(seq), 5, '0')       # 009-013 Nº sequencial do registro no lote
    l += 'P'                              # 014 Código do segmento
    l += ' '                              # 015 Reservado (uso Banco)
    l += '01'                             # 016-017 Código de movimento (Entrada de título)
    l += agencia                          # 018-021 Agência Destinatária
    l += cfg['AGENCIA_DV']                # 022 DV Agência Destinatária
    l += conta                            # 023-031 Conta do Beneficiário
    l += cfg['CONTA_DV']                  # 032 DV da Conta do Beneficiário
    l += conta                            # 033-041 Conta cobrança Destinatária FIDC (zeros)
    l += cfg['CONTA_DV']                  # 042 DV conta cobrança Destinatária FIDC (zero)
    l += pad_right('', 2, ' ')            # 043-044 Reservado (brancos)
    l += pad_left(nosso_numero, 13, '0')  # 045-057 Nosso Número
    l += cfg['CARTEIRA']                  # 058 Tipo de cobrança (carteira)
    l += '1'                              # 059 Forma de cadastramento (1=Registrada)
    l += '1'                              # 060 Tipo de documento
    l += ' '                              # 061 Reservado (uso Banco)
    l += ' '                              # 062 Reservado (uso Banco)
    l += pad_right(seu_numero, 15, ' ')   # 063-077 Seu Número
    l += venc                             # 078-085 Data de vencimento DDMMAAAA
    l += money15_from_cents(valor_cents)  # 086-100 Valor nominal (15)
    l += pad_left('', 4, '0')             # 101-104 Agência encarregada da cobrança FIDC (zeros)
    l += '0'                              # 105 DV Agência Beneficiário FIDC (zero)
    l += ' '                              # 106 Reservado (uso Banco)
    l += cfg['ESPECIE']                   # 107-108 Espécie
    l += cfg['ACEITE']                    # 109 Aceite (N/S)
    l += emissao                          # 110-117 Data de emissão DDMMAAAA
    l += '3'                              # 118 Código de juros de mora = 3
    l += pad_left('', 8, '0')             # 119-126 Data juros de mora (zeros)
    l += pad_left('', 15, '0')            # 127-141 Valor da mora/dia (zeros)
    l += '0'                              # 142 Código do desconto 1 (0)
    l += pad_left('', 8, '0')             # 143-150 Data do desconto 1 (zeros)
    l += pad_left('', 15, '0')            # 151-165 Valor/Percentual desconto 1 (zeros)
    l += pad_left('', 15, '0')            # 166-180 Percentual do IOF (zeros)
    l += pad_left('', 15, '0')            # 181-195 Valor do abatimento (zeros)
    l += pad_right('', 25, ' ')           # 196-220 Identificação do boleto na empresa (brancos)
    l += '0'                              # 221 Código para protesto (0)
    l += pad_left('', 2, '0')             # 222-223 Dias para protesto (00)
    l += '1'                              # 224 Código para Baixa/Devolução (1)
    l += '0'                              # 225 Reservado zero fixo (0)
    l += '99'                             # 226-227 Dias para Baixa/Devolução (99)
    l += cfg['COD_MOEDA']                 # 228-229 Código da moeda (00)
    l += pad_right('', 11, ' ')           # 230-240 Reservado (uso Banco)
    return ensure_len(l, 240)

def build_segmento_q(seq: int, nome: str, cpf: str, endereco: str, bairro: str, cep: str, cidade: str, uf: str) -> str:
    cep_num = pad_left(only_numbers(cep), 8, '0')
    cep_prefix = cep_num[:5]
    cep_sufixo = cep_num[5:8]
    doc_value = doc(cpf)
    document_type = '1' if len(doc_value) <= 11 else '2'
    
    l = ''
    l += '033'                   # 001-003 Código do Banco
    l += '0001'                  # 004-007 Número do lote
    l += '3'                     # 008 Tipo de registro (detalhe)
    l += pad_left(str(seq), 5, '0')  # 009-013 Nº sequencial do registro no lote
    l += 'Q'                     # 014 Código do segmento
    l += ' '                     # 015 Reservado (uso Banco)
    l += '01'                    # 016-017 Código de movimento (Entrada)
    l += document_type                     # 018 Tipo de inscrição do Pagador (1=CPF, 2=CNPJ)
    l += pad_left(doc_value, 15, '0')  # 019-033 Nº de inscrição Pagador
    l += pad_right((normalize_special_characters(nome) or '').upper(), 40, ' ')      # 034-073 Nome Pagador
    l += pad_right((normalize_special_characters(endereco or '')).upper(), 40, ' ')  # 074-113 Endereço Pagador
    l += pad_right((normalize_special_characters(bairro or '')).upper(), 15, ' ')    # 114-128 Bairro Pagador
    l += cep_prefix                        # 129-133 CEP Pagador
    l += cep_sufixo                        # 134-136 Sufixo CEP
    l += pad_right((normalize_special_characters(cidade or '')).upper(), 15, ' ')    # 137-151 Cidade
    l += pad_right((normalize_special_characters(uf or '')), 2, ' ')                  # 152-153 UF
    l += '0'                               # 154 Tipo de inscrição Beneficiário Final (0)
    l += pad_left('', 15, '0')             # 155-169 Nº de inscrição Beneficiário Final (zeros)
    l += pad_right('', 40, ' ')            # 170-209 Nome Beneficiário Final (brancos)
    l += pad_left('', 3, '0')              # 210-212 Reservado (zeros)
    l += pad_left('', 3, '0')              # 213-215 Reservado (zeros)
    l += pad_left('', 3, '0')              # 216-218 Reservado (zeros)
    l += pad_left('', 3, '0')              # 219-221 Reservado (zeros)
    l += pad_right('', 19, ' ')            # 222-240 Reservado (brancos)
    return ensure_len(l, 240)

def build_segmento_y03(seq: int, pix_type: str, pix_key: str, pix_txid: str) -> str:
    l = ''
    l += '033'                  # 001-003 Código do Banco
    l += '0001'                 # 004-007 Número do lote
    l += '3'                    # 008 Tipo de registro (detalhe)
    l += pad_left(str(seq), 5, '0')  # 009-013 Nº sequencial do registro no lote
    l += 'Y'                    # 014 Código do segmento
    l += ' '                    # 015 Reservado (uso Banco)
    l += '01'                   # 016-017 Código de movimento (Entrada)
    l += '03'                   # 018-019 Identificação Registro = 03 (Pix)
    l += pad_right('', 61, ' ') # 020-080 Reservado (uso Banco)
    l += pad_right((pix_type or '')[:1], 1, ' ')  # 081 Tipo de Chave Pix
    l += pad_right(pix_key, 77, ' ')              # 082-158 Chave Pix
    l += pad_right(pix_txid or '', 35, ' ')       # 159-193 TXID (brancos)
    l += pad_right('', 47, ' ')                   # 194-240 Reservado (uso Banco)
    return ensure_len(l, 240)

def build_trailer_lote(num_lote: str, qtd_registros: int) -> str:
    l = ''
    l += '033'                   # 001-003 Código do Banco
    l += pad_left(num_lote, 4, '0')  # 004-007 Número do lote
    l += '5'                     # 008 Tipo de registro (trailer de lote)
    l += pad_right('', 9, ' ')   # 009-017 Reservado (uso Banco)
    l += pad_left(str(qtd_registros), 6, '0')  # 018-023 Qtde de registros do lote
    l += pad_right('', 217, ' ') # 024-240 Reservado (uso Banco)
    return ensure_len(l, 240)

def build_trailer_arquivo(qtd_lotes: int, qtd_registros_arquivo: int) -> str:
    l = ''
    l += '033'                     # 001-003 Código do Banco
    l += '9999'                    # 004-007 Número do lote (trailer de arquivo)
    l += '9'                       # 008 Tipo de registro (trailer de arquivo)
    l += pad_right('', 9, ' ')     # 009-017 Reservado (uso Banco)
    l += pad_left(str(qtd_lotes), 6, '0')           # 018-023 Quantidade de lotes
    l += pad_left(str(qtd_registros_arquivo), 6, '0')  # 024-029 Qtde de registros do arquivo
    l += pad_right('', 211, ' ')   # 030-240 Reservado (uso Banco)
    return ensure_len(l, 240)

def parse_split_content(content: str) -> List[Dict[str, Any]]:
    """Parse do conteúdo do arquivo split para extrair dados dos boletos"""
    lines = [ln for ln in content.splitlines() if ln.strip()]
    ds = [ln for ln in lines if ln.startswith('D|')]
    items = []
    
    for l in ds:
        p = l.split('|')
        if len(p) < 16:
            continue
            
        seu_numero = p[2].strip()
        nome = p[6].strip()
        cpf = p[7].strip()
        uf = p[8].strip()
        cidade = p[9].strip()
        cep = p[10].strip()
        logradouro = p[11].strip()
        bairro = p[12].strip()
        numero = p[13].strip()
        valor_campo = p[14].strip()
        venc_full = p[15].strip()
        
        valor_cents = only_numbers(valor_campo.split('#')[0])
        endereco = f"{logradouro}{', ' + numero if numero else ''}"
        venc_aaaammdd = only_numbers(venc_full)[:8]
        tx_id = uuid.uuid4().hex
        
        items.append({
            'tx_id': tx_id,
            'seu_numero': seu_numero,
            'nosso_numero': seu_numero,
            'nome': nome,
            'cpf': cpf,
            'uf': uf,
            'cidade': cidade,
            'cep': cep,
            'bairro': bairro,
            'endereco': endereco,
            'valor_cents': valor_cents,
            'venc_aaaammdd': venc_aaaammdd,
            'transact_item': {
                "token": tx_id,
                "tipo": p[0],
                "sistema": p[1],
                "id_faturamento": p[2],
                "account_no": p[3],
                "numero_fatura": p[4],
                "numero_extensao_fatura": p[5],
                "nome_cliente": p[6],
                "numero_documento_cliente": p[7],
                "uf": p[8],
                "cidade": p[9],
                "cep": p[10],
                "logradouro": p[11],
                "bairro": p[12],
                "numero": p[13],
                "item_boleto": p[14],
                "dt_expiracao": p[15],
                "validade": p[16],
                "descricao": p[17],
                "request_row": l,
            }
        })
    
    return items

def generate_cnab_240(content: str, when: str, config: Dict = None) -> str:
    """
    Gera arquivo CNAB 240 a partir do conteúdo do arquivo split
    
    Args:
        content: Conteúdo do arquivo split
        config: Configurações opcionais (sobrescreve DEFAULT_CONFIG)
    
    Returns:
        String com o conteúdo do arquivo CNAB 240
    """
    cfg = {**DEFAULT_CONFIG, **(config or {})}
    items = parse_split_content(content)
    
    if not items:
        raise ValueError("Nenhum registro válido encontrado no arquivo")
    
    data_geracao = convert_date_format(when)
    header_arq = build_header_arquivo(data_geracao, '000001', cfg)
    header_lote = build_header_lote('0001', '00000001', data_geracao, cfg)
    
    seq = 1
    detalhes = []
    transact_items = []
    
    for item in items:
        # Segmento P
        segmento_p = build_segmento_p(
            seq, item['seu_numero'], item['nosso_numero'], 
            item['venc_aaaammdd'], item['valor_cents'], cfg
        )
        detalhes.append(segmento_p)
        seq += 1
        
        # Segmento Q
        segmento_q = build_segmento_q(
            seq, item['nome'], item['cpf'], item['endereco'],
            item['bairro'], item['cep'], item['cidade'], item['uf']
        )
        detalhes.append(segmento_q)
        seq += 1
        
        # Segmento Y03
        segmento_y = build_segmento_y03(
            # seq, cfg['PIX_TYPE'], cfg['PIX_KEY'], cfg['PIX_TXID']
            seq, cfg['PIX_TYPE'], cfg['PIX_KEY'], item['tx_id']
        )
        detalhes.append(segmento_y)
        seq += 1

        cnab_row = f'{segmento_p}\n{segmento_q}\n{segmento_y}'
        transact_items.append({
            **item['transact_item'],
            'cnab_row': cnab_row,
        })
    
    # Trailers
    qtd_reg_lote = 1 + len(detalhes) + 1  # header + detalhes + trailer
    trailer_lote = build_trailer_lote('0001', qtd_reg_lote)
    
    all_lines = [header_arq, header_lote, *detalhes, trailer_lote]
    qtd_reg_arquivo = len(all_lines) + 1  # + trailer arquivo
    trailer_arq = build_trailer_arquivo(1, qtd_reg_arquivo)
    all_lines.append(trailer_arq)
    
    # Garantir que todas as linhas tenham exatamente 240 caracteres
    final_lines = [ensure_len(line, 240) for line in all_lines]
    cnab_content = '\n'.join(final_lines)
    
    return cnab_content, transact_items
