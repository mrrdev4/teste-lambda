# CLAUDE.md — bolecode-batch-prepare

## Missão

Prepara a **remessa CNAB 240 (Santander)** a partir do arquivo de pedidos do Arbor. Quando um `.txt` chega em `s3://bolecode-batch-<env>/arbor/to_process/`, uma Lambda Python submete um job no AWS Batch. O job baixa o arquivo, registra-o no DynamoDB, gera o CNAB 240 (segmentos P, Q e Y03 com PIX), faz upload da remessa em `esales/remessa/`, grava os pedidos nas tabelas de status e move o arquivo original para `arbor/processed/`.

---

## Stack

| Componente | Tecnologia |
|---|---|
| Linguagem | Python 3.11 (`boto3`) |
| Runtime | AWS Lambda (`lambda/`) + AWS Batch em container (`batch/`, `python:3.11-slim`) |
| Teste | pytest + pytest-cov (cobertura 100%, com branches) |
| Cloud | Lambda, S3, AWS Batch, DynamoDB, X-Ray, KMS, ECR |
| CI/CD | GitLab CI (`.gitlab-ci.yml`) |
| Deploy local | Serverless Framework (`serverless.yml`, só dev) — `package.json` existe apenas para serverless/scripts |

---

## Estrutura de pastas

```
lambda/
└── cnab_batch_trigger.py     # Handler S3 → submit_job no AWS Batch
batch/
├── cnab_batch_process.py     # Entry point do job (main): orquestra todo o fluxo
├── cnab_generator.py         # Parse do arquivo Arbor + geração CNAB 240
├── arbor_utils.py            # extract_arbor_info (token/when/rows)
├── save_to_dynamodb.py       # put_item em bolecode-batch-info-<env>
├── hub_update_tables.py      # transact_write_items nas tabelas *-request-status
└── Dockerfile                # Imagem do job Batch
tests/                        # pytest (testes legados test_cnab_*.py + novos *_full.py e demais)
serverless.yml                # Lambda + role IAM (dev)
.gitlab-ci.yml                # build zip → S3 (5 regiões), build/push ECR, deploy Lambda
```

Cada módulo Python tem teste correspondente em `tests/` (ver "Padrão de módulo" no [AGENTS.md](AGENTS.md)).

---

## Comandos

Use um venv **fora do repositório** (ex.: `/tmp/venv-bolecode-batch-prepare`).

| Comando | O que faz |
|---|---|
| `python -m venv <venv> && <venv>/bin/pip install boto3 pytest pytest-cov "moto[s3]<5"` | Prepara ambiente (`moto<5` só é necessário para os testes legados) |
| `<venv>/bin/python -m pytest tests -p no:cacheprovider --cov=lambda --cov=batch --cov-branch --cov-report=term-missing` | Testes + cobertura (meta 100%) |
| `npm run lint:python` | `py_compile` de trigger, process e generator |
| `npm run build` | clear → install:python → lint:python |
| `npm run deploy` | `serverless deploy --force` (dev). **Não executar pelo agente** |

Estado dos testes: os 16 testes legados (`tests/test_cnab_batch_process.py`, `test_cnab_batch_trigger.py`, `test_cnab_generator.py`) estão desatualizados e falham; os demais arquivos (`*_full.py`, `test_arbor_utils.py`, `test_save_to_dynamodb.py`, `test_hub_update_tables.py`) cobrem 100% sozinhos. O `pytest.ini` usa `[tool:pytest]` e é ignorado pelo pytest.

---

## Pipeline GitLab

| Job | Branch | Trigger | O que faz |
|---|---|---|---|
| `build_application` | develop, homolog, homolog2, main | push | pip install → zip → S3 (dev/hom/hom2/prod/dr) |
| `build_docker_image` | develop | push | build da imagem `hubpix:batch-cnab-prepare` e push ao ECR us-east-2 |
| `update_docker_tags` | homolog, homolog2, main | push | replica a imagem para os ECRs das demais regiões |
| `deploy:dev` / `deploy:hml` / `deploy:hml2` | develop / homolog / homolog2 | on_success | Lambda `update-function-code --publish` |
| `deploy:prod` / `deploy:dr` | main | on_success | Lambda sa-east-1 / us-west-2 |

---

## Workflow obrigatório de adversarial review

Todo desenvolvimento assistido por IA **deve** seguir este protocolo de dois loops antes de qualquer PR.

### Loop 01 — Antes de implementar

