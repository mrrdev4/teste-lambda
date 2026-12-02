# Playbook de Instrumentação TETRIX — Python

Guia de ajuste cirúrgico para aplicações **Python** (`FastAPI`, `Flask`, `Django`, `worker`, `job`) sem reescrever rotas, handlers ou regras de negócio.

---

## 1. Dependências Obrigatórias (`requirements.txt` ou `pyproject.toml`)

Adicione no `requirements.txt` (ou `pyproject.toml`) preservando os pacotes existentes da aplicação:

```txt
python-json-logger>=3.2.1
opentelemetry-api>=1.30.0
opentelemetry-sdk>=1.30.0
opentelemetry-exporter-otlp-proto-grpc>=1.30.0
opentelemetry-exporter-otlp-proto-http>=1.30.0
opentelemetry-instrumentation-fastapi>=0.51b0
opentelemetry-instrumentation-logging>=0.51b0
opentelemetry-instrumentation-system-metrics>=0.51b0
psutil>=7.0.0
```

> **Dica de Discovery**: Se a aplicação utilizar `Flask`, `requests` ou `httpx`, adicione também `opentelemetry-instrumentation-flask`, `opentelemetry-instrumentation-requests` ou `opentelemetry-instrumentation-httpx` se aplicável.

---

## 2. Módulo de Bootstrap (`observability.py`)

Crie um arquivo `observability.py` no diretório principal da aplicação contendo:
1. **Contrato de Recursos TETRIX** (`build_tetrix_resource()`).
2. **Formatter JSON para Console** (`TetrixConsoleJsonFormatter`) que injeta `trace_id`, `span_id`, `level` e os atributos de recurso no `stdout`.
3. **Configuração de Traces, System Metrics (CPU, Memória RSS, Threads, GC) e Logs OTLP** sem recursão.
4. **Instrumentação automática do framework HTTP** (ex.: `FastAPIInstrumentor.instrument_app(app)`).

