"""
Composition root del módulo de citas: el único lugar que decide qué clase concreta cumple cada
puerto de `domain/ports.py`. Las rutas reciben los casos de uso ya armados con `Depends`.
"""
from fastapi import Depends
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.modules.appointment.application.appointment_status import (
    AttendAppointment,
    CancelAppointment,
    CancelPatientAppointment,
)
from app.modules.appointment.application.export_csv import ExportAgendaCsv
from app.modules.appointment.application.missed_appointments import CloseMissedAppointments
from app.modules.appointment.application.list_appointments import ListAppointments
from app.modules.appointment.application.monthly_report import MonthlyAppointmentsReport
from app.modules.appointment.application.patient_history import PatientHistoryQuery
from app.modules.appointment.application.scheduling.patient_scheduling import (
    SchedulePatientAppointment,
)
from app.modules.appointment.application.scheduling_options import SchedulingOptionsQuery
from app.modules.appointment.application.summary import AppointmentSummaryQuery
from app.modules.appointment.application.upcoming import UpcomingAppointmentsQuery
from app.modules.appointment.infrastructure.authorization_repository import AuthorizationRepository
from app.modules.appointment.infrastructure.repository import AppointmentRepository
from app.modules.configuration.application.directory import ConfigurationDirectory
from app.modules.configuration.infrastructure.repository import ConfigurationRepository
from app.modules.medical_staff.application.directory import DoctorDirectory
from app.modules.medical_staff.infrastructure.repository import DoctorRepository
from app.modules.patient.application.directory import PatientDirectory
from app.modules.patient.infrastructure.repository import PatientRepository
from app.shared.clock import Clock, get_clock


def get_appointments(db: Session = Depends(get_db)) -> AppointmentRepository:
    return AppointmentRepository(db)


def get_authorizations(db: Session = Depends(get_db)) -> AuthorizationRepository:
    return AuthorizationRepository(db)


def get_patients(db: Session = Depends(get_db)) -> PatientDirectory:
    return PatientDirectory(PatientRepository(db))


def get_doctors(db: Session = Depends(get_db)) -> DoctorDirectory:
    return DoctorDirectory(DoctorRepository(db))


def get_schedules(db: Session = Depends(get_db)) -> ConfigurationDirectory:
    return ConfigurationDirectory(ConfigurationRepository(db))


def get_list_appointments(
    appointments: AppointmentRepository = Depends(get_appointments),
    patients: PatientDirectory = Depends(get_patients),
) -> ListAppointments:
    return ListAppointments(appointments, patients)


def get_export_agenda_csv(
    listing: ListAppointments = Depends(get_list_appointments),
    doctors: DoctorDirectory = Depends(get_doctors),
) -> ExportAgendaCsv:
    return ExportAgendaCsv(listing, doctors)


def get_patient_history(
    listing: ListAppointments = Depends(get_list_appointments),
    patients: PatientDirectory = Depends(get_patients),
) -> PatientHistoryQuery:
    return PatientHistoryQuery(listing, patients)


def get_summary(
    appointments: AppointmentRepository = Depends(get_appointments),
    clock: Clock = Depends(get_clock),
) -> AppointmentSummaryQuery:
    return AppointmentSummaryQuery(appointments, clock)


def get_upcoming(
    listing: ListAppointments = Depends(get_list_appointments),
    doctors: DoctorDirectory = Depends(get_doctors),
    clock: Clock = Depends(get_clock),
) -> UpcomingAppointmentsQuery:
    return UpcomingAppointmentsQuery(listing, doctors, clock)


def get_monthly_report(
    appointments: AppointmentRepository = Depends(get_appointments),
    doctors: DoctorDirectory = Depends(get_doctors),
    clock: Clock = Depends(get_clock),
) -> MonthlyAppointmentsReport:
    return MonthlyAppointmentsReport(appointments, doctors, clock)


def get_cancel_appointment(
    appointments: AppointmentRepository = Depends(get_appointments),
) -> CancelAppointment:
    return CancelAppointment(appointments)


def get_cancel_patient_appointment(
    appointments: AppointmentRepository = Depends(get_appointments),
    patients: PatientDirectory = Depends(get_patients),
    clock: Clock = Depends(get_clock),
) -> CancelPatientAppointment:
    return CancelPatientAppointment(appointments, patients, clock)


def get_attend_appointment(
    appointments: AppointmentRepository = Depends(get_appointments),
    authorizations: AuthorizationRepository = Depends(get_authorizations),
    clock: Clock = Depends(get_clock),
) -> AttendAppointment:
    return AttendAppointment(appointments, authorizations, clock)


def get_scheduling_options(
    appointments: AppointmentRepository = Depends(get_appointments),
    patients: PatientDirectory = Depends(get_patients),
    schedules: ConfigurationDirectory = Depends(get_schedules),
    authorizations: AuthorizationRepository = Depends(get_authorizations),
    clock: Clock = Depends(get_clock),
) -> SchedulingOptionsQuery:
    return SchedulingOptionsQuery(appointments, patients, schedules, authorizations, clock)


def get_schedule_patient_appointment(
    appointments: AppointmentRepository = Depends(get_appointments),
    patients: PatientDirectory = Depends(get_patients),
    doctors: DoctorDirectory = Depends(get_doctors),
    schedules: ConfigurationDirectory = Depends(get_schedules),
    authorizations: AuthorizationRepository = Depends(get_authorizations),
    clock: Clock = Depends(get_clock),
) -> SchedulePatientAppointment:
    return SchedulePatientAppointment(
        repository=appointments,
        patients=patients,
        doctors=doctors,
        schedules=schedules,
        authorizations=authorizations,
        clock=clock,
    )


def close_missed_appointments(
    appointments: AppointmentRepository = Depends(get_appointments),
    clock: Clock = Depends(get_clock),
) -> None:
    """Antes de responder, las citas vencidas pasan a no asistidas."""
    CloseMissedAppointments(appointments, clock).execute()
