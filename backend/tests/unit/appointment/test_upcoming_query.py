"""Pruebas unitarias del reporte de próximas citas por semana, con dobles en lugar de BD y reloj."""
from datetime import date, datetime, time

import pytest

from app.core.exceptions import ForbiddenError, NotFoundError
from app.core.security import CurrentUser, Role
from app.modules.appointment.application.list_appointments import AppointmentWithPatient
from app.modules.appointment.application.upcoming import UpcomingAppointmentsQuery
from app.modules.appointment.domain.entities import Appointment, ServiceType

WEDNESDAY = datetime(2026, 3, 11, 7, 0)  # la semana va del lunes 9 al domingo 15


class FixedClock:
    def __init__(self, now: datetime):
        self._now = now

    def now(self) -> datetime:
        return self._now


class FakeListing:
    def __init__(self, items=()):
        self._items = list(items)
        self.calls = []

    def active_between(self, date_from, date_to, doctor_id=None):
        self.calls.append((date_from, date_to, doctor_id))
        return self._items


class FakeAccounts:
    def __init__(self, own_id: int | None):
        self._own_id = own_id

    def find_id_by_user(self, user_id):
        return self._own_id


def _item(on_date: date, doctor_id: int = 1) -> AppointmentWithPatient:
    appointment = Appointment(
        patient_id=1,
        doctor_id=doctor_id,
        doctor_name="Dra. Laura Muñoz",
        service_type=ServiceType.CONSULTA_GENERAL,
        date=on_date,
        start_time=time(8, 0),
        end_time=time(8, 30),
        reason="",
    )
    return AppointmentWithPatient(appointment=appointment, patient=None)


def _user(*roles: Role) -> CurrentUser:
    return CurrentUser(user_id="u1", email="x@piedrazul.com", full_name="Usuario", roles=frozenset(roles))


def _query(listing: FakeListing, own_id: int | None = None) -> UpcomingAppointmentsQuery:
    return UpcomingAppointmentsQuery(listing, FakeAccounts(own_id), FixedClock(WEDNESDAY))


def test_weeks_run_from_monday_to_sunday_and_include_empty_ones():
    listing = FakeListing([_item(date(2026, 3, 12)), _item(date(2026, 3, 24))])

    result = _query(listing).execute(_user(Role.AGENDADOR), weeks=3)

    assert [(w.start, w.end, len(w.appointments)) for w in result.weeks] == [
        (date(2026, 3, 9), date(2026, 3, 15), 1),
        (date(2026, 3, 16), date(2026, 3, 22), 0),
        (date(2026, 3, 23), date(2026, 3, 29), 1),
    ]


def test_the_report_starts_today_and_ends_on_the_last_sunday():
    listing = FakeListing()

    result = _query(listing).execute(_user(Role.ADMINISTRADOR), weeks=2)

    assert (result.date_from, result.date_to) == (date(2026, 3, 11), date(2026, 3, 22))
    assert listing.calls == [(date(2026, 3, 11), date(2026, 3, 22), None)]


def test_scheduler_can_narrow_the_report_to_one_professional():
    listing = FakeListing()

    _query(listing).execute(_user(Role.AGENDADOR), weeks=1, doctor_id=3)

    assert listing.calls[0][2] == 3


def test_a_doctor_always_gets_their_own_agenda():
    listing = FakeListing()

    _query(listing, own_id=7).execute(_user(Role.MEDICO), weeks=1)

    assert listing.calls[0][2] == 7


def test_a_doctor_cannot_ask_for_another_professional():
    with pytest.raises(ForbiddenError):
        _query(FakeListing(), own_id=7).execute(_user(Role.MEDICO), weeks=1, doctor_id=8)


def test_a_doctor_without_a_professional_profile_is_not_found():
    with pytest.raises(NotFoundError):
        _query(FakeListing(), own_id=None).execute(_user(Role.MEDICO), weeks=1)
