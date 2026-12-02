---
name: observability-onboarding
description: >-
  Realiza o discovery em aplicações Go, Java, Node.js ou Python e instrumenta a
  aplicação de forma cirúrgica e não destrutiva para ser observada pela stack
  TETRIX (LGTM + OpenTelemetry Collector). Use esta skill quando o usuário pedir
  para tornar uma aplicação observável, configurar OpenTelemetry (Traces,
  Métricas de Runtime/HTTP e Logs estruturados com trace_id/span_id), importar
  bibliotecas de telemetria ou ajustar templates de logs sem reescrever a
  arquitetura ou regras de negócio existentes.
---

# Skill: observability-onboarding

Guia de procedimentos para **Discovery** e **Instrumentação Cirúrgica (Zero-Rewrite)** de qualquer aplicação **Go**, **Java**, **Node.js** ou **Python** para o contrato de observabilidade **TETRIX (LGTM + OpenTelemetry Collector)**.

---

## 1. Regras de Ouro (Invariantes Obrigatórias)

1. **Proibido Reescrever a Aplicação**:
   - **Nunca** altere regras de negócio, contratos de payload HTTP, assinaturas de domínio ou arquitetura de pastas existente.
   - **Apenas acople** a inicialização do SDK OpenTelemetry no entrypoint, nos middlewares/instrumentadores HTTP/Worker e no pipeline do logger existente.
2. **Portabilidade e Agnosticismo de Repositório**:
   - **Nunca** assuma caminhos hardcoded de um único projeto. Todo ajuste deve partir da Fase 1 (**Discovery**) inspecionando os arquivos reais do repositório-alvo.
3. **Três Pilares Simultâneos via SDK Oficial (Sem Agentes Externos)**:
   - **Traces**: Exportação OTLP + Propagação W3C (`tracecontext,baggage`) + Instrumentação de entrada/saída HTTP.
   - **Métricas**: Exportação OTLP periódica (`15s`) + Métricas de Runtime/Processo obrigatórias (JVM, Go Runtime, V8/Event Loop Node.js, CPython/System Metrics). Preservar `/metrics` (Prometheus) caso já exista na aplicação.
   - **Logs (Dual Output)**:
     1. **Console (`stdout`)**: JSON estruturado enriquecido com `trace_id`, `span_id`, `@timestamp` (ou `asctime`), `level`, `message` e atributos de recurso TETRIX.
     2. **OTLP Exporter**: Envio simultâneo de `LogRecord` para o OpenTelemetry Collector preservando o `Context` ativo (para correlação automática Log ↔ Trace no Grafana/Loki/Tempo).
4. **Resiliência e Graceful Shutdown**:
   - Se o Collector (`localhost:4317` ou `localhost:4318`) estiver indisponível, a aplicação **não deve falhar no startup nem bloquear requisições**.
   - Sempre registrar o hook de `Shutdown` dos providers (`TracerProvider`, `MeterProvider`, `LoggerProvider`) no encerramento do processo (`SIGTERM`/`SIGINT`).

---

## 2. Fase 1 — Discovery Automatizado da Aplicação

Antes de editar qualquer arquivo, execute o inventário da aplicação-alvo seguindo esta ordem:

### Passo 1.1: Detectar Linguagem, Gerenciador de Pacotes e Entrypoint
Inspecione a raiz (ou subdiretório indicado pelo usuário) procurando por:
- **Go**: `go.mod` → localize `func main()` (ex.: `main.go`, `cmd/*/main.go`).
- **Java**: `pom.xml` ou `build.gradle` / `build.gradle.kts` → localize `@SpringBootApplication` e arquivos em `src/main/resources/` (`application.yaml`, `application.yml`, `application.properties`, `logback-spring.xml`).
- **Node.js / TypeScript**: `package.json` (`tsconfig.json`) → inspecione `scripts.start`, `scripts.dev`, `main` e o arquivo de bootstrap (ex.: `src/main.ts`, `src/index.ts`, `src/server.ts`, `index.js`).
- **Python**: `requirements.txt`, `pyproject.toml` ou `Pipfile` → localize a instância da aplicação (`FastAPI()`, `Flask(__name__)`, ou script principal `main.py` / `app.py`).

### Passo 1.2: Extrair Metadados do Contrato de Recursos TETRIX
Extraia automaticamente os metadados do serviço inspecionando (nesta ordem de prioridade):
1. `catalog-info.yaml` (`metadata.name`, `spec.domain` / `spec.system`, `metadata.annotations`)
2. `.env` ou `.env.example`
3. Manifesto de build (`pom.xml` `<artifactId>`/`<version>`, `package.json` `name`/`version`, `go.mod` `module`, `pyproject.toml`)
4. Nome do diretório raiz do projeto (fallback)

Monte o mapa de atributos do **Contrato Comum de Recursos TETRIX**:

| Atributo OpenTelemetry | Variável de Ambiente | Fallback Automático |
| :--- | :--- | :--- |
| `service.name` | `OTEL_SERVICE_NAME` | Nome descoberto no Passo 1.2 (ex.: `meu-servico-tetrix`) |
| `service.namespace` | `OTEL_SERVICE_NAMESPACE` | `tetrix` |
| `service.version` | `OTEL_SERVICE_VERSION` | Versão do manifesto ou `1.0.0` |
| `deployment.environment.name` | `OTEL_DEPLOYMENT_ENVIRONMENT` | `development` |
| `service.instance.id` | `OTEL_SERVICE_INSTANCE_ID` | `<lang>-local-01` (ou PID do processo) |
| `service.domain` | `OTEL_SERVICE_DOMAIN` | Domínio extraído do `catalog-info.yaml` ou `enterprise` |
| `telemetry.sdk.name` | *(Automático no SDK)* | `opentelemetry` |
| `telemetry.sdk.language` | *(Automático no SDK)* | `go` \| `java` \| `nodejs` \| `python` |

