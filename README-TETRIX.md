# 🐍 API Python Template
![workload](https://img.shields.io/badge/type-api-blue)
![language](https://img.shields.io/badge/language-python-blue)
![framework](https://img.shields.io/badge/fastapi-ready-009688)
![observability](https://img.shields.io/badge/otel-enabled-brightgreen)
![rest](https://img.shields.io/badge/api-restful-green)
![template](https://img.shields.io/badge/template-ready-yellow)

Este projeto é um **template base para APIs Python** com FastAPI, pronto para observabilidade com OpenTelemetry, estrutura limpa com DDD, rastreamento com `traceId`, e logs estruturados em JSON.

---

## 📦 Features

- API REST seguindo boas práticas com FastAPI
- Estrutura baseada em DDD (Domain-Driven Design)
- Log estruturado com suporte a `traceId`
- Observabilidade nativa com OpenTelemetry (OTLP)
- Health check customizado (`/healthz`)
- Documentação automática com Swagger/OpenAPI (FastAPI)
- Exemplo de testes unitários com Pytest
- Pronto para deployment com Docker e GitHub Actions

## Estrutura

```text
src/
├── app/          # inicialização FastAPI, startup e rotas
├── controller/   # handlers HTTP (APIRouter)
├── domain/       # modelos Pydantic de request/response
├── infrastructure/ # logger ECS e configuração OTEL
└── services/     # regras de negócio

tests/
├── conftest.py
├── test_mensagem_controller.py
├── test_mensagem_service.py
└── ...

scripts/
└── start-local.ps1
```

---

## ⚙️ Requisitos
- Python 3.11+
- [Pipenv](https://pipenv.pypa.io/)
- OTEL Collector local (opcional, recomendado)

> ⚠️ **Antes de fazer deploy em produção**, revise o `Pipfile`:
> - Remova dependências que não serão usadas no projeto.
> - Ajuste as versões para versões fixas (ex: `fastapi = "==0.115.0"`) em vez de `"*"`.
> - Confirme que todas as variáveis de ambiente em `.env.example` estão configuradas no ambiente de destino.

### Pre-commit

Para garantir a qualidade e segurança do código, utilize os hooks de pre-commit já configurados no projeto.

**1. Instale as dependências de desenvolvimento:**

```powershell
pipenv install --dev
```

**2. Execute os hooks de pre-commit:**

```bash
pipenv run pre-commit run --all-files > .pre-commit.log
```

O resultado da validação estará disponível no arquivo `.pre-commit.log`.

> **Dica:**
> - Sempre rode o pre-commit antes de abrir um pull request.
> - Consulte o log para detalhes sobre eventuais falhas ou sugestões.

---

## 📡 Endpoints REST

```http
POST /api/v1/mensagens
Content-Type: application/json
```

```json
{
  "mensagem": "Olá mundo"
}
```

Envia uma nova mensagem.

> Observação: este template expõe somente o endpoint `POST /api/v1/mensagens` por padrão.

---

## 🚀 Como executar

Execute os comandos a partir da raiz do projeto:

```powershell
cp .env.example .env
# Edite as variáveis conforme necessário

pipenv install --dev
pipenv run uvicorn src.app.main:app --reload --port 8080
```

No Windows, você também pode utilizar o script:

```powershell
scripts\start-local.ps1
```

---

## 🐳 Docker + Observabilidade
O projeto acompanha:
- `Dockerfile` para build da aplicação
- instrumentação OpenTelemetry para FastAPI
- logging no padrão ECS
- configuração para export de traces OTLP

---

## 🧪 Testes

### Como executar os testes

Execute os comandos a partir da raiz do projeto.

1. Rodar todos os testes:

```sh
pipenv run pytest
```

2. Rodar apenas testes de controller:

```sh
pipenv run pytest tests/test_mensagem_controller.py
```

3. Rodar apenas testes de service:

```sh
pipenv run pytest tests/test_mensagem_service.py
```

---

## 📑 Documentação de API (Swagger/OpenAPI)

O template já está pronto para documentação automática nativa do FastAPI.

Após rodar a aplicação, acesse:
- Swagger UI (via Browser): `http://localhost:8080/docs`
- OpenAPI JSON: `http://localhost:8080/openapi.json`

---



## 🤖 Copilot Skills

### create-endpoint

Este repositório possui uma skill do GitHub Copilot para acelerar a criação de novos endpoints seguindo o padrão do projeto.

- Skill: `.github/skills/create-endpoint.md`
- Objetivo: criar endpoint HTTP em FastAPI/Python no padrão do template (controller + service + domain + validação Pydantic + mapeamento de erro)

#### Como usar no Copilot Chat

Use um prompt como:

```text
Use a skill `create-endpoint` para criar o endpoint `POST /api/v1/mensagens`.

Detalhes:
- method: `POST`
- path: `/api/v1/mensagens`
- controllerTarget: `src/controller/mensagem_controller.py`
- serviceName: `MensagemService`
- requestDomain: { "conteudo": "string" }
- responseDomain: { "mensagem": "string" }
- businessRules: conteudo obrigatório; rejeitar conteúdo vazio
- errorCases: 400 para payload inválido; 422 para regra de negócio; 500 para inesperado
- tests: criar testes unitários de controller e service com cenários de sucesso e erro
```

#### Validação recomendada

```bash
pytest
uvicorn src.app.main:app --reload
```

### documentation-sync

Skill para sincronizar documentação após mudanças de código, reduzindo drift entre implementação e README.

- Skill: `.github/skills/documentation-sync.md`
- Objetivo: atualizar documentação de endpoints, contratos, erros, comandos e evidências.

#### Como usar no Copilot Chat

```text
Use a skill `documentation-sync` com:

- changeSummary: `Novo endpoint POST /my_endpoint com validação, regra de negócio e mapeamento 400/422/500.`
- scope: `api, errors, tests`
- targetFiles: `README.md`
- includeExamples: `true`
```

### architecture-orchestrator

Este repositório agora inclui um agente de arquitetura que:
- recebe um HLD (high-level definition),
- cruza com ADRs do projeto (fonte remota),
- e orquestra skills (como `create-endpoint`) com rastreabilidade.

#### Artefatos da skill
- Skill orquestradora: `.github/skills/architecture-orchestrator.md`
- Template de HLD: `docs/architecture/high-level-definition-template.md`
- ADRs remotas (fonte de verdade): `https://github.com/V-tal/vtal-architecture-playbook/blob/main/docs/04-decisions`

#### Uso rápido (você faz só isso)
1. Preencher HLD com objetivo, escopo, requisitos e critérios de aceite. Duplique o template.
2. Executar prompt com a skill `architecture-orchestrator`.
3. Revisar a saída com rastreabilidade: `HLD -> ADR -> mudanças -> evidências`.

#### O que a skill faz automaticamente
- Executa `./scripts/architecture/fetch-remote-adrs.ps1`.
- Navega recursivamente em `docs/04-decisions` e coleta ADRs `.md`.
- Mapeia ADRs aplicadas e descartadas para o caso.
- Decide e orquestra skills especializadas (ex.: `create-endpoint`) e monta evidências finais.

#### Prompt pronto (copiar e colar)

```text
Use a skill `architecture-orchestrator` com:

- highLevelDefinition: conteúdo de `docs/architecture/hld-my-endpoint.md`
- targetArea: `api`
- nonFunctionalRequirements: `latência p95 < 150ms; logs com traceId; tratamento de erro padronizado`

Retorne:
1) plano de execução,
2) mapeamento ADR,
3) delegação para skills,
4) evidências no formato `evidence`.
```

#### Script utilitário para ADR remota

Uso opcional para troubleshooting, inspeção manual ou auditoria local:

```powershell
./scripts/architecture/fetch-remote-adrs.ps1
```

Exemplos úteis:

```powershell
# manter clone temporário para inspeção local
./scripts/architecture/fetch-remote-adrs.ps1 -KeepClone

# saída JSON + export de manifesto
./scripts/architecture/fetch-remote-adrs.ps1 -OutputFormat json -ExportPath .tmp/adr-manifest.json
```

#### Formato de evidências esperado (orquestrador)

Use este formato de saída ao executar a skill `architecture-orchestrator`:

```text
evidence:
  adrsFetch:
    command: ./scripts/architecture/fetch-remote-adrs.ps1
    status: success|failed
    totalMarkdownFiles: <numero>
  adrsApplied:
    - id: ADR-XXXX
      link: <url>
      rationale: <motivo de aplicação>
  adrsDiscarded:
    - id: ADR-YYYY
      link: <url>
      reason: <motivo de não aplicação>
  traceability:
    hld: <resumo curto>
    changeset:
      - <arquivo>
      - <arquivo>
    tests:
      - <comando>: <resultado>
```
