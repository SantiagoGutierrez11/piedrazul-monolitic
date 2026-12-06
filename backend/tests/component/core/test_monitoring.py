"""Salud del backend, métricas de OpenTelemetry y conteo de los eventos del bus."""
from datetime import date, time

import pytest
from opentelemetry import metrics
from opentelemetry.sdk.metrics import MeterProvider
from opentelemetry.sdk.metrics.export import InMemoryMetricReader
from sqlalchemy.exc import OperationalError

from app.core import monitoring
from app.core.database import get_db
from app.core.event_bus import publish
from app.core.telemetry import telemetry_enabled
from app.main import app
from tests.scheduling_helpers import GENERAL, MARIA_ID, book, create_clinic

# Las métricas quedan en memoria en vez de enviarse a Alloy.
READER = InMemoryMetricReader()
metrics.set_meter_provider(MeterProvider(metric_readers=[READER]))


def _metric(name: str, **labels) -> float:
    for resource in READER.get_metrics_data().resource_metrics:
        for scope in resource.scope_metrics:
            for metric in (m for m in scope.metrics if m.name == name):
                for point in metric.data.data_points:
                    if dict(point.attributes) == labels:
                        return point.value
    return 0.0


class BrokenSession:
    def execute(self, *_args, **_kwargs):
        raise OperationalError("SELECT 1", {}, Exception("la base de datos no responde"))

    def close(self):
        pass


def test_health_only_says_that_the_process_is_alive(client):
    assert client.get("/health").json() == {"status": "ok"}


def test_ready_checks_the_database(client):
    response = client.get("/ready")

    assert response.status_code == 200
    assert response.json() == {"status": "ok", "database": "ok"}


def test_ready_answers_503_when_the_database_is_down(client):
    app.dependency_overrides[get_db] = lambda: BrokenSession()

    response = client.get("/ready")

    assert response.status_code == 503
    assert response.json() == {"status": "error", "database": "error"}


@pytest.mark.parametrize(("session", "expected"), [(None, 1), (BrokenSession, 0)], ids=["arriba", "caida"])
def test_the_database_gauge_says_if_the_backend_reaches_the_database(client, db_session, monkeypatch, session, expected):
    monkeypatch.setattr(monitoring, "session_factory", session or (lambda: db_session))

    assert _metric("piedrazul_database_up") == expected


def test_the_request_duration_is_measured_by_route(client):
    client.get("/api/v1/appointments/patient/1")

    names = {m.name for r in READER.get_metrics_data().resource_metrics for s in r.scope_metrics for m in s.metrics}
    assert {"piedrazul_http_requests", "piedrazul_http_request_duration"} <= names


def test_requests_are_counted_by_route_template_and_not_by_url(client):
    route = "/api/v1/appointments/patient/{patient_id}"
    before = _metric("piedrazul_http_requests", method="GET", route=route, status="200")

    client.get("/api/v1/appointments/patient/1")
    client.get("/api/v1/appointments/patient/2")

    assert _metric("piedrazul_http_requests", method="GET", route=route, status="200") == before + 2


def test_a_route_with_two_parameters_keeps_both_names(client):
    route = "/api/v1/appointments/doctor/{doctor_id}/date/{date}"
    before = _metric("piedrazul_http_requests", method="GET", route=route, status="200")

    client.get("/api/v1/appointments/doctor/1/date/2026-03-10")

    assert _metric("piedrazul_http_requests", method="GET", route=route, status="200") == before + 1


def test_unknown_urls_share_a_single_series(client):
    before = _metric("piedrazul_http_requests", method="GET", route="unmatched", status="404")

    client.get("/no-existe/1")
    client.get("/no-existe/2")

    assert _metric("piedrazul_http_requests", method="GET", route="unmatched", status="404") == before + 2


def test_cancelling_an_appointment_is_counted_as_an_event(client, db_session, clock):
    create_clinic(db_session)
    appointment = book(db_session, MARIA_ID, GENERAL, date(2026, 3, 12), time(9, 0))
    before = _metric("piedrazul_events", event="appointment.cancelled")

    response = client.patch(f"/api/v1/appointments/{appointment.appointment_id}/cancel", json={"reason": "Viaje"})

    assert response.status_code == 200
    assert _metric("piedrazul_events", event="appointment.cancelled") == before + 1


def test_events_published_on_the_bus_are_counted(client):
    before = _metric("piedrazul_events", event="appointment.attended")

    publish("appointment.attended", {"appointment_id": 99})

    assert _metric("piedrazul_events", event="appointment.attended") == before + 1


def test_telemetry_is_sent_only_when_the_alloy_address_is_set(monkeypatch):
    monkeypatch.delenv("OTEL_EXPORTER_OTLP_ENDPOINT", raising=False)
    assert not telemetry_enabled()

    monkeypatch.setenv("OTEL_EXPORTER_OTLP_ENDPOINT", "http://alloy:4318")
    assert telemetry_enabled()
