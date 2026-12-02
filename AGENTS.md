# AGENTS.md — Convenções de Squad para IA

Convenções que todo agente de IA deve seguir ao trabalhar neste repositório (`bolecode-batch-prepare`).

---

## Atribuição

Todo commit gerado com assistência de IA deve terminar com a atribuição do modelo usado, ex.:

```
Co-Authored-By: Claude <noreply@anthropic.com>
```

---

## Commits

Use conventional commits em inglês:

| Prefixo | Quando usar |
|---|---|
| `feat:` | Nova funcionalidade |
| `fix:` | Correção de bug |
| `refactor:` | Refatoração sem mudança de comportamento |
| `test:` | Adição ou ajuste de testes |
| `chore:` | Manutenção, dependências, config |
| `docs:` | Apenas documentação |

Exemplo: `fix: handle malformed D lines in matcher`

---

## Nomenclatura de branches

```
feat/{ticket-id}-descricao-curta
fix/{ticket-id}-descricao-curta
chore/{ticket-id}-descricao-curta
```

A branch de integração é `develop` (promoção: `develop` → `homolog`/`homolog2` → `main`).

---

## Padrão de módulo

O projeto é Python com dois tipos de módulo, cada um com seu teste correspondente:

| Origem | Arquivo | Teste obrigatório |
|---|---|---|
| Handler Lambda | `lambda/<nome>.py` | `tests/test_<nome>.py` |
| Código do job Batch | `batch/<nome>.py` | `tests/test_<nome>.py` |

- Nomes em `snake_case`; funções auxiliares internas com prefixo `_`
- Cada módulo expõe entrada clara (`lambda_handler` na Lambda; `main()` no Batch) e deixa a lógica em funções puras testáveis (ex.: `cnab_generator.py`)
- `lambda` é palavra reservada: os testes importam por nome de módulo (`import cnab_generator`) via `tests/conftest.py`, que adiciona `lambda/` e `batch/` ao `sys.path`
- Clients `boto3` são criados dentro das funções para serem mockados com `patch('<modulo>.boto3.client')` / `boto3.resource`
- Módulo Batch novo deve ganhar o `COPY` correspondente em `batch/Dockerfile` (revisão humana)
- Convenção atual dos testes de cada módulo: `tests/test_<modulo>.py` (os arquivos `*_full.py` complementam os testes legados dos módulos `cnab_*`)

**Regra:** PRs que criam ou alteram um módulo sem o arquivo de teste correspondente em `tests/` **não devem ser mergeados**.

---

## Sessões longas

- Revise o diff a cada turno antes de aceitar — não faça "vibe coding" cego
- Peça explicação quando algo gerado parecer estranho ou inesperado
- Em sessões > 1h, considere compactar contexto (`/compact`)

## Pull Requests

- Título segue o padrão de conventional commit
- Descrição em **português**, com:
  - Contexto da mudança (o porquê)
  - O que foi alterado (resumo técnico)
  - Checklist do DoD inline (ver `docs/testing/dod.md`)
- PR sem os dois loops adversariais concluídos **não deve ser aberto**

---

## Regras do time

- Qualquer nova implementação que envolva recursos AWS deve ter as **permissões declaradas** (`serverless.yml`, ou a role do job AWS Batch quando aplicável) **antes do PR**
- Para realizar um deploy, o **build deve ser executado primeiro**. Somente execute o deploy quando o build terminar com sucesso
- Deploy em produção só por pipeline/humano — o agente nunca faz deploy

---

## Mudanças que sempre exigem revisão humana

As seguintes mudanças, mesmo geradas por IA e aprovadas pelos loops adversariais, **devem ter ao menos um dev humano revisando antes do merge**:

| Arquivo / Área | Motivo |
|---|---|
| `batch/cnab_generator.py` | Layout CNAB 240 Santander (posições fixas, 240 chars) e `DEFAULT_CONFIG` (beneficiário, conta, chave PIX): erro gera remessa rejeitada ou cobrança errada |
| `batch/cnab_batch_process.py` | Orquestra upload da remessa em `esales/remessa/`, gravações no DynamoDB e **move/exclui** o arquivo de origem |
| `batch/hub_update_tables.py` | `transact_write_items` em `bolecode-request-status`, `boleto-request-status`, `pix-request-status` (status `valid`, gateway `santander\|...`) — efeito real em produção |
| `batch/save_to_dynamodb.py` | `put_item` em `bolecode-batch-info-<env>` |
| `lambda/cnab_batch_trigger.py` | Submete jobs AWS Batch a partir de eventos S3 em `arbor/to_process/` |
| `.gitlab-ci.yml` | Pipeline de build/deploy de produção (S3 em 5 regiões, Lambda, ECR) |
| `serverless.yml` (inclusive IAM/role) | Permissões e infraestrutura |
| `Dockerfile` do job Batch | Imagem executada em produção |
| Nomes de tabelas/filas/buckets/prefixos S3 | Apontar para o recurso errado grava/lê dados de produção |

---

## O que o agente NÃO deve fazer

- Modificar arquivos existentes fora do escopo solicitado
- Commitar `.env`, `.zip`, `.commit_hash.env` ou segredos
- Rodar deploy (`serverless deploy`, `aws lambda update-function-code`, `docker push`) ou qualquer comando que gere custo/efeito em AWS sem instrução explícita
- Usar `--no-verify` ou force-push em branches protegidas
- Abrir PRs em `main`, `homolog`, `homolog2` sem instrução explícita do dev
- Inventar métricas ou resultados de testes
- Expor PII ou credenciais em logs

