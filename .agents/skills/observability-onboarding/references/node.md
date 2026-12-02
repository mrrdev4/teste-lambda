# Playbook de Instrumentação TETRIX — Node.js / TypeScript

Guia de ajuste cirúrgico para aplicações **Node.js / TypeScript** (`api`, `bff`, `worker`, `job`) sem reescrever rotas, controllers ou regras de negócio.

---

## 1. Dependências Obrigatórias (`package.json`)

Adicione no `dependencies` do `package.json` (preservando todas as dependências atuais da aplicação):

```json
{
  "dependencies": {
    "@opentelemetry/api": "^1.9.0",
    "@opentelemetry/api-logs": "^0.200.0",
    "@opentelemetry/core": "^2.0.0",
    "@opentelemetry/exporter-logs-otlp-grpc": "^0.200.0",
    "@opentelemetry/exporter-logs-otlp-http": "^0.200.0",
    "@opentelemetry/exporter-metrics-otlp-grpc": "^0.200.0",
    "@opentelemetry/exporter-metrics-otlp-http": "^0.200.0",
    "@opentelemetry/exporter-trace-otlp-grpc": "^0.200.0",
    "@opentelemetry/exporter-trace-otlp-http": "^0.200.0",
    "@opentelemetry/instrumentation-express": "^0.48.0",
    "@opentelemetry/instrumentation-http": "^0.200.0",
    "@opentelemetry/instrumentation-runtime-node": "^0.14.0",
    "@opentelemetry/resources": "^2.0.0",
    "@opentelemetry/sdk-logs": "^0.200.0",
    "@opentelemetry/sdk-metrics": "^2.0.0",
    "@opentelemetry/sdk-node": "^0.200.0"
  }
}
```

> **Dica de Discovery**: Se a aplicação usar Fastify ou NestJS em vez de Express, inclua `@opentelemetry/instrumentation-fastify` ou `@opentelemetry/instrumentation-nestjs-core` correspondente.

---

## 2. Módulo de Bootstrap (`src/instrumentation.ts` ou `src/instrumentation.js`)

Crie o arquivo `instrumentation.ts` (ou `.js` se o projeto for JavaScript puro) na pasta de código-fonte principal (`src/`):

```typescript
import { NodeSDK } from '@opentelemetry/sdk-node';
import { resourceFromAttributes } from '@opentelemetry/resources';
import { CompositePropagator, W3CBaggagePropagator, W3CTraceContextPropagator } from '@opentelemetry/core';
import { PeriodicExportingMetricReader } from '@opentelemetry/sdk-metrics';
import { BatchLogRecordProcessor } from '@opentelemetry/sdk-logs';
import { OTLPTraceExporter as OTLPTraceExporterHttp } from '@opentelemetry/exporter-trace-otlp-http';
import { OTLPMetricExporter as OTLPMetricExporterHttp } from '@opentelemetry/exporter-metrics-otlp-http';
import { OTLPLogExporter as OTLPLogExporterHttp } from '@opentelemetry/exporter-logs-otlp-http';
import { OTLPTraceExporter as OTLPTraceExporterGrpc } from '@opentelemetry/exporter-trace-otlp-grpc';
import { OTLPMetricExporter as OTLPMetricExporterGrpc } from '@opentelemetry/exporter-metrics-otlp-grpc';
import { OTLPLogExporter as OTLPLogExporterGrpc } from '@opentelemetry/exporter-logs-otlp-grpc';
import { HttpInstrumentation } from '@opentelemetry/instrumentation-http';
import { ExpressInstrumentation } from '@opentelemetry/instrumentation-express';
import { RuntimeNodeInstrumentation } from '@opentelemetry/instrumentation-runtime-node';

const protocol = (process.env.OTEL_EXPORTER_OTLP_PROTOCOL || 'http/protobuf').toLowerCase();
const isGrpc = protocol === 'grpc';

const defaultEndpoint = isGrpc ? 'http://localhost:4317' : 'http://localhost:4318';
const baseEndpoint = (process.env.OTEL_EXPORTER_OTLP_ENDPOINT || defaultEndpoint).replace(/\/$/, '');

export const tetrixResourceAttributes = {
  'service.name': process.env.OTEL_SERVICE_NAME || '<nome-descoberto>',
  'service.namespace': process.env.OTEL_SERVICE_NAMESPACE || 'tetrix',
  'service.version': process.env.OTEL_SERVICE_VERSION || '<versao-descoberta>',
  'deployment.environment.name': process.env.OTEL_DEPLOYMENT_ENVIRONMENT || 'development',
  'service.instance.id': process.env.OTEL_SERVICE_INSTANCE_ID || `node-local-${process.pid}`,
  'service.domain': process.env.OTEL_SERVICE_DOMAIN || '<dominio-descoberto>',
  'telemetry.sdk.name': 'opentelemetry',
  'telemetry.sdk.language': 'nodejs',
};

const traceExporter = isGrpc
  ? new OTLPTraceExporterGrpc({ url: baseEndpoint })
  : new OTLPTraceExporterHttp({ url: `${baseEndpoint}/v1/traces` });

const metricExporter = isGrpc
  ? new OTLPMetricExporterGrpc({ url: baseEndpoint })
  : new OTLPMetricExporterHttp({ url: `${baseEndpoint}/v1/metrics` });

const logExporter = isGrpc
  ? new OTLPLogExporterGrpc({ url: baseEndpoint })
  : new OTLPLogExporterHttp({ url: `${baseEndpoint}/v1/logs` });

export const sdk = new NodeSDK({
  resource: resourceFromAttributes(tetrixResourceAttributes),
  traceExporter,
  metricReader: new PeriodicExportingMetricReader({
    exporter: metricExporter,
    exportIntervalMillis: 15000,
  }),
  logRecordProcessor: new BatchLogRecordProcessor(logExporter),
  textMapPropagator: new CompositePropagator({
    propagators: [new W3CTraceContextPropagator(), new W3CBaggagePropagator()],
  }),
  instrumentations: [
    new HttpInstrumentation(),
    new ExpressInstrumentation(),
    new RuntimeNodeInstrumentation({ monitoringPrecision: 5000 }),
  ],
});

sdk.start();

const gracefulShutdown = () => {
  sdk.shutdown().finally(() => process.exit(0));
};
process.once('SIGTERM', gracefulShutdown);
process.once('SIGINT', gracefulShutdown);
```