1. Entre em Plan Mode e gere um plano completo.
2. Lance um sub-agente via tool `Agent` com **contexto limpo**. Passe apenas: o plano, este CLAUDE.md, os testes relevantes e o código atual dos arquivos a modificar.
3. O sub-agente usa o prompt de `.claude/skills/adversarial-review/plan-reviewer.md`.
4. Itere até `DECISÃO: APROVADO` sem pontos abertos.
5. Apresente o plano aprovado ao dev para go-ahead explícito.

### Loop 02 — Antes de abrir PR

1. O pytest deve estar verde com 100% de cobertura.
2. Lance um sub-agente com: `git diff HEAD`, o plano aprovado, este CLAUDE.md + `docs/testing/dod.md`, e o output do pytest.
3. O sub-agente usa o prompt de `.claude/skills/adversarial-review/diff-reviewer.md`.
4. Itere até `DECISÃO: APROVADO`.
5. Somente então abra o PR.

> Racional: o modelo que gerou o plano tem viés em relação às suas próprias decisões. Um sub-agente com contexto limpo questiona premissas que o modelo principal já normalizou.

---

## Regras do time

- **Permissões AWS**: toda implementação que usa um novo recurso AWS deve ter a permissão declarada no `serverless.yml` (e na role do job Batch, quando for o código de `batch/`) **antes do PR**. Sem permissão → falha em produção mesmo com código correto.
- **Build antes do deploy**: para fazer deploy, o build deve ser executado primeiro; só faça deploy quando o build terminar com sucesso.
- **Revisão humana obrigatória** para os itens listados em [AGENTS.md](AGENTS.md).

---

## Regras de estilo Python

- Type hints em funções novas (o código existente já usa `typing`)
- Funções auxiliares internas com prefixo `_`; lógica em funções pequenas e testáveis
- Logging via `print` (capturado pelo CloudWatch) — nunca logar PII (nome, CPF/CNPJ, endereço) ou credenciais
- Não criar clients `boto3` em escopo de módulo (dificulta mock); crie dentro da função
- Linhas CNAB devem ter exatamente 240 caracteres; qualquer mudança de layout precisa de teste que valide isso
- Não capture `Exception` silenciosamente em código novo sem decisão explícita

---

## Definition of Done

- [ ] pytest verde, cobertura 100% (statements, branches, functions, lines)
- [ ] Teste correspondente para todo módulo novo/alterado
- [ ] Permissões AWS declaradas antes do PR
- [ ] Build executado com sucesso antes de qualquer deploy
- [ ] Loop 01 e Loop 02 adversariais concluídos
- [ ] PR com descrição em português e DoD inline
- [ ] `Co-Authored-By` no commit

Detalhes em [docs/testing/dod.md](docs/testing/dod.md).

---

## Não fazer

- **ATENÇÃO — efeito real em produção:** o job (`batch/cnab_batch_process.py`) executa, em sequência e sem rollback: `put_item` em `bolecode-batch-info-<env>`, **upload da remessa CNAB 240 em `esales/remessa/`** (arquivo consumido para envio ao banco), `transact_write_items` em `bolecode-request-status-<env>`, `boleto-request-status-<env>` e `pix-request-status-<env>` (cria/sobrescreve pedidos `valid` com gateway `santander|...`), e por fim **copia para `arbor/processed/` e DELETA o arquivo original** de `arbor/to_process/`. Não rode o job nem coloque arquivos de teste em `arbor/to_process/` de buckets `prod`/`hom`: gera cobranças (boletos/PIX) reais a partir de dados fictícios e remove o arquivo de origem. Falhas de `transact_write_items` são só logadas (não interrompem o job).
- Não execute o job localmente com credenciais reais apontando para um ambiente com dados reais
- Não rode `serverless deploy`, `aws lambda update-function-code`, `docker push` nem `aws s3 cp` de pacotes; deploy é feito pelo pipeline/humano
- Não chame AWS real nos testes — mocke `boto3` (os testes redirecionam `tempfile` para diretório temporário)
- Não suba credenciais, `.env` ou `.zip`
- Não use `# pragma: no cover` ou `skip` sem motivo documentado
- Não modifique `.gitlab-ci.yml`, `serverless.yml` ou `batch/Dockerfile` sem revisão humana adicional
- Não altere `DEFAULT_CONFIG` (beneficiário, conta, chave PIX, código de transmissão) nem o layout CNAB sem revisão humana adicional
- Não exponha PII ou credenciais em logs
- Não use `git commit --no-verify`
- Não deixe `TODO` sem referência a uma issue
