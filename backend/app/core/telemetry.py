"""
Envío de métricas, trazas y logs del backend a Alloy por OTLP.

Solo se activa cuando existe OTEL_EXPORTER_OTLP_ENDPOINT (en docker-compose apunta a Alloy). Sin esa
variable, como en las pruebas, no se envía nada.
"""
import logging
import os
import warnings

from fastapi import FastAPI
from opentelemetry import metrics, trace
from opentelemetry._logs import set_logger_provider
from opentelemetry.exporter.otlp.proto.http._log_exporter import OTLPLogExporter
from opentelemetry.exporter.otlp.proto.http.metric_exporter import OTLPMetricExporter
from opentelemetry.exporter.otlp.proto.http.trace_exporter import OTLPSpanExporter
from opentelemetry.instrumentation.fastapi import FastAPIInstrumentor
from opentelemetry.instrumentation.sqlalchemy import SQLAlchemyInstrumentor
from opentelemetry.sdk._logs import LoggerProvider, LoggingHandler
from opentelemetry.sdk._logs.export import BatchLogRecordProcessor
from opentelemetry.sdk.metrics import MeterProvider
from opentelemetry.sdk.metrics.export import PeriodicExportingMetricReader
from opentelemetry.sdk.resources import Resource
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import BatchSpanProcessor

from app.core.database import engine
from app.core.logs import JsonFormatter

EXPORT_INTERVAL_MS = 15_000


class OtlpLogHandler(LoggingHandler):
    """El cuerpo de cada log es la misma línea JSON de la consola, con sus campos adentro."""

    @staticmethod
    def _get_attributes(record: logging.LogRecord) -> dict:
        return {}


def telemetry_enabled() -> bool:
    return bool(os.getenv("OTEL_EXPORTER_OTLP_ENDPOINT"))


def setup_telemetry(app: FastAPI) -> None:
    if not telemetry_enabled():
        return

    resource = Resource.create({"service.name": os.getenv("OTEL_SERVICE_NAME", "backend")})

    tracer_provider = TracerProvider(resource=resource)
    tracer_provider.add_span_processor(BatchSpanProcessor(OTLPSpanExporter()))
    trace.set_tracer_provider(tracer_provider)

    reader = PeriodicExportingMetricReader(OTLPMetricExporter(), export_interval_millis=EXPORT_INTERVAL_MS)
    metrics.set_meter_provider(MeterProvider(resource=resource, metric_readers=[reader]))

    logger_provider = LoggerProvider(resource=resource)
    logger_provider.add_log_record_processor(BatchLogRecordProcessor(OTLPLogExporter()))
    set_logger_provider(logger_provider)
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", DeprecationWarning)
        handler = OtlpLogHandler(logger_provider=logger_provider)
    handler.setFormatter(JsonFormatter())
    logging.getLogger().addHandler(handler)

    # Sin el perfil "monitoreo" Alloy no está levantado: los envíos fallan sin llenar el log.
    logging.getLogger("opentelemetry.exporter").setLevel(logging.CRITICAL)

    # Una traza por petición, con las consultas a PostgreSQL como pasos internos.
    FastAPIInstrumentor.instrument_app(app, excluded_urls="health,ready")
    SQLAlchemyInstrumentor().instrument(engine=engine)
