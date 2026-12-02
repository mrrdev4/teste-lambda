# Playbook de Instrumentação TETRIX — Go

Guia de ajuste cirúrgico para aplicações **Go** (`api`, `bff`, `worker`, `job`) sem reescrever regras de negócio.

---

## 1. Dependências Obrigatórias (`go.mod`)

Adicione os pacotes oficiais do OpenTelemetry e `zap` executando `go get` ou atualizando o `go.mod` seguido de `go mod tidy`:

```bash
go get \
  go.opentelemetry.io/otel@v1.35.0 \
  go.opentelemetry.io/otel/sdk@v1.35.0 \
  go.opentelemetry.io/otel/metric@v1.35.0 \
  go.opentelemetry.io/otel/sdk/metric@v1.35.0 \
  go.opentelemetry.io/otel/trace@v1.35.0 \
  go.opentelemetry.io/otel/log@v0.11.0 \
  go.opentelemetry.io/otel/sdk/log@v0.11.0 \
  go.opentelemetry.io/otel/exporters/otlp/otlptrace/otlptracegrpc@v1.35.0 \
  go.opentelemetry.io/otel/exporters/otlp/otlptrace/otlptracehttp@v1.35.0 \
  go.opentelemetry.io/otel/exporters/otlp/otlpmetric/otlpmetricgrpc@v1.35.0 \
  go.opentelemetry.io/otel/exporters/otlp/otlpmetric/otlpmetrichttp@v1.35.0 \
  go.opentelemetry.io/otel/exporters/otlp/otlplog/otlploggrpc@v0.11.0 \
  go.opentelemetry.io/otel/exporters/otlp/otlplog/otlploghttp@v0.11.0 \
  go.opentelemetry.io/contrib/instrumentation/net/http/otelhttp@v0.60.0 \
  go.opentelemetry.io/contrib/instrumentation/runtime@v0.60.0 \
  go.opentelemetry.io/contrib/bridges/otelzap@v0.10.0 \
  go.uber.org/zap@v1.27.0
```

---

## 2. Módulo de Bootstrap (`observability.go`)

Crie (ou integre ao pacote de infraestrutura/logger existente da aplicação) um arquivo `observability.go` que configure:
1. **Contrato de Recursos TETRIX** (`service.name`, `service.namespace`, `service.version`, `deployment.environment.name`, `service.instance.id`, `service.domain`, `telemetry.sdk.name`, `telemetry.sdk.language`).
2. **Suporte híbrido gRPC (`localhost:4317`) e HTTP (`localhost:4318`)** via `OTEL_EXPORTER_OTLP_PROTOCOL`.
3. **TracerProvider** + Propagadores W3C (`TraceContext` e `Baggage`).
4. **MeterProvider** + `runtime.Start` para métricas de Go Runtime (Goroutines, Heap, GC).
5. **LoggerProvider** + `zapcore.NewTee` unindo Console JSON (`os.Stdout`) e `otelzap.NewCore` (exportação OTLP).

