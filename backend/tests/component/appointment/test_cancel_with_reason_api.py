"""
Pruebas de componente de la cancelación de citas: el paciente cancela con dos días de anticipación
como mínimo y dejando la justificación; el personal cancela sin esa restricción.

El reloj de las pruebas está fijo en el lunes 9 de marzo de 2026.
"""
from datetime import date, time

import pytest

from app.core.security import Role
from app.modules.appointment.domain.entities import AppointmentStatus
from app.modules.appointment.infrastructure.repository import AppointmentRepository
from tests.scheduling_helpers import CARLOS_ID, GENERAL, MARIA_ID, MARIA_USER, book, create_clinic

TODAY = date(2026, 3, 9)
TOMORROW = date(2026, 3, 10)
IN_TWO_DAYS = date(2026, 3, 11)
REASON = "Tengo un viaje de trabajo ese día"


@pytest.fixture()
def maria(client, db_session, clock, login_as):
    create_clinic(db_session)
    login_as(Role.PACIENTE, user_id=MARIA_USER)
    return client


def _cancel_url(appointment) -> str:
    return f"/api/v1/appointments/me/{appointment.appointment_id}/cancel"


def _stored(db_session, appointment):
    return AppointmentRepository(db_session).find_by_id(appointment.appointment_id)


# ---------------------------------------------------------------- El paciente cancela


def test_patient_cancels_with_two_days_of_notice_and_leaves_the_reason(maria, db_session):
    appointment = book(db_session, MARIA_ID, GENERAL, IN_TWO_DAYS, time(9, 0))

    response = maria.patch(_cancel_url(appointment), json={"reason": REASON})

    assert response.status_code == 200
    body = response.json()
    assert (body["status"], body["cancellationReason"]) == ("CANCELADA", REASON)
    stored = _stored(db_session, appointment)
    assert (stored.status, stored.cancellation_reason) == (AppointmentStatus.CANCELADA, REASON)


def test_the_reason_is_saved_without_the_surrounding_spaces(maria, db_session):
    appointment = book(db_session, MARIA_ID, GENERAL, IN_TWO_DAYS, time(9, 0))

    response = maria.patch(_cancel_url(appointment), json={"reason": f"   {REASON}   "})

    assert response.json()["cancellationReason"] == REASON


@pytest.mark.parametrize("day", [TODAY, TOMORROW], ids=["hoy", "manana"])
def test_patient_cannot_cancel_with_less_than_two_days_of_notice(maria, db_session, day):
    appointment = book(db_session, MARIA_ID, GENERAL, day, time(9, 0))

    response = maria.patch(_cancel_url(appointment), json={"reason": REASON})

    assert response.status_code == 400
    assert response.json() == {"message": "Solo puedes cancelar una cita con al menos 2 días de anticipación"}
    stored = _stored(db_session, appointment)
    assert (stored.status, stored.cancellation_reason) == (AppointmentStatus.AGENDADA, "")


@pytest.mark.parametrize(
    "body",
    [None, {}, {"reason": ""}, {"reason": "    "}],
    ids=["sin-cuerpo", "cuerpo-vacio", "motivo-vacio", "motivo-en-blanco"],
)
def test_patient_must_leave_the_reason(maria, db_session, body):
    appointment = book(db_session, MARIA_ID, GENERAL, IN_TWO_DAYS, time(9, 0))

    response = maria.patch(_cancel_url(appointment), json=body)

    assert response.status_code == 400
    assert response.json() == {"message": "Debes escribir el motivo de la cancelación"}
    assert _stored(db_session, appointment).status == AppointmentStatus.AGENDADA


def test_the_reason_cannot_be_longer_than_255_characters(maria, db_session):
    appointment = book(db_session, MARIA_ID, GENERAL, IN_TWO_DAYS, time(9, 0))

    response = maria.patch(_cancel_url(appointment), json={"reason": "a" * 256})

    assert response.status_code == 400
    assert "no puede superar los 255 caracteres" in response.json()["message"]


def test_an_already_cancelled_appointment_cannot_be_cancelled_again(maria, db_session):
    appointment = book(db_session, MARIA_ID, GENERAL, IN_TWO_DAYS, time(9, 0), AppointmentStatus.CANCELADA)

    response = maria.patch(_cancel_url(appointment), json={"reason": REASON})

    assert response.status_code == 409
    assert response.json() == {"message": "La cita ya está cancelada"}


def test_patient_cannot_cancel_the_appointment_of_another_patient_even_with_a_reason(maria, db_session):
    other = book(db_session, CARLOS_ID, GENERAL, IN_TWO_DAYS, time(9, 0))

    response = maria.patch(_cancel_url(other), json={"reason": REASON})

    assert response.status_code == 404
    assert _stored(db_session, other).status == AppointmentStatus.AGENDADA


def test_only_a_patient_can_use_the_patient_cancellation(client, db_session, clock, login_as):
    create_clinic(db_session)
    appointment = book(db_session, MARIA_ID, GENERAL, IN_TWO_DAYS, time(9, 0))
    login_as(Role.AGENDADOR)

    response = client.patch(_cancel_url(appointment), json={"reason": REASON})

    assert response.status_code == 403


# ---------------------------------------------------------------- El personal cancela


def test_staff_cancels_without_a_reason_and_without_notice(client, db_session, clock, login_as):
    create_clinic(db_session)
    appointment = book(db_session, MARIA_ID, GENERAL, TODAY, time(9, 0))
    login_as(Role.AGENDADOR)

    response = client.patch(f"/api/v1/appointments/{appointment.appointment_id}/cancel")

    assert response.status_code == 200
    assert (response.json()["status"], response.json()["cancellationReason"]) == ("CANCELADA", "")


def test_staff_can_leave_a_reason_when_cancelling(client, db_session, clock, login_as):
    create_clinic(db_session)
    appointment = book(db_session, MARIA_ID, GENERAL, TOMORROW, time(9, 0))
    login_as(Role.ADMINISTRADOR)

    response = client.patch(
        f"/api/v1/appointments/{appointment.appointment_id}/cancel", json={"reason": "El médico no puede atender"}
    )

    assert response.json()["cancellationReason"] == "El médico no puede atender"
    assert _stored(db_session, appointment).cancellation_reason == "El médico no puede atender"
