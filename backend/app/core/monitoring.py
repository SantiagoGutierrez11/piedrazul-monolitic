"""
Monitoreo del backend.

- /health: el proceso está vivo. /ready: además llega a la base de datos.
- Métricas con OpenTelemetry: el backend las envía a Alloy cada 15 segundos y Alloy las deja en
  Prometheus (ver app/core/telemetry.py).
- Cada petición deja en el log su ruta, estado y duración, y cada evento del bus queda contado
  y registrado (citas agendadas, canceladas, atendidas y cambios de configuración).
"""
import logging
import time

from fastapi import Depends, FastAPI, Request
from fastapi.responses import JSONResponse
from opentelemetry import metrics
from opentelemetry.metrics import CallbackOptions, Observation
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.core.database import SessionLocal, get_db
from app.core.event_bus import subscribe

logger = logging.getLogger("piedrazul")
meter = metrics.get_meter("piedrazul")

# En Prometheus quedan como piedrazul_http_requests_total, piedrazul_http_request_duration_seconds_bucket
# y piedrazul_events_total.
REQUESTS = meter.create_counter("piedrazul_http_requests", description="Peticiones HTTP atendidas")
LATENCY = meter.create_histogram(
    "piedrazul_http_request_duration",
    unit="s",
    description="Tiempo de respuesta de las peticiones",
    explicit_bucket_boundaries_advisory=[0.005, 0.01, 0.025, 0.05, 0.1, 0.25, 0.5, 1, 2.5, 5, 10],
)
EVENTS = meter.create_counter("piedrazul_events", description="Eventos publicados en el bus")

# Sesión con la que se revisa la base de datos en cada envío de métricas (las pruebas la cambian).
session_factory = SessionLocal

AUDITED_EVENTS = (
    "appointment.scheduled",
    "appointment.cancelled",
    "appointment.attended",
    "configuration.appointment_window_updated",
    "configuration.doctor_schedule_updated",
)

# Los chequeos de salud las consultan cada pocos segundos: medirlas solo agrega ruido.
_UNMEASURED_PATHS = {"/health", "/ready"}


def record_event(event_name: str, payload: dict) -> None:
    EVENTS.add(1, {"event": event_name})
    logger.info("Evento %s", event_name, extra={"fields": {"event": event_name, **payload}})


def database_is_up(db: Session) -> bool:
    try:
        db.execute(text("SELECT 1"))
        return True
    except SQLAlchemyError:
        logger.warning("La base de datos no responde")
        return False


def _observe_database(_options: CallbackOptions):
    db = session_factory()
    try:
        yield Observation(1 if database_is_up(db) else 0)
    finally:
        db.close()


meter.create_observable_gauge(
    "piedrazul_database_up", callbacks=[_observe_database], description="1 si el backend llega a la base de datos"
)


def _route_of(request: Request) -> str:
    """La ruta con el nombre de cada parámetro (/patient/{patient_id}), para no crear una serie por cada id."""
    if request.scope.get("route") is None:
        return "unmatched"
    names_by_value = {str(value): name for name, value in request.path_params.items()}
    return "/".join(
        f"{{{names_by_value[part]}}}" if part in names_by_value else part
        for part in request.url.path.split("/")
    )


def setup_monitoring(app: FastAPI) -> None:
    for event_name in AUDITED_EVENTS:
        subscribe(event_name, record_event)

    @app.middleware("http")
    async def measure_requests(request: Request, call_next):
        if request.url.path in _UNMEASURED_PATHS:
            return await call_next(request)

        start = time.perf_counter()
        status = 500  # si la petición lanza una excepción no controlada
        try:
            response = await call_next(request)
            status = response.status_code
            return response
        finally:
            elapsed = time.perf_counter() - start
            route = _route_of(request)
            REQUESTS.add(1, {"method": request.method, "route": route, "status": str(status)})
            LATENCY.record(elapsed, {"method": request.method, "route": route})
            fields = {"method": request.method, "route": route, "status": status, "duration_ms": round(elapsed * 1000, 1)}
            logger.info("%s %s %s", request.method, route, status, extra={"fields": fields})

    @app.get("/health", tags=["Monitoring"])
    def health():
        return {"status": "ok"}

    @app.get("/ready", tags=["Monitoring"])
    def ready(db: Session = Depends(get_db)):
        if database_is_up(db):
            return {"status": "ok", "database": "ok"}
        return JSONResponse(status_code=503, content={"status": "error", "database": "error"})
