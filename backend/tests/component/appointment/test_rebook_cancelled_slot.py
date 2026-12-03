"""Hallazgo de la pirámide de pruebas: el horario que libera una cancelación no se puede volver a reservar."""
import pytest

from datetime import date, time

from app.core.security import Role
from app.modules.appointment.domain.entities import AppointmentStatus
from tests.scheduling_helpers import CARLOS_USER, GENERAL, MARIA_ID, book, create_clinic

BOOKING = {"doctorId": GENERAL, "serviceType": "CONSULTA_GENERAL", "date": "2026-03-10", "startTime": "09:00"}


@pytest.mark.xfail(
    strict=True,
    reason=(
        "BUG conocido: la disponibilidad y el validador tratan la franja cancelada como libre, pero la "
        "restricción única uq_appointment_doctor_slot (profesional, fecha, hora) no distingue el estado y "
        "la reserva responde 409. Al corregirlo (índice único parcial) esta prueba pasa y hay que quitar xfail."
    ),
)
def test_a_slot_freed_by_a_cancellation_can_be_booked_again(client, db_session, clock, login_as):
    create_clinic(db_session)
    book(db_session, MARIA_ID, GENERAL, date(2026, 3, 10), time(9, 0), status=AppointmentStatus.CANCELADA)
    login_as(Role.PACIENTE, user_id=CARLOS_USER)

    free = client.get("/api/v1/medical/availability", params={"doctor_id": GENERAL, "date": "2026-03-10"}).json()
    response = client.post("/api/v1/appointments/autonomous", json=BOOKING)

    assert {"time": "09:00", "available": True} in free["slots"]  # la pantalla lo ofrece como libre…
    assert response.status_code == 201  # …y debería poder reservarse
