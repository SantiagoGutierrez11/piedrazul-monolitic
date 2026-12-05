"""El horario que libera una cancelación puede volver a reservarse (hallazgo 1 de la pirámide de pruebas, corregido)."""
from datetime import date, time

from app.core.security import Role
from app.modules.appointment.domain.entities import AppointmentStatus
from tests.scheduling_helpers import CARLOS_USER, GENERAL, MARIA_ID, book, create_clinic

BOOKING = {"doctorId": GENERAL, "serviceType": "CONSULTA_GENERAL", "date": "2026-03-10", "startTime": "09:00"}


def test_a_slot_freed_by_a_cancellation_can_be_booked_again(client, db_session, clock, login_as):
    create_clinic(db_session)
    book(db_session, MARIA_ID, GENERAL, date(2026, 3, 10), time(9, 0), status=AppointmentStatus.CANCELADA)
    login_as(Role.PACIENTE, user_id=CARLOS_USER)

    free = client.get("/api/v1/medical/availability", params={"doctor_id": GENERAL, "date": "2026-03-10"}).json()
    response = client.post("/api/v1/appointments/autonomous", json=BOOKING)

    assert {"time": "09:00", "available": True} in free["slots"]
    assert response.status_code == 201