```go
package observability // Ajuste o nome do package conforme onde o arquivo for posicionado

import (
	"context"
	"os"
	"strings"
	"time"

	"go.opentelemetry.io/contrib/bridges/otelzap"
	"go.opentelemetry.io/contrib/instrumentation/runtime"
	"go.opentelemetry.io/otel"
	"go.opentelemetry.io/otel/attribute"
	"go.opentelemetry.io/otel/exporters/otlp/otlplog/otlploggrpc"
	"go.opentelemetry.io/otel/exporters/otlp/otlplog/otlploghttp"
	"go.opentelemetry.io/otel/exporters/otlp/otlpmetric/otlpmetricgrpc"
	"go.opentelemetry.io/otel/exporters/otlp/otlpmetric/otlpmetrichttp"
	"go.opentelemetry.io/otel/exporters/otlp/otlptrace/otlptracegrpc"
	"go.opentelemetry.io/otel/exporters/otlp/otlptrace/otlptracehttp"
	"go.opentelemetry.io/otel/log/global"
	"go.opentelemetry.io/otel/propagation"
	sdklog "go.opentelemetry.io/otel/sdk/log"
	sdkmetric "go.opentelemetry.io/otel/sdk/metric"
	"go.opentelemetry.io/otel/sdk/resource"
	sdktrace "go.opentelemetry.io/otel/sdk/trace"
	semconv "go.opentelemetry.io/otel/semconv/v1.26.0"
	"go.opentelemetry.io/otel/trace"
	"go.uber.org/zap"
	"go.uber.org/zap/zapcore"
)

func envOrDefault(key, fallback string) string {
	if v := strings.TrimSpace(os.Getenv(key)); v != "" {
		return v
	}
	return fallback
}

func buildResource(defaultServiceName, defaultDomain, defaultVersion string) (*resource.Resource, error) {
	serviceName := envOrDefault("OTEL_SERVICE_NAME", defaultServiceName)
	serviceNamespace := envOrDefault("OTEL_SERVICE_NAMESPACE", "tetrix")
	serviceVersion := envOrDefault("OTEL_SERVICE_VERSION", defaultVersion)
	environment := envOrDefault("OTEL_DEPLOYMENT_ENVIRONMENT", "development")
	instanceID := envOrDefault("OTEL_SERVICE_INSTANCE_ID", "go-local-01")
	domain := envOrDefault("OTEL_SERVICE_DOMAIN", defaultDomain)

	return resource.Merge(
		resource.Default(),
		resource.NewWithAttributes(
			semconv.SchemaURL,
			semconv.ServiceName(serviceName),
			semconv.ServiceNamespace(serviceNamespace),
			semconv.ServiceVersion(serviceVersion),
			semconv.ServiceInstanceID(instanceID),
			attribute.String("deployment.environment.name", environment),
			attribute.String("service.domain", domain),
			attribute.String("telemetry.sdk.name", "opentelemetry"),
			attribute.String("telemetry.sdk.language", "go"),
		),
	)
}

// InitObservability inicializa Traces, Metrics (com runtime Go) e Logs (Console JSON + OTLP).
func InitObservability(ctx context.Context, defaultServiceName, defaultDomain, defaultVersion string) (*zap.Logger, func(context.Context) error, error) {
	res, err := buildResource(defaultServiceName, defaultDomain, defaultVersion)
	if err != nil {
		return nil, nil, err
	}

	protocol := strings.ToLower(envOrDefault("OTEL_EXPORTER_OTLP_PROTOCOL", "grpc"))
	useHTTP := strings.Contains(protocol, "http")

	var (
		traceExp  sdktrace.SpanExporter
		metricExp sdkmetric.Exporter
		logExp    sdklog.Exporter
	)

	if useHTTP {
		endpoint := strings.TrimPrefix(strings.TrimPrefix(envOrDefault("OTEL_EXPORTER_OTLP_ENDPOINT", "http://localhost:4318"), "http://"), "https://")
		traceExp, err = otlptracehttp.New(ctx, otlptracehttp.WithEndpoint(endpoint), otlptracehttp.WithInsecure())
		if err != nil {
			return nil, nil, err
		}
		metricExp, err = otlpmetrichttp.New(ctx, otlpmetrichttp.WithEndpoint(endpoint), otlpmetrichttp.WithInsecure())
		if err != nil {
			return nil, nil, err
		}
		logExp, err = otlploghttp.New(ctx, otlploghttp.WithEndpoint(endpoint), otlploghttp.WithInsecure())
		if err != nil {
			return nil, nil, err
		}
	} else {
		endpoint := strings.TrimPrefix(strings.TrimPrefix(envOrDefault("OTEL_EXPORTER_OTLP_ENDPOINT", "localhost:4317"), "http://"), "https://")
		traceExp, err = otlptracegrpc.New(ctx, otlptracegrpc.WithEndpoint(endpoint), otlptracegrpc.WithInsecure())
		if err != nil {
			return nil, nil, err
		}
		metricExp, err = otlpmetricgrpc.New(ctx, otlpmetricgrpc.WithEndpoint(endpoint), otlpmetricgrpc.WithInsecure())
		if err != nil {
			return nil, nil, err
		}
		logExp, err = otlploggrpc.New(ctx, otlploggrpc.WithEndpoint(endpoint), otlploggrpc.WithInsecure())
		if err != nil {
			return nil, nil, err
		}
	}

	tp := sdktrace.NewTracerProvider(
		sdktrace.WithBatcher(traceExp),
		sdktrace.WithResource(res),
	)
	otel.SetTracerProvider(tp)
	otel.SetTextMapPropagator(propagation.NewCompositeTextMapPropagator(
		propagation.TraceContext{},
		propagation.Baggage{},
	))

	mp := sdkmetric.NewMeterProvider(
		sdkmetric.WithReader(sdkmetric.NewPeriodicReader(metricExp, sdkmetric.WithInterval(15*time.Second))),
		sdkmetric.WithResource(res),
	)
	otel.SetMeterProvider(mp)
	_ = runtime.Start(runtime.WithMinimumReadMemStatsInterval(15 * time.Second))

	lp := sdklog.NewLoggerProvider(
		sdklog.WithProcessor(sdklog.NewBatchProcessor(logExp)),
		sdklog.WithResource(res),
	)
	global.SetLoggerProvider(lp)

	encoderCfg := zapcore.EncoderConfig{
		TimeKey:        "@timestamp",
		LevelKey:       "level",
		NameKey:        "logger",
		CallerKey:      "caller",
		MessageKey:     "message",
		StacktraceKey:  "stacktrace",
		EncodeTime:     zapcore.ISO8601TimeEncoder,
		EncodeLevel:    zapcore.CapitalLevelEncoder,
		EncodeDuration: zapcore.SecondsDurationEncoder,
		EncodeCaller:   zapcore.ShortCallerEncoder,
	}

	consoleCore := zapcore.NewCore(
		zapcore.NewJSONEncoder(encoderCfg),
		zapcore.AddSync(os.Stdout),
		zapcore.InfoLevel,
	)
	otelCore := otelzap.NewCore(defaultServiceName, otelzap.WithLoggerProvider(lp))

	logger := zap.New(zapcore.NewTee(consoleCore, otelCore), zap.AddCaller())

	shutdown := func(shutdownCtx context.Context) error {
		_ = logger.Sync()
		_ = lp.Shutdown(shutdownCtx)
		_ = mp.Shutdown(shutdownCtx)
		return tp.Shutdown(shutdownCtx)
	}

	return logger, shutdown, nil
}

// LogWithContext injeta trace_id e span_id no JSON do console e preserva o ctx para o otelzap.
func LogWithContext(ctx context.Context, logger *zap.Logger) *zap.Logger {
	if logger == nil {
		return zap.NewNop()
	}
	if ctx == nil {
		return logger
	}
	spanCtx := trace.SpanContextFromContext(ctx)
	fields := []zap.Field{zap.Any("ctx", ctx)}
	if spanCtx.IsValid() {
		fields = append(fields,
			zap.String("trace_id", spanCtx.TraceID().String()),
			zap.String("span_id", spanCtx.SpanID().String()),
		)
	}
	return logger.With(fields...)
}
```