```python
"""
TETRIX Local Observability — Python Instrumentation Module
Configura Traces, Metrics (incluindo System/Process Metrics) e Logs (Console JSON + OTLP)
respeitando o contrato comum de Resource Attributes TETRIX.
"""

import logging
import os
import sys
from pythonjsonlogger.json import JsonFormatter

from opentelemetry import metrics, trace
from opentelemetry._logs import set_logger_provider
from opentelemetry.baggage.propagation import W3CBaggagePropagator
from opentelemetry.instrumentation.logging import LoggingInstrumentor
from opentelemetry.instrumentation.system_metrics import SystemMetricsInstrumentor
from opentelemetry.propagate import set_global_textmap
from opentelemetry.propagators.composite import CompositePropagator
from opentelemetry.sdk._logs import LoggerProvider, LoggingHandler
from opentelemetry.sdk._logs.export import BatchLogRecordProcessor
from opentelemetry.sdk.metrics import MeterProvider
from opentelemetry.sdk.metrics.export import PeriodicExportingMetricReader
from opentelemetry.sdk.resources import Resource
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import BatchSpanProcessor
from opentelemetry.trace.propagation.tracecontext import TraceContextTextMapPropagator


def build_tetrix_resource(
    default_service_name: str = "<nome-descoberto>",
    default_domain: str = "<dominio-descoberto>",
    default_version: str = "<versao-descoberta>",
) -> Resource:
    """Constrói o Resource seguindo o contrato comum de atributos TETRIX."""
    return Resource.create(
        {
            "service.name": os.getenv("OTEL_SERVICE_NAME", default_service_name),
            "service.namespace": os.getenv("OTEL_SERVICE_NAMESPACE", "tetrix"),
            "service.version": os.getenv("OTEL_SERVICE_VERSION", default_version),
            "deployment.environment.name": os.getenv("OTEL_DEPLOYMENT_ENVIRONMENT", "development"),
            "service.instance.id": os.getenv("OTEL_SERVICE_INSTANCE_ID", f"python-local-{os.getpid()}"),
            "service.domain": os.getenv("OTEL_SERVICE_DOMAIN", default_domain),
            "telemetry.sdk.name": "opentelemetry",
            "telemetry.sdk.language": "python",
        }
    )


class TetrixConsoleJsonFormatter(JsonFormatter):
    """Formata logs em JSON estruturado no console enriquecendo com trace_id, span_id e atributos de recurso."""

    def __init__(self, resource_attrs: dict, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.resource_attrs = resource_attrs

    def add_fields(self, log_record, record, message_dict):
        super().add_fields(log_record, record, message_dict)
        span = trace.get_current_span()
        ctx = span.get_span_context()
        if ctx and ctx.is_valid:
            log_record["trace_id"] = format(ctx.trace_id, "032x")
            log_record["span_id"] = format(ctx.span_id, "016x")
        else:
            log_record["trace_id"] = getattr(record, "otelTraceID", "")
            log_record["span_id"] = getattr(record, "otelSpanID", "")

        log_record["level"] = record.levelname
        log_record["service.name"] = self.resource_attrs.get("service.name")
        log_record["service.namespace"] = self.resource_attrs.get("service.namespace")
        log_record["service.version"] = self.resource_attrs.get("service.version")
        log_record["deployment.environment.name"] = self.resource_attrs.get("deployment.environment.name")


def setup_observability(
    app=None,
    default_service_name: str = "<nome-descoberto>",
    default_domain: str = "<dominio-descoberto>",
    default_version: str = "<versao-descoberta>",
) -> logging.Logger:
    """Inicializa SDKs de Trace, Metrics e Logs (Console JSON + OTLP) e instrumenta a aplicação."""
    resource = build_tetrix_resource(default_service_name, default_domain, default_version)
    protocol = os.getenv("OTEL_EXPORTER_OTLP_PROTOCOL", "grpc").strip().lower()
    use_http = "http" in protocol

    if use_http:
        endpoint = os.getenv("OTEL_EXPORTER_OTLP_ENDPOINT", "http://localhost:4318").rstrip("/")
        from opentelemetry.exporter.otlp.proto.http._log_exporter import OTLPLogExporter
        from opentelemetry.exporter.otlp.proto.http.metric_exporter import OTLPMetricExporter
        from opentelemetry.exporter.otlp.proto.http.trace_exporter import OTLPSpanExporter

        span_exporter = OTLPSpanExporter(endpoint=f"{endpoint}/v1/traces")
        metric_exporter = OTLPMetricExporter(endpoint=f"{endpoint}/v1/metrics")
        log_exporter = OTLPLogExporter(endpoint=f"{endpoint}/v1/logs")
    else:
        endpoint = os.getenv("OTEL_EXPORTER_OTLP_ENDPOINT", "http://localhost:4317")
        from opentelemetry.exporter.otlp.proto.grpc._log_exporter import OTLPLogExporter
        from opentelemetry.exporter.otlp.proto.grpc.metric_exporter import OTLPMetricExporter
        from opentelemetry.exporter.otlp.proto.grpc.trace_exporter import OTLPSpanExporter

        span_exporter = OTLPSpanExporter(endpoint=endpoint, insecure=True)
        metric_exporter = OTLPMetricExporter(endpoint=endpoint, insecure=True)
        log_exporter = OTLPLogExporter(endpoint=endpoint, insecure=True)

    # 1. Propagadores W3C TraceContext + Baggage
    set_global_textmap(CompositePropagator([TraceContextTextMapPropagator(), W3CBaggagePropagator()]))

    # 2. TracerProvider
    tracer_provider = TracerProvider(resource=resource)
    tracer_provider.add_span_processor(BatchSpanProcessor(span_exporter))
    trace.set_tracer_provider(tracer_provider)

    # 3. MeterProvider + Métricas de Processo/Runtime Python (CPU, Memória RSS, GC, Threads)
    metric_reader = PeriodicExportingMetricReader(metric_exporter, export_interval_millis=15000)
    meter_provider = MeterProvider(resource=resource, metric_readers=[metric_reader])
    metrics.set_meter_provider(meter_provider)
    SystemMetricsInstrumentor().instrument()

    # 4. LoggerProvider: Duplo destino (Console JSON stdout + OTLP Exporter sem recursão)
    logger_provider = LoggerProvider(resource=resource)
    logger_provider.add_log_record_processor(BatchLogRecordProcessor(log_exporter))
    set_logger_provider(logger_provider)

    LoggingInstrumentor().instrument(set_logging_format=False)

    console_handler = logging.StreamHandler(sys.stdout)
    console_handler.setFormatter(
        TetrixConsoleJsonFormatter(
            dict(resource.attributes),
            "%(asctime)s %(levelname)s %(name)s %(message)s",
        )
    )
    otel_handler = LoggingHandler(level=logging.INFO, logger_provider=logger_provider)

    # Configura o root logger para que qualquer logging.getLogger(__name__) existente na app herde o dual output
    root_logger = logging.getLogger()
    root_logger.setLevel(logging.INFO)
    root_logger.handlers.clear()
    root_logger.addHandler(console_handler)
    root_logger.addHandler(otel_handler)

    # Evita recursão dos exporters OTel
    logging.getLogger("opentelemetry").setLevel(logging.WARNING)
    logging.getLogger("urllib3").setLevel(logging.WARNING)

    if app is not None:
        try:
            from opentelemetry.instrumentation.fastapi import FastAPIInstrumentor
            FastAPIInstrumentor.instrument_app(app, tracer_provider=tracer_provider, meter_provider=meter_provider)
        except Exception:
            pass

    return logging.getLogger(default_service_name)
```

---

## 3. Como Acoplar Sem Reescrever a Aplicação

1. **No entrypoint da aplicação (`main.py`, `app.py`, `src/main.py`)**:
   - Logo após instanciar `app = FastAPI(...)` (ou no início do `main.py` caso seja um `job`/`worker`), adicione uma única chamada:
     ```python
     from observability import setup_observability
     setup_observability(app)
     ```
2. **Qualquer `logging.getLogger(...)` já existente nos módulos da aplicação**:
   - Como `setup_observability` anexa `console_handler` (`TetrixConsoleJsonFormatter`) e `otel_handler` (`LoggingHandler`) no root logger (e previne recursão no namespace `opentelemetry`), todos os logs existentes passam imediatamente a emitir JSON com `trace_id` e `span_id` no console e via OTLP sem alterar nenhuma linha nos services/routers.
