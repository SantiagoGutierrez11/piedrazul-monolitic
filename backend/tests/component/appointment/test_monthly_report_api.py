"""Reporte de citas por mes y profesional: endpoint, roles y qué citas se cuentan."""
from datetime import date, time

from app.core.security import Role
from app.modules.appointment.domain.entities import AppointmentStatus
from tests.scheduling_helpers import CARLOS_ID, GENERAL, MARIA_ID, PHYSIO, book, create_clinic

URL = "/api/v1/appointments/report/monthly"


def _doctor(body, doctor_id):
    return next(d for d in body["doctors"] if d["doctorId"] == doctor_id)


def test_counts_appointments_by_month_and_doctor(client, db_session, clock, login_as):
    create_clinic(db_session)
    book(db_session, MARIA_ID, GENERAL, date(2026, 1, 12), time(8, 0))
    book(db_session, CARLOS_ID, GENERAL, date(2026, 1, 13), time(8, 0))
    book(db_session, MARIA_ID, GENERAL, date(2026, 3, 9), time(9, 0))
    book(db_session, MARIA_ID, PHYSIO, date(2026, 3, 10), time(9, 0))
    login_as(Role.MEDICO)

    body = client.get(URL, params={"year": 2026}).json()

    assert body["year"] == 2026
    assert _doctor(body, GENERAL)["counts"] == [2, 0, 1, 0, 0, 0, 0, 0, 0, 0, 0, 0]
    assert _doctor(body, GENERAL)["total"] == 3
    assert _doctor(body, PHYSIO)["counts"][2] == 1
    assert body["monthTotals"][:3] == [2, 0, 2]
    assert body["total"] == 4


def test_cancelled_appointments_do_not_count_but_attended_ones_do(client, db_session, clock, login_as):
    create_clinic(db_session)
    book(db_session, MARIA_ID, GENERAL, date(2026, 2, 3), time(8, 0), status=AppointmentStatus.CANCELADA)
    book(db_session, MARIA_ID, GENERAL, date(2026, 2, 3), time(9, 0), status=AppointmentStatus.ATENDIDA)
    book(db_session, CARLOS_ID, GENERAL, date(2026, 2, 3), time(10, 0), status=AppointmentStatus.REAGENDADA)
    login_as(Role.ADMINISTRADOR)

    body = client.get(URL, params={"year": 2026}).json()

    assert _doctor(body, GENERAL)["counts"][1] == 2


def test_only_the_selected_year_is_counted(client, db_session, clock, login_as):
    create_clinic(db_session)
    book(db_session, MARIA_ID, GENERAL, date(2025, 12, 30), time(8, 0))
    book(db_session, MARIA_ID, GENERAL, date(2026, 1, 5), time(8, 0))
    login_as(Role.MEDICO)

    body = client.get(URL, params={"year": 2025}).json()

    assert body["total"] == 1
    assert _doctor(body, GENERAL)["counts"][11] == 1
    assert body["availableYears"] == [2026, 2025]


def test_defaults_to_the_current_year_and_lists_doctors_without_appointments(client, db_session, clock, login_as):
    create_clinic(db_session)
    login_as(Role.AGENDADOR)

    body = client.get(URL).json()

    assert body["year"] == 2026  # el reloj de pruebas está en marzo de 2026
    assert {d["doctorId"] for d in body["doctors"]} == {GENERAL, PHYSIO, 3}
    assert body["total"] == 0
    assert len(body["monthTotals"]) == 12


def test_rejects_a_year_that_makes_no_sense(client, db_session, clock, login_as):
    create_clinic(db_session)
    login_as(Role.MEDICO)

    response = client.get(URL, params={"year": 1500})

    assert response.status_code == 400
    assert "El año debe estar entre" in response.json()["message"]


def test_a_patient_cannot_see_the_report(client, db_session, clock, login_as):
    login_as(Role.PACIENTE)

    assert client.get(URL).status_code == 403