---

## 3. Como Acoplar Sem Reescrever a Aplicação

1. **Se a aplicação já possui uma fábrica de Logger (ex.: `NewLogger()` ou `utils.NewUtils(ctx)`)**:
   - **Não substitua** as chamadas de log nos services/controllers.
   - Acoplamento cirúrgico: na função que constrói o `*zap.Logger` existente, adicione o `otelzap.NewCore(..., otelzap.WithLoggerProvider(global.GetLoggerProvider()))` via `zapcore.NewTee(existingCore, otelCore)`.
   - Onde o logger é enriquecido por request/contexto (ex.: middleware ou helper de request), adicione `trace_id` e `span_id` extraídos de `trace.SpanContextFromContext(ctx)` e `zap.Any("ctx", ctx)`.
2. **No `main.go` (Inicialização e Shutdown)**:
   - Chame `InitObservability` logo no início de `main()` e registre `defer shutdown(shutdownCtx)`.
3. **No Servidor HTTP (`net/http`, `gorilla/mux`, `chi`, `gin`, `echo`)**:
   - Envolva o `http.Handler` raiz com `otelhttp.NewHandler(rootHandler, serviceName)` (se ainda não estiver envolvido).
   - Se a aplicação já expõe `/metrics` via `promhttp`, **preserve o endpoint `/metrics` intacto** (o Collector local também faz scrape dele).
4. **Em Clientes HTTP de Saída (`http.Client`)**:
   - Se houver criação centralizada de `&http.Client{Transport: ...}`, envolva o `Transport` com `otelhttp.NewTransport(...)` para propagar o header `traceparent` automaticamente.
