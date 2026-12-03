"""Pruebas de componente del endpoint que exporta la agenda a CSV (E5-HU4): HTTP, roles y archivo."""
import csv
import io
from datetime import date, time

from app.core.security import Role
from app.modules.appointment.domain.entities import AppointmentStatus
from app.modules.medical_staff.domain.entities import Doctor
from app.modules.medical_staff.infrastructure.repository import DoctorRepository
from tests.scheduling_helpers import CARLOS_ID, GENERAL, MARIA_ID, PHYSIO, book, create_clinic

MONDAY = date(2026, 3, 9)


def _url(doctor_id: int, on_date: str = "2026-03-09") -> str:
    return f"/api/v1/appointments/doctor/{doctor_id}/date/{on_date}/export"


def _link_doctor_account(db_session, doctor_id: int, user_id: str) -> None:
    doctors = DoctorRepository(db_session)
    doctor = doctors.find_by_id(doctor_id)
    doctors.save(Doctor(doctor_id=doctor_id, full_name=doctor.full_name, specialty=doctor.specialty, user_id=user_id))


def _rows(response) -> list[list[str]]:
    return list(csv.reader(io.StringIO(response.content.decode("utf-8-sig")), delimiter=";"))


def test_the_scheduler_downloads_a_csv_file_without_the_cancelled_appointments(client, db_session, login_as):
    create_clinic(db_session)
    book(db_session, MARIA_ID, GENERAL, MONDAY, time(10, 0))
    book(db_session, CARLOS_ID, GENERAL, MONDAY, time(8, 0))
    book(db_session, CARLOS_ID, GENERAL, MONDAY, time(9, 0), status=AppointmentStatus.CANCELADA)
    login_as(Role.AGENDADOR)

    response = client.get(_url(GENERAL))

    assert response.status_code == 200
    assert response.headers["content-type"] == "text/csv; charset=utf-8"
    assert response.headers["content-disposition"] == 'attachment; filename="citas_dra-laura-munoz_2026-03-09.csv"'
    assert response.content.startswith(b"\xef\xbb\xbf")
    rows = _rows(response)
    assert rows[0] == ["Hora", "Paciente", "Documento", "Teléfono", "Servicio", "Estado"]
    assert [(row[0], row[1]) for row in rows[1:]] == [("08:00", "Carlos Rodríguez"), ("10:00", "María García")]


def test_a_day_without_appointments_answers_no_content(client, db_session, login_as):
    create_clinic(db_session)
    login_as(Role.ADMINISTRADOR)

    assert client.get(_url(GENERAL)).status_code == 204


def test_an_unknown_professional_is_not_found(client, db_session, login_as):
    create_clinic(db_session)
    login_as(Role.AGENDADOR)

    response = client.get(_url(999))

    assert response.status_code == 404
    assert response.json()["message"] == "El profesional no existe"


def test_a_doctor_exports_their_own_agenda_but_not_another(client, db_session, login_as):
    create_clinic(db_session)
    _link_doctor_account(db_session, GENERAL, "kc-laura")
    book(db_session, MARIA_ID, GENERAL, MONDAY, time(8, 0))
    book(db_session, CARLOS_ID, PHYSIO, MONDAY, time(8, 0))
    login_as(Role.MEDICO, user_id="kc-laura")

    own = client.get(_url(GENERAL))
    other = client.get(_url(PHYSIO))

    assert own.status_code == 200
    assert other.status_code == 403
    assert other.json()["message"] == "Solo puedes exportar tu propia agenda"


def test_a_patient_cannot_export_any_agenda(client, db_session, login_as):
    create_clinic(db_session)
    login_as(Role.PACIENTE)

    assert client.get(_url(GENERAL)).status_code == 403
