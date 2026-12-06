"""Cierre de las citas a las que el paciente no llegó y nadie marcó como atendidas."""
from datetime import date

from app.core.event_bus import publish
from app.modules.appointment.domain.entities import MISSED_AFTER
from app.modules.appointment.domain.ports import AppointmentStore
from app.shared.clock import Clock


class CloseMissedAppointments:
    """
    Se ejecuta antes de cada consulta de citas: así no hace falta una tarea programada, que en un
    servidor que se duerme cuando no hay tráfico no correría a tiempo.
    """

    def __init__(self, repository: AppointmentStore, clock: Clock):
        self._repository = repository
        self._clock = clock

    def execute(self) -> int:
        now = self._clock.now()
        last_day = (now - MISSED_AFTER).date()
        closed = 0
        for appointment in self._repository.find_active_between(date.min, last_day):
            if appointment.mark_as_missed_if_overdue(now):
                self._repository.save(appointment)
                publish("appointment.missed", {"appointment_id": appointment.appointment_id})
                closed += 1
        return closed
