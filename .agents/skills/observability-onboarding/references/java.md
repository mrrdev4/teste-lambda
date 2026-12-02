# Playbook de Instrumentação TETRIX — Java / Spring Boot

Guia de ajuste cirúrgico para aplicações **Java / Spring Boot** (`api`, `bff`, `worker`, `job`) utilizando o **OpenTelemetry Spring Boot Starter oficial** (sem necessidade de `-javaagent` externo e sem tocar nas classes de negócio).

---

## 1. Dependências no `pom.xml` (ou `build.gradle`)

Inspecione o `pom.xml` da aplicação:

1. **Em `<properties>`**, garanta as propriedades de versão (respeitando versões superiores caso já existam):
   ```xml
   <opentelemetry.version>1.47.0</opentelemetry.version>
   <opentelemetry-instrumentation.version>2.13.1-alpha</opentelemetry-instrumentation.version>
   ```
2. **Em `<dependencyManagement><dependencies>`**, importe os BOMs do OpenTelemetry:
   ```xml
   <dependency>
       <groupId>io.opentelemetry</groupId>
       <artifactId>opentelemetry-bom</artifactId>
       <version>${opentelemetry.version}</version>
       <type>pom</type>
       <scope>import</scope>
   </dependency>
   <dependency>
       <groupId>io.opentelemetry.instrumentation</groupId>
       <artifactId>opentelemetry-instrumentation-bom-alpha</artifactId>
       <version>${opentelemetry-instrumentation.version}</version>
       <type>pom</type>
       <scope>import</scope>
   </dependency>
   ```
3. **Em `<dependencies>`**, adicione (sem remover nenhuma dependência existente):
   ```xml
   <!-- OpenTelemetry Spring Boot Starter Oficial (HTTP, JDBC, Kafka, JVM Runtime, OTLP) -->
   <dependency>
       <groupId>io.opentelemetry.instrumentation</groupId>
       <artifactId>opentelemetry-spring-boot-starter</artifactId>
   </dependency>
   <dependency>
       <groupId>io.opentelemetry</groupId>
       <artifactId>opentelemetry-exporter-otlp</artifactId>
   </dependency>
   <!-- Appender Oficial OpenTelemetry para Logback (Exporta Logs via OTLP) -->
   <dependency>
       <groupId>io.opentelemetry.instrumentation</groupId>
       <artifactId>opentelemetry-logback-appender-1.0</artifactId>
   </dependency>
   <!-- MDC Instrumentation para injetar trace_id e span_id automaticamente no JSON do Console -->
   <dependency>
       <groupId>io.opentelemetry.instrumentation</groupId>
       <artifactId>opentelemetry-logback-mdc-1.0</artifactId>
   </dependency>
   <!-- Codificador JSON Estruturado no Console (Padrão TETRIX) -->
   <dependency>
       <groupId>net.logstash.logback</groupId>
       <artifactId>logstash-logback-encoder</artifactId>
       <version>8.0</version>
   </dependency>
   ```

---

## 2. Configuração do `application.yaml` / `application.properties`

Mescle (sem sobrescrever configurações existentes de porta, banco de dados, Kafka ou segurança) o bloco `otel` no `src/main/resources/application.yaml` (ou equivalente `.properties`):

```yaml
otel:
  service:
    name: ${OTEL_SERVICE_NAME:<nome-descoberto>}
  resource:
    attributes:
      service.namespace: ${OTEL_SERVICE_NAMESPACE:tetrix}
      service.version: ${OTEL_SERVICE_VERSION:<versao-descoberta>}
      deployment.environment.name: ${OTEL_DEPLOYMENT_ENVIRONMENT:development}
      service.instance.id: ${OTEL_SERVICE_INSTANCE_ID:java-local-01}
      service.domain: ${OTEL_SERVICE_DOMAIN:<dominio-descoberto>}
  traces:
    exporter: ${OTEL_TRACES_EXPORTER:otlp}
  metrics:
    exporter: ${OTEL_METRICS_EXPORTER:otlp}
  logs:
    exporter: ${OTEL_LOGS_EXPORTER:otlp}
  exporter:
    otlp:
      endpoint: ${OTEL_EXPORTER_OTLP_ENDPOINT:http://localhost:4318}
      protocol: ${OTEL_EXPORTER_OTLP_PROTOCOL:http/protobuf}
  propagators:
    - tracecontext
    - baggage
  instrumentation:
    runtime-telemetry-java17:
      enabled: true
    logback-appender:
      enabled: true
```

