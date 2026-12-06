"""
Rutas montadas bajo /api/v1/appointments. Cada handler revisa el rol, llama a un caso de uso
(armado en dependencies.py) y traduce el resultado a la respuesta HTTP.
"""
from datetime import date

from fastapi import APIRouter, Depends, Query, Response

from app.core.security import CurrentUser, Role, require_role
from app.modules.appointment.api import dependencies as deps
from app.modules.appointment.api.schemas import (
    AppointmentResponse,
    AttendRequest,
    CancelRequest,
    DayCountResponse,
    MonthlyReportResponse,
    PatientBookingRequest,
    SchedulingOptionsResponse,
    SummaryResponse,
    UpcomingResponse,
)
from app.modules.appointment.application import export_csv, upcoming as upcoming_query
from app.modules.appointment.application.agenda_scope import doctor_in_scope
from app.modules.appointment.application.appointment_status import (
    AttendAppointment,
    CancelAppointment,
    CancelPatientAppointment,
)
from app.modules.appointment.application.export_csv import ExportAgendaCsv
from app.modules.appointment.application.list_appointments import ListAppointments
from app.modules.appointment.application.monthly_report import REPORT_ROLES, MonthlyAppointmentsReport
from app.modules.appointment.application.patient_history import HISTORY_ROLES, PatientHistoryQuery
from app.modules.appointment.application.scheduling.patient_scheduling import (
    SchedulePatientAppointment,
)
from app.modules.appointment.application.scheduling_options import SchedulingOptionsQuery
from app.modules.appointment.application.summary import AppointmentSummaryQuery
from app.modules.appointment.application.upcoming import UpcomingAppointmentsQuery
from app.modules.appointment.domain.entities import AppointmentStatus, ServiceType
from app.modules.appointment.domain.ports import DoctorLookup

router = APIRouter(dependencies=[Depends(deps.close_missed_appointments)])

STAFF = (Role.AGENDADOR, Role.MEDICO, Role.ADMINISTRADOR)
current_patient_user = require_role(Role.PACIENTE)


@router.get(
    "/doctor/{doctor_id}/date/{date}",
    response_model=list[AppointmentResponse],
)
def list_by_doctor_and_date(
    doctor_id: int,
    date: date,
    service_type: ServiceType | None = None,
    status: AppointmentStatus | None = None,
    user: CurrentUser = Depends(require_role(*STAFF)),
    listing: ListAppointments = Depends(deps.get_list_appointments),
    doctors: DoctorLookup = Depends(deps.get_doctors),
):
    doctor_id = doctor_in_scope(user, doctor_id, doctors)
    result = listing.by_doctor_and_date(doctor_id, date, service_type, status)
    return [AppointmentResponse.from_listing(item) for item in result]


@router.get(
    "/doctor/{doctor_id}/date/{date}/export",
    response_class=Response,
    responses={
        200: {"content": {"text/csv": {}}, "description": "Archivo CSV de la agenda"},
        204: {"description": "El profesional no tiene citas que exportar en esa fecha"},
    },
)
def export_agenda_csv(
    doctor_id: int,
    date: date,
    user: CurrentUser = Depends(require_role(*export_csv.EXPORT_ROLES)),
    use_case: ExportAgendaCsv = Depends(deps.get_export_agenda_csv),
):
    """Agenda del profesional en la fecha, en CSV para abrir en Excel (sin citas canceladas)."""
    csv_file = use_case.execute(user, doctor_id, date)
    if csv_file is None:
        return Response(status_code=204)
    return Response(
        content=csv_file.content,
        media_type=export_csv.MEDIA_TYPE,
        headers={"Content-Disposition": f'attachment; filename="{csv_file.filename}"'},
    )


@router.get(
    "/patient/{patient_id}",
    response_model=list[AppointmentResponse],
    dependencies=[Depends(require_role(*STAFF))],
)
def list_by_patient(patient_id: int, listing: ListAppointments = Depends(deps.get_list_appointments)):
    return [AppointmentResponse.from_listing(item) for item in listing.by_patient(patient_id)]


@router.get(
    "/patient/{patient_id}/history",
    response_model=list[AppointmentResponse],
    dependencies=[Depends(require_role(*HISTORY_ROLES))],
)
def patient_history(patient_id: int, query: PatientHistoryQuery = Depends(deps.get_patient_history)):
    """Historial completo del paciente (incluye canceladas), de la cita más reciente a la más antigua."""
    return [AppointmentResponse.from_listing(item) for item in query.execute(patient_id)]


