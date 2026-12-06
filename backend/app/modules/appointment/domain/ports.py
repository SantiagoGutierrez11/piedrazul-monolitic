"""
Puertos del módulo de citas: lo que necesita de su propia persistencia y de los otros módulos.

Son Protocol (tipado estructural): los repositorios de este módulo y las clases `*Directory` de
`medical_staff`, `patient` y `configuration` los cumplen sin importar este archivo. Qué clase
cumple cada puerto se decide en `api/dependencies.py`.
"""
from dataclasses import dataclass
from datetime import date, datetime, time
from typing import Protocol

from app.modules.appointment.domain.entities import Appointment, PatientAuthorization


@dataclass(frozen=True)
class MonthlyCount:
    """Citas no canceladas de un profesional en un mes."""

    doctor_id: int
    doctor_name: str
    month: int
    count: int


class PatientAppointments(Protocol):
    def find_active_by_patient(self, patient_id: int, from_date: date) -> list[Appointment]: ...


class AppointmentStore(PatientAppointments, Protocol):
    """Lo implementa `infrastructure.repository.AppointmentRepository`."""

    def find_by_id(self, appointment_id: int) -> Appointment | None: ...

    def find_by_patient(self, patient_id: int) -> list[Appointment]: ...

    def find_by_doctor_and_date(self, doctor_id: int, on_date: date) -> list[Appointment]: ...

    def find_by_doctor_between(self, doctor_id: int, date_from: date, date_to: date) -> list[Appointment]: ...

    def find_between(self, date_from: date, date_to: date) -> list[Appointment]: ...

    def find_active_between(
        self, date_from: date, date_to: date, doctor_id: int | None = None
    ) -> list[Appointment]: ...

    def count_active_from(self, from_date: date) -> int: ...

    def count_by_month_and_doctor(self, year: int) -> list[MonthlyCount]: ...

    def years_with_appointments(self) -> list[int]: ...

    def save(self, appointment: Appointment) -> Appointment: ...


class AuthorizationStore(Protocol):
    """Lo implementa `infrastructure.authorization_repository.AuthorizationRepository`."""

    def find_active(self, patient_id: int, now: datetime) -> PatientAuthorization | None: ...

    def save(self, authorization: PatientAuthorization) -> PatientAuthorization: ...


class DoctorInfo(Protocol):
    doctor_id: int
    full_name: str
    specialty: str
    active: bool


class DoctorLookup(Protocol):
    """Lo implementa `medical_staff` (DoctorDirectory)."""

    def find(self, doctor_id: int) -> DoctorInfo | None: ...

    def find_id_by_user(self, user_id: str) -> int | None: ...

    def list_active(self) -> list[DoctorInfo]: ...


class PatientInfo(Protocol):
    full_name: str
    document: str
    phone: str


class PatientLookup(Protocol):
    """Lo implementa `patient` (PatientDirectory)."""

    def exists(self, patient_id: int) -> bool: ...

    def find_id_by_user(self, user_id: str) -> int | None: ...

    def find_summaries(self, patient_ids: set[int]) -> dict[int, PatientInfo]: ...


class WorkingHoursInfo(Protocol):
    start_time: time
    end_time: time
    interval_minutes: int


class ScheduleLookup(Protocol):
    """Lo implementa `configuration` (ConfigurationDirectory)."""

    def appointment_window_weeks(self) -> int: ...

    def working_hours_on(self, doctor_id: int, on_date: date) -> WorkingHoursInfo | None: ...
