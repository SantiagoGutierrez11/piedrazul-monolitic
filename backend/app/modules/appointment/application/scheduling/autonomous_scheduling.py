"""Agendamiento que hace el propio paciente desde la web (agendamiento autónomo)."""
from app.modules.appointment.application.scheduling.base import AppointmentSchedulingTemplate
from app.modules.appointment.domain.entities import Appointment
from app.modules.appointment.domain.ports import AppointmentStore, AuthorizationStore
from app.modules.appointment.domain.validators.base import AppointmentValidator
from app.shared.clock import Clock


class AutonomousAppointmentScheduling(AppointmentSchedulingTemplate):
    def __init__(
        self,
        repository: AppointmentStore,
        validators: list[AppointmentValidator],
        authorizations: AuthorizationStore,
        clock: Clock,
    ):
        super().__init__(repository, validators)
        self._authorizations = authorizations
        self._clock = clock

    def _after_save(self, appointment: Appointment) -> None:
        """La autorización médica se usa una sola vez: queda consumida con la cita especializada."""
        if not appointment.service_type.requires_authorization:
            return
        authorization = self._authorizations.find_active(appointment.patient_id, self._clock.now())
        if authorization is not None:
            authorization.mark_used()
            self._authorizations.save(authorization)
