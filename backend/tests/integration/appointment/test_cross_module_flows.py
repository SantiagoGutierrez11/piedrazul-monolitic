"""
Integración con PostgreSQL entre módulos: el agendamiento (citas) usa a los pacientes, los
profesionales y la configuración, y el personal consulta lo agendado, todo contra la BD real.
"""
from datetime import date, time

from app.core.security import Role
from app.modules.appointment.domain.entities import AppointmentStatus
from app.modules.patient.domain.entities import DocumentType
from app.modules.patient.infrastructure.repository import PatientRepository
from tests.scheduling_helpers import (
    CARLOS_ID,
    CARLOS_USER,
    GENERAL,
    MARIA_ID,
    MARIA_USER,
    PHYSIO,
    book,
    create_clinic,
)

BOOKING = {"doctorId": GENERAL, "serviceType": "CONSULTA_GENERAL", "date": "2026-03-10", "startTime": "09:00"}


def test_a_patient_booking_is_visible_to_the_staff_and_takes_the_slot(client, db_session, clock, login_as):
    create_clinic(db_session)
    login_as(Role.PACIENTE, user_id=MARIA_USER)

    created = client.post("/api/v1/appointments/autonomous", json=BOOKING)
    login_as(Role.AGENDADOR)
    history = client.get(f"/api/v1/appointments/patient/{MARIA_ID}/history").json()
    login_as(Role.PACIENTE, user_id=CARLOS_USER)
    taken = client.post("/api/v1/appointments/autonomous", json=BOOKING)

    assert created.status_code == 201
    assert [(item["date"], item["startTime"], item["status"]) for item in history] == [
        ("2026-03-10", "09:00:00", "AGENDADA")
    ]
    assert taken.status_code == 409


def test_staff_search_a_patient_by_id_number_and_read_their_history(client, db_session, login_as):
    create_clinic(db_session)
    patients = PatientRepository(db_session)
    maria = patients.find_by_ids({MARIA_ID})[0]
    maria.document_type, maria.document_number = DocumentType.CC, "1061234567"
    patients.save(maria)
    book(db_session, MARIA_ID, GENERAL, date(2026, 3, 9), time(8, 0), status=AppointmentStatus.ATENDIDA)
    book(db_session, MARIA_ID, PHYSIO, date(2026, 3, 11), time(9, 0))
    login_as(Role.MEDICO)

    found = client.get("/api/v1/patients/search", params={"document": "106123"}).json()
    history = client.get(f"/api/v1/appointments/patient/{found[0]['patientId']}/history").json()

    assert [patient["fullName"] for patient in found] == ["María García"]
    assert [item["date"] for item in history] == ["2026-03-11", "2026-03-09"]
