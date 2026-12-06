"""
Template Method del agendamiento.

`execute()` fija los pasos: validar, marcar la cita como agendada, guardar y publicar el evento.
Lo que pasa justo después de guardar lo decide cada forma de agendar en `_after_save`.
"""
from abc import ABC, abstractmethod

from app.core.event_bus import publish
from app.modules.appointment.domain.entities import Appointment
from app.modules.appointment.domain.ports import AppointmentStore
from app.modules.appointment.domain.validators.base import AppointmentValidator


class AppointmentSchedulingTemplate(ABC):
    def __init__(self, repository: AppointmentStore, validators: list[AppointmentValidator]):
        self._repository = repository
        self._validators = validators

    def execute(self, appointment: Appointment) -> Appointment:
        existing_on_date = self._repository.find_by_doctor_and_date(
            appointment.doctor_id, appointment.date
        )
        for validator in self._validators:
            validator.validate(appointment, existing_on_date)

        appointment.schedule()
        saved = self._repository.save(appointment)
        self._after_save(saved)
        publish("appointment.scheduled", {"appointment_id": saved.appointment_id})
        return saved

    @abstractmethod
    def _after_save(self, appointment: Appointment) -> None:
        raise NotImplementedError
