"""Pruebas unitarias del caso de uso del historial de citas, con dobles en lugar de BD (E7-HU1)."""
from datetime import date, time

import pytest

from app.core.exceptions import NotFoundError
from app.modules.appointment.application.list_appointments import AppointmentWithPatient
from app.modules.appointment.application.patient_history import PatientHistoryQuery
from app.modules.appointment.domain.entities import Appointment, ServiceType


class FakeListing:
    def __init__(self, items=()):
        self._items = list(items)
        self.calls = []

    def by_patient(self, patient_id):
        self.calls.append(patient_id)
        return self._items


class FakeRegistry:
    def __init__(self, known: set[int]):
        self._known = known

    def exists(self, patient_id):
        return patient_id in self._known


def _item(on_date: date) -> AppointmentWithPatient:
    appointment = Appointment(
        patient_id=1,
        doctor_id=1,
        doctor_name="Dra. Laura Muñoz",
        service_type=ServiceType.CONSULTA_GENERAL,
        date=on_date,
        start_time=time(8, 0),
        end_time=time(8, 30),
        reason="",
    )
    return AppointmentWithPatient(appointment=appointment, patient=None)


def test_the_history_comes_back_from_the_newest_appointment():
    listing = FakeListing([_item(date(2026, 1, 5)), _item(date(2026, 3, 9)), _item(date(2026, 2, 2))])
    query = PatientHistoryQuery(listing, FakeRegistry({1}))

    result = query.execute(patient_id=1)

    assert [item.appointment.date for item in result] == [date(2026, 3, 9), date(2026, 2, 2), date(2026, 1, 5)]
    assert listing.calls == [1]


def test_a_patient_without_appointments_has_an_empty_history():
    assert PatientHistoryQuery(FakeListing(), FakeRegistry({1})).execute(1) == []


def test_an_unknown_patient_is_not_found_and_no_appointments_are_read():
    listing = FakeListing()

    with pytest.raises(NotFoundError):
        PatientHistoryQuery(listing, FakeRegistry(set())).execute(99)

    assert listing.calls == []
