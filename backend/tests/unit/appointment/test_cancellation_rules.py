"""
Reglas de cancelación de una cita (HU: el paciente cancela para liberar el horario).

El paciente puede cancelar mientras no haya llegado la hora de su cita y debe dejar la
justificación. El personal del centro cancela sin esa restricción.
"""
from datetime import date, datetime, time, timedelta

import pytest

from app.core.exceptions import ConflictError, ValidationError
from app.modules.appointment.domain.entities import (
    MAX_CANCELLATION_REASON_LENGTH,
    MIN_CANCELLATION_REASON_LENGTH,
    Appointment,
    AppointmentStatus,
    ServiceType,
)

TODAY = date(2026, 3, 10)
NOW = datetime(2026, 3, 10, 8, 0)
REASON = "Tengo un viaje de trabajo ese día"


def _appointment(days_ahead: int = 5, status=AppointmentStatus.AGENDADA, start=time(9, 0)) -> Appointment:
    return Appointment(
        patient_id=1,
        doctor_id=1,
        doctor_name="Dra. Laura Muñoz",
        service_type=ServiceType.CONSULTA_GENERAL,
        date=TODAY + timedelta(days=days_ahead),
        start_time=start,
        end_time=time(start.hour, 30),
        reason="Control general",
        status=status,
        appointment_id=7,
    )


# hora de la cita
@pytest.mark.parametrize(
    ("days_ahead", "start"),
    [(0, time(9, 0)), (0, time(8, 1)), (1, time(7, 0)), (30, time(9, 0))],
    ids=["hoy-mas-tarde", "hoy-un-minuto-despues", "manana", "en-un-mes"],
)
def test_a_patient_can_cancel_before_the_time_of_the_appointment(days_ahead, start):
    appointment = _appointment(days_ahead, start=start)

    appointment.cancel_by_patient(NOW, REASON)

    assert appointment.status == AppointmentStatus.CANCELADA
    assert not appointment.is_active


@pytest.mark.parametrize(
    ("days_ahead", "start"),
    [(0, time(8, 0)), (0, time(7, 30)), (-1, time(9, 0))],
    ids=["justo-a-la-hora", "hora-pasada", "ayer"],
)
def test_a_patient_cannot_cancel_once_the_time_of_the_appointment_arrived(days_ahead, start):
    appointment = _appointment(days_ahead, start=start)

    with pytest.raises(ValidationError, match="La hora de la cita ya pasó"):
        appointment.cancel_by_patient(NOW, REASON)

    assert appointment.status == AppointmentStatus.AGENDADA
    assert appointment.cancellation_reason == ""


def test_a_rescheduled_appointment_can_also_be_cancelled():
    appointment = _appointment(5, AppointmentStatus.REAGENDADA)

    appointment.cancel_by_patient(NOW, REASON)

    assert appointment.status == AppointmentStatus.CANCELADA


# justificación
def test_the_reason_is_kept_without_the_surrounding_spaces():
    appointment = _appointment()

    appointment.cancel_by_patient(NOW, f"   {REASON}  ")

    assert appointment.cancellation_reason == REASON


@pytest.mark.parametrize("reason", ["", "   ", "\n\t"])
def test_a_patient_must_leave_a_reason(reason):
    appointment = _appointment()

    with pytest.raises(ValidationError, match="motivo de la cancelación"):
        appointment.cancel_by_patient(NOW, reason)

    assert appointment.status == AppointmentStatus.AGENDADA


def test_the_reason_needs_at_least_ten_characters_without_counting_spaces():
    _appointment().cancel_by_patient(NOW, "a" * MIN_CANCELLATION_REASON_LENGTH)

    appointment = _appointment()
    with pytest.raises(ValidationError, match="al menos 10 caracteres"):
        appointment.cancel_by_patient(NOW, "   Viaje    ")
    assert appointment.status == AppointmentStatus.AGENDADA


def test_the_reason_can_have_the_maximum_length_but_not_one_more_character():
    longest = "a" * MAX_CANCELLATION_REASON_LENGTH
    _appointment().cancel_by_patient(NOW, longest)

    with pytest.raises(ValidationError, match="no puede superar"):
        _appointment().cancel_by_patient(NOW, longest + "a")


# estado previo
@pytest.mark.parametrize("status", [AppointmentStatus.CANCELADA, AppointmentStatus.ATENDIDA])
def test_a_closed_appointment_cannot_be_cancelled_by_the_patient(status):
    with pytest.raises(ConflictError):
        _appointment(5, status).cancel_by_patient(NOW, REASON)


# consulta previa
@pytest.mark.parametrize(
    ("days_ahead", "start", "status", "expected"),
    [
        (0, time(9, 0), AppointmentStatus.AGENDADA, True),
        (5, time(9, 0), AppointmentStatus.REAGENDADA, True),
        (0, time(8, 0), AppointmentStatus.AGENDADA, False),
        (-1, time(9, 0), AppointmentStatus.AGENDADA, False),
        (5, time(9, 0), AppointmentStatus.CANCELADA, False),
        (5, time(9, 0), AppointmentStatus.ATENDIDA, False),
    ],
)
def test_can_be_cancelled_by_patient_tells_if_the_cancel_button_applies(days_ahead, start, status, expected):
    assert _appointment(days_ahead, status, start).can_be_cancelled_by_patient(NOW) is expected


# el personal
def test_the_staff_can_cancel_an_appointment_of_today_without_a_reason():
    appointment = _appointment(0)

    appointment.cancel()

    assert appointment.status == AppointmentStatus.CANCELADA
    assert appointment.cancellation_reason == ""


def test_the_staff_can_leave_a_reason_when_cancelling():
    appointment = _appointment(0)

    appointment.cancel("  El médico no puede atender  ")

    assert appointment.cancellation_reason == "El médico no puede atender"
