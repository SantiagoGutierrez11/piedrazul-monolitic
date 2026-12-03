"""Pruebas unitarias de la exportación de la agenda a CSV (E5-HU4): formato, reglas y caso de uso."""
import csv
import io
from datetime import date, time

import pytest

from app.core.exceptions import ForbiddenError, NotFoundError
from app.core.security import CurrentUser, Role
from app.modules.appointment.application.export_csv import (
    COLUMNS,
    ExportAgendaCsv,
    ensure_can_export,
    exportable,
    filename,
    to_csv,
)
from app.modules.appointment.application.list_appointments import AppointmentWithPatient
from app.modules.appointment.domain.entities import Appointment, AppointmentStatus, ServiceType
from app.modules.medical_staff.application.directory import DoctorSummary
from app.modules.patient.application.directory import PatientSummary

ON_DATE = date(2026, 3, 9)


def _item(
    start: time,
    name: str | None = "Carlos Rodríguez",
    status: AppointmentStatus = AppointmentStatus.AGENDADA,
    phone: str = "+57 310 987 6543",
    document: str = "CC 1061234890",
) -> AppointmentWithPatient:
    appointment = Appointment(
        patient_id=1,
        doctor_id=1,
        doctor_name="Dra. Laura Muñoz",
        service_type=ServiceType.CONSULTA_GENERAL,
        date=ON_DATE,
        start_time=start,
        end_time=time(start.hour, 30),
        reason="",
        status=status,
    )
    patient = PatientSummary(patient_id=1, full_name=name, phone=phone, document=document) if name else None
    return AppointmentWithPatient(appointment=appointment, patient=patient)


def _user(*roles: Role) -> CurrentUser:
    return CurrentUser(user_id="u1", email="x@piedrazul.com", full_name="Usuario", roles=frozenset(roles))


def _rows(content: bytes) -> list[list[str]]:
    return list(csv.reader(io.StringIO(content.decode("utf-8-sig")), delimiter=";"))


# ---------------------------------------------------------------- Formato del archivo


def test_filename_has_no_accents_or_spaces():
    assert filename("Dra. Laura Muñoz", ON_DATE) == "citas_dra-laura-munoz_2026-03-09.csv"


def test_filename_falls_back_when_the_name_has_no_latin_letters():
    assert filename("日本語", ON_DATE) == "citas_profesional_2026-03-09.csv"


def test_file_starts_with_the_utf8_bom_so_excel_keeps_the_accents():
    content = to_csv([_item(time(8, 0))])

    assert content.startswith(b"\xef\xbb\xbf")
    assert "Rodríguez" in content.decode("utf-8-sig")


def test_file_uses_semicolons_and_the_agreed_columns():
    rows = _rows(to_csv([_item(time(8, 0))]))

    assert tuple(rows[0]) == COLUMNS
    assert rows[1] == ["08:00", "Carlos Rodríguez", "CC 1061234890", "+57 310 987 6543", "Consulta General", "Agendada"]


def test_a_missing_patient_is_written_as_unregistered():
    rows = _rows(to_csv([_item(time(9, 0), name=None)]))

    assert rows[1][1:4] == ["Paciente sin registrar", "", ""]


def test_cells_that_look_like_formulas_are_neutralised_but_phones_are_not():
    rows = _rows(to_csv([_item(time(8, 0), name="=HYPERLINK(\"http://x\")")]))

    assert rows[1][1].startswith("'=")
    assert rows[1][3] == "+57 310 987 6543"  # un teléfono empieza por "+" y no es una fórmula


# ---------------------------------------------------------------- Qué citas van en el archivo


def test_cancelled_appointments_are_left_out_and_the_rest_are_sorted_by_time():
    listing = [
        _item(time(10, 0)),
        _item(time(9, 0), status=AppointmentStatus.CANCELADA),
        _item(time(8, 0), status=AppointmentStatus.ATENDIDA),
    ]

    assert [item.appointment.start_time for item in exportable(listing)] == [time(8, 0), time(10, 0)]


# ---------------------------------------------------------------- Quién exporta


@pytest.mark.parametrize("role", [Role.AGENDADOR, Role.ADMINISTRADOR])
def test_scheduler_and_administrator_export_any_agenda(role):
    ensure_can_export(_user(role), doctor_id=2, own_doctor_id=None)


def test_a_doctor_exports_only_their_own_agenda():
    ensure_can_export(_user(Role.MEDICO), doctor_id=1, own_doctor_id=1)
    with pytest.raises(ForbiddenError):
        ensure_can_export(_user(Role.MEDICO), doctor_id=2, own_doctor_id=1)


@pytest.mark.parametrize("roles", [(Role.PACIENTE,), (Role.MEDICO,)])
def test_nobody_else_exports(roles):
    with pytest.raises(ForbiddenError):
        ensure_can_export(_user(*roles), doctor_id=1, own_doctor_id=None)


# ---------------------------------------------------------------- Caso de uso con dobles


class FakeListing:
    def __init__(self, items):
        self._items = items
        self.calls = []

    def by_doctor_and_date(self, doctor_id, on_date):
        self.calls.append((doctor_id, on_date))
        return self._items


class FakeDoctors:
    def __init__(self, doctor: DoctorSummary | None = None, own_id: int | None = None):
        self._doctor, self._own_id = doctor, own_id

    def find(self, doctor_id):
        return self._doctor

    def find_id_by_user(self, user_id):
        return self._own_id


LAURA = DoctorSummary(doctor_id=1, full_name="Dra. Laura Muñoz", specialty="Medicina General", active=True)


def test_the_use_case_builds_the_file_for_the_requested_agenda():
    listing = FakeListing([_item(time(8, 0)), _item(time(9, 0), status=AppointmentStatus.CANCELADA)])
    use_case = ExportAgendaCsv(listing, FakeDoctors(LAURA))

    result = use_case.execute(_user(Role.AGENDADOR), doctor_id=1, on_date=ON_DATE)

    assert listing.calls == [(1, ON_DATE)]
    assert result.filename == "citas_dra-laura-munoz_2026-03-09.csv"
    assert len(_rows(result.content)) == 2  # encabezado + una cita (la cancelada no va)


def test_the_use_case_returns_nothing_when_there_is_nothing_to_export():
    only_cancelled = FakeListing([_item(time(8, 0), status=AppointmentStatus.CANCELADA)])

    assert ExportAgendaCsv(only_cancelled, FakeDoctors(LAURA)).execute(_user(Role.AGENDADOR), 1, ON_DATE) is None


def test_the_use_case_rejects_an_unknown_professional():
    with pytest.raises(NotFoundError):
        ExportAgendaCsv(FakeListing([]), FakeDoctors(None)).execute(_user(Role.AGENDADOR), 99, ON_DATE)


def test_the_use_case_blocks_a_doctor_asking_for_another_agenda_before_reading_it():
    listing = FakeListing([_item(time(8, 0))])
    use_case = ExportAgendaCsv(listing, FakeDoctors(LAURA, own_id=2))

    with pytest.raises(ForbiddenError):
        use_case.execute(_user(Role.MEDICO), doctor_id=1, on_date=ON_DATE)

    assert listing.calls == []
