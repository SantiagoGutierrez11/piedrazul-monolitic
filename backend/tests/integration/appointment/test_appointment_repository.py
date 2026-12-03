"""Integración con PostgreSQL: el repositorio de citas (restricción de franja única y consultas por rango)."""
from datetime import date, time

import pytest

from app.core.exceptions import ConflictError
from app.modules.appointment.domain.entities import AppointmentStatus
from app.modules.appointment.infrastructure.repository import AppointmentRepository
from tests.scheduling_helpers import CARLOS_ID, GENERAL, MARIA_ID, PHYSIO, book, create_clinic

DAY = date(2026, 3, 10)


def test_the_database_turns_a_double_booking_of_the_same_slot_into_a_conflict(db_session):
    create_clinic(db_session)
    book(db_session, MARIA_ID, GENERAL, DAY, time(9, 0))

    with pytest.raises(ConflictError) as error:
        book(db_session, CARLOS_ID, GENERAL, DAY, time(9, 0))

    assert error.value.message == "Ese horario ya no está disponible. Por favor elige otro."


def test_active_appointments_are_filtered_by_range_status_and_professional(db_session):
    create_clinic(db_session)
    book(db_session, MARIA_ID, GENERAL, date(2026, 3, 9), time(8, 0))  # antes del rango
    book(db_session, MARIA_ID, GENERAL, DAY, time(9, 0))
    book(db_session, CARLOS_ID, GENERAL, DAY, time(10, 0), status=AppointmentStatus.CANCELADA)
    book(db_session, CARLOS_ID, PHYSIO, date(2026, 3, 11), time(8, 0), status=AppointmentStatus.REAGENDADA)
    book(db_session, CARLOS_ID, GENERAL, date(2026, 3, 12), time(8, 0), status=AppointmentStatus.ATENDIDA)
    repository = AppointmentRepository(db_session)

    everyone = repository.find_active_between(DAY, date(2026, 3, 12))
    only_physio = repository.find_active_between(DAY, date(2026, 3, 12), doctor_id=PHYSIO)

    assert [(a.date, a.start_time) for a in everyone] == [(DAY, time(9, 0)), (date(2026, 3, 11), time(8, 0))]
    assert [a.doctor_id for a in only_physio] == [PHYSIO]
