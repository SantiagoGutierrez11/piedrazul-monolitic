"""Qué agenda puede consultar cada rol del personal."""
from app.core.exceptions import ForbiddenError, NotFoundError
from app.core.security import CurrentUser, Role
from app.modules.appointment.domain.ports import DoctorLookup


def doctor_in_scope(user: CurrentUser, doctor_id: int | None, doctors: DoctorLookup) -> int | None:
    """
    Agendador y administrador consultan la agenda de cualquier profesional (o de todos, con
    `None`). El médico solo la suya: se devuelve el profesional asociado a su cuenta.
    """
    if user.has_any((Role.AGENDADOR, Role.ADMINISTRADOR)):
        return doctor_id
    own_doctor_id = doctors.find_id_by_user(user.user_id)
    if own_doctor_id is None:
        raise NotFoundError("No se encontró el perfil del profesional")
    if doctor_id is not None and doctor_id != own_doctor_id:
        raise ForbiddenError("Solo puedes ver tu propia agenda")
    return own_doctor_id
