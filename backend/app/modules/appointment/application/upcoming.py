"""
Próximas citas agrupadas por semana, para el reporte del médico, el agendador y el
administrador.

Cada semana va de lunes a domingo; la primera es la semana en curso y solo trae citas desde
hoy. Se incluyen las semanas sin citas para que el reporte muestre también los huecos.
"""
from dataclasses import dataclass
from datetime import date, timedelta

from app.core.security import CurrentUser, Role
from app.modules.appointment.application.agenda_scope import doctor_in_scope
from app.modules.appointment.application.list_appointments import (
    AppointmentWithPatient,
    ListAppointments,
)
from app.modules.appointment.domain.ports import DoctorLookup
from app.shared.clock import Clock

DEFAULT_WEEKS = 4
MAX_WEEKS = 8
UPCOMING_ROLES = (Role.MEDICO, Role.AGENDADOR, Role.ADMINISTRADOR)


@dataclass(frozen=True)
class UpcomingWeek:
    start: date  # lunes
    end: date  # domingo
    appointments: list[AppointmentWithPatient]


@dataclass(frozen=True)
class UpcomingAppointments:
    date_from: date
    date_to: date
    weeks: list[UpcomingWeek]


class UpcomingAppointmentsQuery:
    def __init__(self, listing: ListAppointments, doctors: DoctorLookup, clock: Clock):
        self._listing = listing
        self._doctors = doctors
        self._clock = clock

    def execute(
        self, user: CurrentUser, weeks: int = DEFAULT_WEEKS, doctor_id: int | None = None
    ) -> UpcomingAppointments:
        doctor_id = doctor_in_scope(user, doctor_id, self._doctors)
        today = self._clock.now().date()
        mondays = [today - timedelta(days=today.weekday()) + timedelta(weeks=n) for n in range(weeks)]
        date_to = mondays[-1] + timedelta(days=6)

        by_week: dict[date, list[AppointmentWithPatient]] = {monday: [] for monday in mondays}
        for item in self._listing.active_between(today, date_to, doctor_id):
            appointment_date = item.appointment.date
            by_week[appointment_date - timedelta(days=appointment_date.weekday())].append(item)

        return UpcomingAppointments(
            date_from=today,
            date_to=date_to,
            weeks=[
                UpcomingWeek(start=monday, end=monday + timedelta(days=6), appointments=by_week[monday])
                for monday in mondays
            ],
        )