---

## 3. Ajuste de Logs Dual (Console JSON com `trace_id`/`span_id` + OTLP)

Crie ou adapte o módulo de logger da aplicação (`src/logger.ts` ou o logger existente detectado no Discovery) para que os logs saiam em **JSON estruturado no stdout** com `trace_id` e `span_id` E sejam emitidos via `@opentelemetry/api-logs`:

```typescript
import { context, trace } from '@opentelemetry/api';
import { logs, SeverityNumber } from '@opentelemetry/api-logs';
import { tetrixResourceAttributes } from './instrumentation';

const otelLogger = logs.getLogger(tetrixResourceAttributes['service.name'], tetrixResourceAttributes['service.version']);

export type LogLevel = 'INFO' | 'WARN' | 'ERROR' | 'DEBUG';

const severityMap: Record<LogLevel, SeverityNumber> = {
  DEBUG: SeverityNumber.DEBUG,
  INFO: SeverityNumber.INFO,
  WARN: SeverityNumber.WARN,
  ERROR: SeverityNumber.ERROR,
};

export function emitStructuredLog(
  level: LogLevel,
  message: string,
  extraAttributes: Record<string, unknown> = {}
): void {
  const activeContext = context.active();
  const activeSpan = trace.getSpan(activeContext);
  const spanContext = activeSpan?.spanContext();

  const traceId = spanContext?.traceId || '';
  const spanId = spanContext?.spanId || '';

  const consolePayload = {
    '@timestamp': new Date().toISOString(),
    level,
    message,
    trace_id: traceId,
    span_id: spanId,
    'service.name': tetrixResourceAttributes['service.name'],
    'service.namespace': tetrixResourceAttributes['service.namespace'],
    'service.version': tetrixResourceAttributes['service.version'],
    'deployment.environment.name': tetrixResourceAttributes['deployment.environment.name'],
    ...extraAttributes,
  };

  process.stdout.write(`${JSON.stringify(consolePayload)}\n`);

  otelLogger.emit({
    severityNumber: severityMap[level],
    severityText: level,
    body: JSON.stringify(consolePayload),
    context: activeContext,
    attributes: {
      ...(traceId ? { trace_id: traceId, span_id: spanId } : {}),
    },
  });
}
```

### Como acoplar sem reescrever chamadas existentes:
- **Se a aplicação já possui um wrapper de logger** (ex.: `logger.info(...)` usando `winston`, `pino` ou wrapper próprio): injete um `mixin`/`format` no logger existente que adicione `trace_id`, `span_id` e os atributos de recurso TETRIX no JSON do console e chame `otelLogger.emit(...)` em um transport/hook secundário.
- **No entrypoint da aplicação** (`src/main.ts`, `src/index.ts` ou `src/server.ts`):
  - Adicione `import './instrumentation';` como a **primeira linha absoluta** do arquivo de entrada (antes de importar `express`, `http`, etc.).
  - Se houver scripts de start no `package.json`, preserve-os ou adicione preload (`--import` / `--require`) conforme o setup do projeto.
