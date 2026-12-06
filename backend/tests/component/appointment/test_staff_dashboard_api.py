"""Consultas y acciones que alimentan los paneles del médico, el agendador y el administrador."""
from datetime import date, datetime, time

from app.core.security import Role
from app.modules.appointment.domain.entities import AppointmentStatus
from app.modules.medical_staff.domain.entities import Doctor
from app.modules.medical_staff.infrastructure.repository import DoctorRepository
from app.modules.patient.domain.entities import DocumentType
from app.modules.patient.infrastructure.repository import PatientRepository
from tests.scheduling_helpers import CARLOS_ID, GENERAL, MARIA_ID, PHYSIO, book, create_clinic

MONDAY, TUESDAY = date(2026, 3, 9), date(2026, 3, 10)


def test_staff_lists_every_appointment_of_a_day(client, db_session, clock, login_as):
    create_clinic(db_session)
    book(db_session, MARIA_ID, PHYSIO, MONDAY, time(10, 0))
    book(db_session, CARLOS_ID, GENERAL, MONDAY, time(8, 0))
    book(db_session, CARLOS_ID, GENERAL, TUESDAY, time(8, 0))
    login_as(Role.AGENDADOR)

    body = client.get("/api/v1/appointments/date/2026-03-09").json()
    only_general = client.get("/api/v1/appointments/date/2026-03-09", params={"doctor_id": GENERAL}).json()

    assert [(item["startTime"], item["patientName"]) for item in body] == [
        ("08:00:00", "Carlos Rodríguez"),
        ("10:00:00", "María García"),
    ]
    assert len(only_general) == 1


def _link_laura(db_session) -> None:
    DoctorRepository(db_session).save(
        Doctor(doctor_id=GENERAL, full_name="Dra. Laura Muñoz", specialty="Medicina General", user_id="kc-laura")
    )


def test_doctor_only_sees_their_own_agenda(client, db_session, clock, login_as):
    create_clinic(db_session)
    _link_laura(db_session)
    book(db_session, MARIA_ID, GENERAL, MONDAY, time(8, 0))
    book(db_session, CARLOS_ID, PHYSIO, MONDAY, time(9, 0))
    login_as(Role.MEDICO, user_id="kc-laura")

    day = client.get("/api/v1/appointments/date/2026-03-09").json()
    own = client.get(f"/api/v1/appointments/doctor/{GENERAL}/date/2026-03-09")
    other = client.get(f"/api/v1/appointments/doctor/{PHYSIO}/date/2026-03-09")

    assert [item["doctorId"] for item in day] == [GENERAL]
    assert own.status_code == 200
    assert other.status_code == 403
    assert other.json()["message"] == "Solo puedes ver tu propia agenda"


def test_scheduler_and_admin_see_any_doctor_agenda(client, db_session, clock, login_as):
    create_clinic(db_session)
    book(db_session, CARLOS_ID, PHYSIO, MONDAY, time(9, 0))

    for role in (Role.AGENDADOR, Role.ADMINISTRADOR):
        login_as(role)
        body = client.get(f"/api/v1/appointments/doctor/{PHYSIO}/date/2026-03-09").json()
        assert len(body) == 1


def test_pending_appointments_become_missed_one_hour_after_they_end(client, db_session, clock, login_as):
    create_clinic(db_session)
    book(db_session, MARIA_ID, GENERAL, MONDAY, time(8, 0))
    book(db_session, CARLOS_ID, GENERAL, MONDAY, time(10, 0))
    login_as(Role.AGENDADOR)
    clock.set(datetime(2026, 3, 9, 9, 40))

    body = client.get("/api/v1/appointments/date/2026-03-09").json()

    assert [(item["startTime"], item["status"]) for item in body] == [
        ("08:00:00", AppointmentStatus.NO_ASISTIO.value),
        ("10:00:00", AppointmentStatus.AGENDADA.value),
    ]


def test_patients_cannot_see_the_daily_agenda(client, login_as):
    login_as(Role.PACIENTE)

    assert client.get("/api/v1/appointments/date/2026-03-09").status_code == 403


def test_scheduler_cancels_an_appointment(client, db_session, clock, login_as):
    create_clinic(db_session)
    appointment = book(db_session, MARIA_ID, GENERAL, TUESDAY, time(9, 0))
    login_as(Role.AGENDADOR)

    response = client.patch(f"/api/v1/appointments/{appointment.appointment_id}/cancel")

    assert response.json()["status"] == AppointmentStatus.CANCELADA.value
    login_as(Role.MEDICO)
    assert client.patch(f"/api/v1/appointments/{appointment.appointment_id}/cancel").status_code == 403


def test_summary_counts_today_pending_and_the_week(client, db_session, clock, login_as):
    create_clinic(db_session)
    book(db_session, MARIA_ID, GENERAL, MONDAY, time(8, 0))
    book(db_session, CARLOS_ID, GENERAL, MONDAY, time(9, 0), status=AppointmentStatus.CANCELADA)
    book(db_session, CARLOS_ID, PHYSIO, TUESDAY, time(8, 0))
    login_as(Role.ADMINISTRADOR)

    body = client.get("/api/v1/appointments/summary").json()

    assert body["today"] == 1
    assert body["pending"] == 2
    assert [day["count"] for day in body["week"]] == [1, 1, 0, 0, 0, 0, 0]
    assert body["week"][0]["date"] == "2026-03-09"


def test_doctor_gets_the_professional_linked_to_the_account(client, db_session, login_as):
    DoctorRepository(db_session).save(
        Doctor(doctor_id=GENERAL, full_name="Dra. Laura Muñoz", specialty="Medicina General", user_id="kc-laura")
    )
    login_as(Role.MEDICO, user_id="kc-laura")

    assert client.get("/api/v1/medical/doctors/me").json()["fullName"] == "Dra. Laura Muñoz"
    login_as(Role.MEDICO, user_id="kc-otro")
    assert client.get("/api/v1/medical/doctors/me").status_code == 404


def test_admin_counts_registered_patients(client, db_session, login_as):
    create_clinic(db_session)
    login_as(Role.ADMINISTRADOR)

    assert client.get("/api/v1/patients/count").json() == {"total": 2}


def test_staff_see_the_patient_id_number_with_each_appointment(client, db_session, clock, login_as):
    create_clinic(db_session)
    patients = PatientRepository(db_session)
    maria = patients.find_by_ids({MARIA_ID})[0]
    maria.document_type, maria.document_number = DocumentType.CC, "1061234567"
    patients.save(maria)
    book(db_session, MARIA_ID, GENERAL, MONDAY, time(8, 0))
    book(db_session, CARLOS_ID, GENERAL, MONDAY, time(9, 0))
    login_as(Role.ADMINISTRADOR)

    body = client.get("/api/v1/appointments/date/2026-03-09").json()

    assert [item["patientDocument"] for item in body] == ["CC 1061234567", None]
