"""
Reglas de cancelación de una cita (HU: el paciente cancela para liberar el horario).

El paciente solo puede cancelar con dos días de anticipación como mínimo y debe dejar la
justificación. El personal del centro cancela sin esa restricción.
"""
from datetime import date, time, timedelta

import pytest

from app.core.exceptions import ConflictError, ValidationError
from app.modules.appointment.domain.entities import (
    MAX_CANCELLATION_REASON_LENGTH,
    MIN_CANCELLATION_NOTICE_DAYS,
    Appointment,
    AppointmentStatus,
    ServiceType,
)

TODAY = date(2026, 3, 10)
REASON = "Tengo un viaje de trabajo ese día"


def _appointment(days_ahead: int = 5, status=AppointmentStatus.AGENDADA) -> Appointment:
    return Appointment(
        patient_id=1,
        doctor_id=1,
        doctor_name="Dra. Laura Muñoz",
        service_type=ServiceType.CONSULTA_GENERAL,
        date=TODAY + timedelta(days=days_ahead),
        start_time=time(9, 0),
        end_time=time(9, 30),
        reason="Control general",
        status=status,
        appointment_id=7,
    )


def test_the_minimum_notice_is_two_days():
    assert MIN_CANCELLATION_NOTICE_DAYS == 2


# ------------------------------------------------------------ anticipación


@pytest.mark.parametrize("days_ahead", [2, 3, 30])
def test_a_patient_can_cancel_with_two_days_of_notice_or_more(days_ahead):
    appointment = _appointment(days_ahead)

    appointment.cancel_by_patient(TODAY, REASON)

    assert appointment.status == AppointmentStatus.CANCELADA
    assert not appointment.is_active


@pytest.mark.parametrize("days_ahead", [1, 0, -1])
def test_a_patient_cannot_cancel_with_less_than_two_days_of_notice(days_ahead):
    appointment = _appointment(days_ahead)

    with pytest.raises(ValidationError, match="al menos 2 días de anticipación"):
        appointment.cancel_by_patient(TODAY, REASON)

    assert appointment.status == AppointmentStatus.AGENDADA
    assert appointment.cancellation_reason == ""


def test_a_rescheduled_appointment_can_also_be_cancelled():
    appointment = _appointment(5, AppointmentStatus.REAGENDADA)

    appointment.cancel_by_patient(TODAY, REASON)

    assert appointment.status == AppointmentStatus.CANCELADA


# ----------------------------------------------------------- justificación


def test_the_reason_is_kept_without_the_surrounding_spaces():
    appointment = _appointment()

    appointment.cancel_by_patient(TODAY, f"   {REASON}  ")

    assert appointment.cancellation_reason == REASON


@pytest.mark.parametrize("reason", ["", "   ", "\n\t"])
def test_a_patient_must_leave_a_reason(reason):
    appointment = _appointment()

    with pytest.raises(ValidationError, match="motivo de la cancelación"):
        appointment.cancel_by_patient(TODAY, reason)

    assert appointment.status == AppointmentStatus.AGENDADA


def test_the_reason_can_have_the_maximum_length_but_not_one_more_character():
    longest = "a" * MAX_CANCELLATION_REASON_LENGTH
    _appointment().cancel_by_patient(TODAY, longest)

    with pytest.raises(ValidationError, match="no puede superar"):
        _appointment().cancel_by_patient(TODAY, longest + "a")


# ------------------------------------------------------------ estado previo


@pytest.mark.parametrize("status", [AppointmentStatus.CANCELADA, AppointmentStatus.ATENDIDA])
def test_a_closed_appointment_cannot_be_cancelled_by_the_patient(status):
    with pytest.raises(ConflictError):
        _appointment(5, status).cancel_by_patient(TODAY, REASON)


# ------------------------------------------------------- consulta previa


@pytest.mark.parametrize(
    ("days_ahead", "status", "expected"),
    [
        (2, AppointmentStatus.AGENDADA, True),
        (5, AppointmentStatus.REAGENDADA, True),
        (1, AppointmentStatus.AGENDADA, False),
        (0, AppointmentStatus.AGENDADA, False),
        (5, AppointmentStatus.CANCELADA, False),
        (5, AppointmentStatus.ATENDIDA, False),
    ],
)
def test_can_be_cancelled_by_patient_tells_if_the_cancel_button_applies(days_ahead, status, expected):
    assert _appointment(days_ahead, status).can_be_cancelled_by_patient(TODAY) is expected


# ------------------------------------------------------------- el personal


def test_the_staff_can_cancel_an_appointment_of_today_without_a_reason():
    appointment = _appointment(0)

    appointment.cancel()

    assert appointment.status == AppointmentStatus.CANCELADA
    assert appointment.cancellation_reason == ""


def test_the_staff_can_leave_a_reason_when_cancelling():
    appointment = _appointment(0)

    appointment.cancel("  El médico no puede atender  ")

    assert appointment.cancellation_reason == "El médico no puede atender"
