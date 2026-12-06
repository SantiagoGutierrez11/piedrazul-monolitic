"""
Entidades de dominio de citas médicas.

Aquí viven las invariantes de negocio (p. ej. `cancel()`, `mark_as_attended()`),
no en los routers ni en los servicios de aplicación.
"""
import calendar
from dataclasses import dataclass, field
from datetime import date, datetime, time, timedelta
from enum import Enum

from app.core.exceptions import ConflictError, ValidationError


class ServiceType(str, Enum):
    """Servicios que ofrece Piedrazul; cada uno lo presta una especialidad."""

    CONSULTA_GENERAL = "CONSULTA_GENERAL"
    FISIOTERAPIA = "FISIOTERAPIA"
    QUIROPRAXIA = "QUIROPRAXIA"
    TERAPIA_NEURAL = "TERAPIA_NEURAL"

    @property
    def label(self) -> str:
        return _SERVICE_LABELS[self]

    @property
    def specialty(self) -> str:
        """Especialidad del profesional que presta el servicio."""
        return _SERVICE_SPECIALTIES[self]

    @property
    def requires_authorization(self) -> bool:
        """Los servicios especializados exigen que un médico los autorice en una Consulta General."""
        return self is not ServiceType.CONSULTA_GENERAL


_SERVICE_LABELS = {
    ServiceType.CONSULTA_GENERAL: "Consulta General",
    ServiceType.FISIOTERAPIA: "Fisioterapia",
    ServiceType.QUIROPRAXIA: "Quiropraxia",
    ServiceType.TERAPIA_NEURAL: "Terapia Neural",
}

_SERVICE_SPECIALTIES = {
    ServiceType.CONSULTA_GENERAL: "Medicina General",
    ServiceType.FISIOTERAPIA: "Fisioterapia",
    ServiceType.QUIROPRAXIA: "Quiropraxia",
    ServiceType.TERAPIA_NEURAL: "Terapia Neural",
}


class AppointmentStatus(str, Enum):
    AGENDADA = "AGENDADA"
    REAGENDADA = "REAGENDADA"
    ATENDIDA = "ATENDIDA"
    CANCELADA = "CANCELADA"
    NO_ASISTIO = "NO_ASISTIO"


ACTIVE_STATUSES = frozenset({AppointmentStatus.AGENDADA, AppointmentStatus.REAGENDADA})

# El paciente puede cancelar su cita mientras no haya llegado la hora de inicio, y debe justificarlo.
MIN_CANCELLATION_REASON_LENGTH = 10

# Una cita que sigue pendiente una hora después de su final se da por no asistida.
MISSED_AFTER = timedelta(hours=1)
MAX_CANCELLATION_REASON_LENGTH = 255


@dataclass
class Appointment:
    patient_id: int
    doctor_id: int
    doctor_name: str
    service_type: ServiceType
    date: date
    start_time: time
    end_time: time
    reason: str
    notes: str = ""
    status: AppointmentStatus = AppointmentStatus.AGENDADA
    appointment_id: int | None = field(default=None)
    cancellation_reason: str = ""

    @property
    def is_active(self) -> bool:
        return self.status in ACTIVE_STATUSES

    def schedule(self) -> None:
        self.status = AppointmentStatus.AGENDADA

    def reschedule(self) -> None:
        self.status = AppointmentStatus.REAGENDADA

    def _ensure_not_closed(self) -> None:
        if self.status == AppointmentStatus.CANCELADA:
            raise ConflictError("La cita ya está cancelada")
        if self.status == AppointmentStatus.ATENDIDA:
            raise ConflictError("No se puede cancelar una cita que ya fue atendida")
        if self.status == AppointmentStatus.NO_ASISTIO:
            raise ConflictError("No se puede cancelar una cita a la que el paciente no asistió")

    def cancel(self, reason: str = "") -> None:
        """Cancelación del personal: sin anticipación mínima y con justificación opcional."""
        self._ensure_not_closed()
        self.status = AppointmentStatus.CANCELADA
        self.cancellation_reason = reason.strip()

    @property
    def starts_at(self) -> datetime:
        return datetime.combine(self.date, self.start_time)

    @property
    def ends_at(self) -> datetime:
        return datetime.combine(self.date, self.end_time)

    def mark_as_missed_if_overdue(self, now: datetime) -> bool:
        """Pasa a no asistida si sigue pendiente una hora después de terminar. Dice si cambió."""
        if self.is_active and now >= self.ends_at + MISSED_AFTER:
            self.status = AppointmentStatus.NO_ASISTIO
            return True
        return False

    def can_be_cancelled_by_patient(self, now: datetime) -> bool:
        """Una cita activa se puede cancelar mientras no haya llegado su hora de inicio."""
        return self.is_active and now < self.starts_at

    def cancel_by_patient(self, now: datetime, reason: str) -> None:
        """Cancelación del propio paciente: antes de la hora de la cita y dejando la justificación."""
        self._ensure_not_closed()
        if now >= self.starts_at:
            raise ValidationError("La hora de la cita ya pasó; no se puede cancelar")
        reason = reason.strip()
        if not reason:
            raise ValidationError("Debes escribir el motivo de la cancelación")
        if len(reason) < MIN_CANCELLATION_REASON_LENGTH:
            raise ValidationError(
                f"El motivo de la cancelación debe tener al menos {MIN_CANCELLATION_REASON_LENGTH} caracteres"
            )
        if len(reason) > MAX_CANCELLATION_REASON_LENGTH:
            raise ValidationError(
                f"El motivo de la cancelación no puede superar los {MAX_CANCELLATION_REASON_LENGTH} caracteres"
            )
        self.cancel(reason)

    def mark_as_attended(self, today: date) -> None:
        if self.status == AppointmentStatus.CANCELADA:
            raise ConflictError("No se puede atender una cita cancelada")
        if self.status == AppointmentStatus.ATENDIDA:
            raise ConflictError("La cita ya fue atendida")
        if self.date != today:
            raise ValidationError("Solo se puede marcar como atendida el mismo día de la cita")
        self.status = AppointmentStatus.ATENDIDA


@dataclass
class PatientAuthorization:
    """
    Autorización que un médico otorga al atender una Consulta General para que el paciente
    pueda agendar un servicio especializado. Se usa una sola vez y caduca al mes.
    """

    patient_id: int
    service_type: ServiceType
    authorized_at: datetime
    expires_at: datetime
    authorized_by_doctor_id: int
    appointment_id: int
    used: bool = False
    authorization_id: int | None = None

    @classmethod
    def grant(cls, appointment: Appointment, service_type: ServiceType, now: datetime) -> "PatientAuthorization":
        if not service_type.requires_authorization:
            raise ValidationError("La Consulta General no requiere autorización")
        return cls(
            patient_id=appointment.patient_id,
            service_type=service_type,
            authorized_at=now,
            expires_at=_one_month_after(now),
            authorized_by_doctor_id=appointment.doctor_id,
            appointment_id=appointment.appointment_id,
        )

    def is_active(self, now: datetime) -> bool:
        return not self.used and now < self.expires_at

    def mark_used(self) -> None:
        self.used = True


def _one_month_after(moment: datetime) -> datetime:
    year, month = (moment.year + 1, 1) if moment.month == 12 else (moment.year, moment.month + 1)
    day = min(moment.day, calendar.monthrange(year, month)[1])
    return moment.replace(year=year, month=month, day=day)
