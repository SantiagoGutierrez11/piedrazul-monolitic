"""Consultas de citas: agenda de un médico en una fecha y citas de un paciente."""
from dataclasses import dataclass
from datetime import date

from app.core.exceptions import NotFoundError
from app.modules.appointment.domain.entities import Appointment, AppointmentStatus, ServiceType
from app.modules.appointment.domain.ports import AppointmentStore, PatientInfo, PatientLookup


@dataclass
class AppointmentWithPatient:
    appointment: Appointment
    patient: PatientInfo | None


class ListAppointments:
    def __init__(self, repository: AppointmentStore, patients: PatientLookup):
        self._repository = repository
        self._patients = patients

    def by_doctor_and_date(
        self,
        doctor_id: int,
        on_date: date,
        service_type: ServiceType | None = None,
        status: AppointmentStatus | None = None,
    ) -> list[AppointmentWithPatient]:
        appointments = [
            appointment
            for appointment in self._repository.find_by_doctor_and_date(doctor_id, on_date)
            if (service_type is None or appointment.service_type == service_type)
            and (status is None or appointment.status == status)
        ]
        return self._with_patients(appointments)

    def by_date(self, on_date: date, doctor_id: int | None = None) -> list[AppointmentWithPatient]:
        appointments = [
            appointment
            for appointment in self._repository.find_between(on_date, on_date)
            if doctor_id is None or appointment.doctor_id == doctor_id
        ]
        return self._with_patients(appointments)

    def active_between(
        self, date_from: date, date_to: date, doctor_id: int | None = None
    ) -> list[AppointmentWithPatient]:
        """Citas agendadas o reagendadas en el rango, de todos los profesionales o de uno."""
        return self._with_patients(self._repository.find_active_between(date_from, date_to, doctor_id))

    def by_patient(self, patient_id: int) -> list[AppointmentWithPatient]:
        return self._with_patients(self._repository.find_by_patient(patient_id))

    def by_patient_user(self, user_id: str) -> list[AppointmentWithPatient]:
        """Citas del paciente que inició sesión."""
        patient_id = self._patients.find_id_by_user(user_id)
        if patient_id is None:
            raise NotFoundError("No se encontró el perfil del paciente")
        return self.by_patient(patient_id)

    def _with_patients(self, appointments: list[Appointment]) -> list[AppointmentWithPatient]:
        summaries = self._patients.find_summaries({a.patient_id for a in appointments})
        return [
            AppointmentWithPatient(
                appointment=appointment,
                patient=summaries.get(appointment.patient_id),
            )
            for appointment in appointments
        ]