@router.get(
    "/date/{on_date}",
    response_model=list[AppointmentResponse],
)
def list_by_date(
    on_date: date,
    doctor_id: int | None = None,
    user: CurrentUser = Depends(require_role(*STAFF)),
    listing: ListAppointments = Depends(deps.get_list_appointments),
    doctors: DoctorLookup = Depends(deps.get_doctors),
):
    """Citas de todos los profesionales (o de uno) en una fecha; el médico solo ve las suyas."""
    doctor_id = doctor_in_scope(user, doctor_id, doctors)
    return [AppointmentResponse.from_listing(item) for item in listing.by_date(on_date, doctor_id)]


@router.get(
    "/summary",
    response_model=SummaryResponse,
    dependencies=[Depends(require_role(Role.AGENDADOR, Role.ADMINISTRADOR))],
)
def summary(query: AppointmentSummaryQuery = Depends(deps.get_summary)):
    result = query.execute()
    return SummaryResponse(
        today=result.today,
        pending=result.pending,
        week=[DayCountResponse(date=day.date, count=day.count) for day in result.week],
    )


@router.get("/upcoming", response_model=UpcomingResponse)
def upcoming(
    weeks: int = Query(upcoming_query.DEFAULT_WEEKS, ge=1, le=upcoming_query.MAX_WEEKS),
    doctor_id: int | None = None,
    user: CurrentUser = Depends(require_role(*upcoming_query.UPCOMING_ROLES)),
    query: UpcomingAppointmentsQuery = Depends(deps.get_upcoming),
):
    """Próximas citas (desde hoy) agrupadas por semana; el médico solo ve las suyas."""
    return UpcomingResponse.from_result(query.execute(user, weeks, doctor_id))


@router.get(
    "/report/monthly",
    response_model=MonthlyReportResponse,
    dependencies=[Depends(require_role(*REPORT_ROLES))],
)
def monthly_report(
    year: int | None = None,
    report: MonthlyAppointmentsReport = Depends(deps.get_monthly_report),
):
    """Cantidad de citas por mes y profesional en un año (por defecto, el actual)."""
    return MonthlyReportResponse.from_result(report.execute(year))


@router.patch(
    "/{appointment_id}/cancel",
    response_model=AppointmentResponse,
    dependencies=[Depends(require_role(Role.AGENDADOR, Role.ADMINISTRADOR))],
)
def cancel_appointment(
    appointment_id: int,
    payload: CancelRequest | None = None,
    use_case: CancelAppointment = Depends(deps.get_cancel_appointment),
):
    """Cancelación hecha por el personal del centro: sin anticipación mínima y con motivo opcional."""
    reason = payload.reason if payload else ""
    return AppointmentResponse.from_appointment(use_case.execute(appointment_id, reason))


@router.patch(
    "/{appointment_id}/attend",
    response_model=AppointmentResponse,
    dependencies=[Depends(require_role(Role.MEDICO))],
)
def attend(
    appointment_id: int,
    payload: AttendRequest | None = None,
    use_case: AttendAppointment = Depends(deps.get_attend_appointment),
):
    authorized = payload.authorized_service_type if payload else None
    return AppointmentResponse.from_appointment(use_case.execute(appointment_id, authorized))


@router.get("/me", response_model=list[AppointmentResponse])
def my_appointments(
    user: CurrentUser = Depends(current_patient_user),
    listing: ListAppointments = Depends(deps.get_list_appointments),
):
    return [AppointmentResponse.from_listing(item) for item in listing.by_patient_user(user.user_id)]


@router.get("/me/options", response_model=SchedulingOptionsResponse)
def my_scheduling_options(
    user: CurrentUser = Depends(current_patient_user),
    query: SchedulingOptionsQuery = Depends(deps.get_scheduling_options),
):
    return SchedulingOptionsResponse.from_options(query.for_user(user.user_id))


@router.post("/autonomous", status_code=201, response_model=AppointmentResponse)
def schedule_autonomous(
    payload: PatientBookingRequest,
    user: CurrentUser = Depends(current_patient_user),
    use_case: SchedulePatientAppointment = Depends(deps.get_schedule_patient_appointment),
):
    # El paciente siempre agenda para sí mismo: su identidad sale del token, no del cuerpo.
    return AppointmentResponse.from_appointment(use_case.execute(user.user_id, payload.to_booking()))


@router.patch("/me/{appointment_id}/cancel", response_model=AppointmentResponse)
def cancel_my_appointment(
    appointment_id: int,
    payload: CancelRequest | None = None,
    user: CurrentUser = Depends(current_patient_user),
    use_case: CancelPatientAppointment = Depends(deps.get_cancel_patient_appointment),
):
    """El paciente cancela su cita antes de la hora de inicio, dejando la justificación."""
    reason = payload.reason if payload else ""
    return AppointmentResponse.from_appointment(use_case.execute(user.user_id, appointment_id, reason))