> Se a aplicação tiver `spring-boot-starter-actuator`, garanta que `health,info,metrics` (e `prometheus` se presente) permaneçam expostos em `management.endpoints.web.exposure.include`.

---

## 3. Template de Logs Dual (`src/main/resources/logback-spring.xml`)

Crie ou ajuste `src/main/resources/logback-spring.xml` para emitir **simultaneamente**:
1. **Console JSON (`CONSOLE_JSON` envolvido por `OTEL_MDC_CONSOLE`)**: injeta `trace_id`, `span_id`, `trace_flags` e atributos do contrato TETRIX no `stdout`.
2. **OTLP Log Exporter (`OTEL_EXPORTER`)**: envia os logs estruturados diretamente ao OpenTelemetry Collector com o contexto de trace ativo.
3. **Proteção anti-recursão**: logger `io.opentelemetry` restrito a `WARN` apenas no console.

```xml
<?xml version="1.0" encoding="UTF-8"?>
<configuration>
    <springProperty scope="context" name="serviceName" source="otel.service.name" defaultValue="<nome-descoberto>"/>
    <springProperty scope="context" name="serviceNamespace" source="otel.resource.attributes.service.namespace" defaultValue="tetrix"/>
    <springProperty scope="context" name="serviceVersion" source="otel.resource.attributes.service.version" defaultValue="<versao-descoberta>"/>
    <springProperty scope="context" name="environmentName" source="otel.resource.attributes.deployment.environment.name" defaultValue="development"/>

    <!-- 1. Destino Console: JSON estruturado em stdout com trace_id e span_id via OpenTelemetry MDC -->
    <appender name="CONSOLE_JSON" class="ch.qos.logback.core.ConsoleAppender">
        <encoder class="net.logstash.logback.encoder.LogstashEncoder">
            <includeMdcKeyName>trace_id</includeMdcKeyName>
            <includeMdcKeyName>span_id</includeMdcKeyName>
            <includeMdcKeyName>trace_flags</includeMdcKeyName>
            <customFields>{"service.name":"${serviceName}","service.namespace":"${serviceNamespace}","service.version":"${serviceVersion}","deployment.environment.name":"${environmentName}"}</customFields>
        </encoder>
    </appender>

    <!-- Wrapper de MDC do OpenTelemetry para injetar trace_id e span_id no ConsoleAppender -->
    <appender name="OTEL_MDC_CONSOLE" class="io.opentelemetry.instrumentation.logback.mdc.v1_0.OpenTelemetryAppender">
        <appender-ref ref="CONSOLE_JSON"/>
    </appender>

    <!-- 2. Destino OTLP: Envia os mesmos eventos de log ao OpenTelemetry Collector via SDK -->
    <appender name="OTEL_EXPORTER" class="io.opentelemetry.instrumentation.logback.appender.v1_0.OpenTelemetryAppender">
        <captureExperimentalAttributes>true</captureExperimentalAttributes>
        <captureKeyValuePairAttributes>true</captureKeyValuePairAttributes>
        <captureLoggerContext>true</captureLoggerContext>
        <captureMdcAttributes>*</captureMdcAttributes>
    </appender>

    <!-- Evita recursão de logging interno do exportador OTLP/gRPC/HTTP -->
    <logger name="io.opentelemetry" level="WARN" additivity="false">
        <appender-ref ref="OTEL_MDC_CONSOLE"/>
    </logger>

    <root level="INFO">
        <appender-ref ref="OTEL_MDC_CONSOLE"/>
        <appender-ref ref="OTEL_EXPORTER"/>
    </root>
</configuration>
```

---

## 4. Como Acoplar Sem Reescrever a Aplicação

- **Zero alteração em código Java de negócio**: Com `opentelemetry-spring-boot-starter` e `logback-spring.xml`, qualquer `LoggerFactory.getLogger(...)` ou `@Slf4j` já existente na aplicação passa automaticamente a emitir JSON com `trace_id`/`span_id` no console e exportar Logs, Traces (Spring MVC / WebFlux / RestTemplate / WebClient / JDBC / Kafka) e Métricas de JVM via OTLP.
