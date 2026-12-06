"""
Historial de citas de un paciente, consultado por el personal a partir de su cédula (E7-HU1).

Incluye todas las citas, también las canceladas. Un paciente no consulta el historial de
otro: el suyo lo ve en "Mis citas".
"""
from app.core.exceptions import NotFoundError
from app.core.security import Role
from app.modules.appointment.application.list_appointments import (
    AppointmentWithPatient,
    ListAppointments,
)
from app.modules.appointment.domain.ports import PatientLookup

# El terapista también tiene el rol `medico`.
HISTORY_ROLES = (Role.MEDICO, Role.AGENDADOR, Role.ADMINISTRADOR)


def newest_first(listing: list[AppointmentWithPatient]) -> list[AppointmentWithPatient]:
    """De la cita más reciente a la más antigua; el mismo día, la de hora más tarde primero."""
    return sorted(
        listing,
        key=lambda item: (item.appointment.date, item.appointment.start_time),
        reverse=True,
    )


class PatientHistoryQuery:
    def __init__(self, listing: ListAppointments, patients: PatientLookup):
        self._listing = listing
        self._patients = patients

    def execute(self, patient_id: int) -> list[AppointmentWithPatient]:
        if not self._patients.exists(patient_id):
            raise NotFoundError("El paciente no existe")
        return newest_first(self._listing.by_patient(patient_id))