### Passo 1.3: Mapear estado atual de Servidor HTTP, Logger e Telemetria
Verifique no código existente:
- **Servidor HTTP / Workload**: Qual roteador/framework é usado (`net/http`, `gorilla/mux`, `gin`, `echo`, `chi`, `Spring Web`, `Express`, `Fastify`, `NestJS`, `FastAPI`, `Flask`) ou se é um `worker`/`job` sem servidor HTTP.
- **Logger atual**: A aplicação já usa um logger estruturado (`zap`, `slog`, `logrus`, `SLF4J/Logback`, `pino`, `winston`, `console`, `logging`)?
  - *Regra*: Se já existir um logger encapsulado na aplicação (ex.: `utils.NewLogger`, `core/shared/utils`, `src/logger.ts`), **adapte o core/handler interno desse logger** para adicionar o `Tee`/appender OTLP e os campos `trace_id`/`span_id`, evitando tocar nas chamadas de log espalhadas pela aplicação.
- **Telemetria pré-existente**: Verifique se já há `/metrics` (Prometheus), `otelhttp`, `TracerProvider` parcial, ou dependências OTel antigas para reaproveitar e complementar sem duplicar registros.

---

## 3. Fase 2 — Aplicação do Playbook por Linguagem

Após concluir o Discovery, leia **apenas** o guia de referência correspondente à linguagem detectada e aplique os ajustes mínimos:

- **Go**: Leia [references/go.md](./references/go.md)
- **Java / Spring Boot**: Leia [references/java.md](./references/java.md)
- **Node.js / TypeScript**: Leia [references/node.md](./references/node.md)
- **Python**: Leia [references/python.md](./references/python.md)

---

## 4. Fase 3 — Padronização de Variáveis de Ambiente (`.env` e `.env.example`)

Adicione (preservando todas as variáveis já existentes na aplicação) o bloco de observabilidade no `.env` e/ou `.env.example`:

```dotenv
# ==============================================================================
# TETRIX Observability (OpenTelemetry SDK -> OTel Collector LGTM)
# ==============================================================================
OTEL_SERVICE_NAME=<nome-descoberto>
OTEL_SERVICE_NAMESPACE=tetrix
OTEL_SERVICE_VERSION=<versao-descoberta>
OTEL_DEPLOYMENT_ENVIRONMENT=development
OTEL_SERVICE_INSTANCE_ID=<lang>-local-01
OTEL_SERVICE_DOMAIN=<dominio-descoberto>
OTEL_EXPORTER_OTLP_ENDPOINT=http://localhost:4318
OTEL_EXPORTER_OTLP_PROTOCOL=http/protobuf
OTEL_TRACES_EXPORTER=otlp
OTEL_METRICS_EXPORTER=otlp
OTEL_LOGS_EXPORTER=otlp
OTEL_PROPAGATORS=tracecontext,baggage
```

> **Nota sobre Protocolo Default**:
> - **Java** e **Node.js** usam `http/protobuf` (`http://localhost:4318`) como default.
> - **Go** e **Python** suportam `grpc` (`localhost:4317`) e `http/protobuf` (`http://localhost:4318`) dinamicamente via `OTEL_EXPORTER_OTLP_PROTOCOL`.

---

## 5. Fase 4 — Validação Prática (Build, Testes e Conectividade OTLP)

Nunca finalize sem validar que a aplicação continua compilando, passando nos testes e emitindo telemetria válida:

1. **Compilação e Resolução de Dependências**:
   - **Go**: `go mod tidy && go build ./...`
   - **Java**: `mvn test-compile` (ou `./gradlew compileJava`)
   - **Node.js**: `npm install && npm run build` (se TypeScript)
   - **Python**: `pip install -r requirements.txt && python -m py_compile <arquivos_alterados>`
2. **Testes Unitários Existentes**:
   - Execute a suíte de testes do projeto (`go test ./...`, `mvn test`, `npm test`, `pytest`) para garantir **regressão zero**.
3. **Verificação Viva contra a Stack (`localhost:4317` / `localhost:4318` / `localhost:13133`)**:
   - Verifique se o OpenTelemetry Collector local está ativo (`http://localhost:13133/` ou portas `4317`/`4318`).
   - Se estiver ativo e a aplicação puder ser iniciada localmente, dispare 1 requisição de teste (ex.: `/healthz` ou rota principal) e confirme:
     - Saída de log JSON no `stdout` contendo `trace_id`, `span_id` e `service.name`.
     - Recebimento sem erros de exportação OTLP.

---

## 6. Formato do Relatório Final ao Usuário

Ao concluir, apresente um resumo conciso contendo:
1. **Resultado do Discovery**: Linguagem, framework/workload, logger detectado e valores aplicados no Contrato de Recursos TETRIX.
2. **Arquivos Criados/Modificados**: Links clicáveis para cada arquivo alterado e o papel da mudança.
3. **Evidência de Validação**: Status do build, testes e verificação de logs/OTLP.
4. **Como Testar no Grafana (`http://localhost:3000`)**: Comando para subir a app e quais dashboards da stack consultar.
