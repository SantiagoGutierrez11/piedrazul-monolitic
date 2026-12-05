"""
Reporte de cantidad de citas por mes y profesional en un año.

Cuenta las citas que no están canceladas (agendadas, reagendadas y atendidas) y devuelve siempre
los doce meses y a todos los profesionales activos, aunque no tengan citas, para que el gráfico
no cambie de forma según los datos.
"""
from dataclasses import dataclass
from typing import Protocol

from app.core.exceptions import ValidationError
from app.core.security import Role
from app.modules.appointment.infrastructure.repository import MonthlyCount
from app.shared.clock import Clock

MONTHS = 12
MIN_YEAR = 2000
MAX_YEAR = 2100
REPORT_ROLES = (Role.MEDICO, Role.AGENDADOR, Role.ADMINISTRADOR)


class MonthlyCounts(Protocol):
    def count_by_month_and_doctor(self, year: int) -> list[MonthlyCount]: ...

    def years_with_appointments(self) -> list[int]: ...


class ActiveDoctors(Protocol):
    """Contrato que el módulo `medical_staff` expone para listar a los profesionales."""

    def list_active(self) -> list: ...


@dataclass(frozen=True)
class DoctorMonthlyCounts:
    doctor_id: int
    doctor_name: str
    counts: list[int]  # enero a diciembre

    @property
    def total(self) -> int:
        return sum(self.counts)


@dataclass(frozen=True)
class MonthlyReport:
    year: int
    doctors: list[DoctorMonthlyCounts]
    available_years: list[int]

    @property
    def month_totals(self) -> list[int]:
        return [sum(doctor.counts[month] for doctor in self.doctors) for month in range(MONTHS)]

    @property
    def total(self) -> int:
        return sum(self.month_totals)


class MonthlyAppointmentsReport:
    def __init__(self, counts: MonthlyCounts, doctors: ActiveDoctors, clock: Clock):
        self._counts = counts
        self._doctors = doctors
        self._clock = clock

    def execute(self, year: int | None = None) -> MonthlyReport:
        year = self._clock.now().year if year is None else year
        if not MIN_YEAR <= year <= MAX_YEAR:
            raise ValidationError(f"El año debe estar entre {MIN_YEAR} y {MAX_YEAR}")

        rows: dict[int, list[int]] = {}
        names: dict[int, str] = {}
        for doctor in self._doctors.list_active():
            rows[doctor.doctor_id] = [0] * MONTHS
            names[doctor.doctor_id] = doctor.full_name

        for item in self._counts.count_by_month_and_doctor(year):
            # Un profesional ya inactivo conserva sus citas del año: se muestra con el nombre guardado.
            rows.setdefault(item.doctor_id, [0] * MONTHS)[item.month - 1] = item.count
            names.setdefault(item.doctor_id, item.doctor_name)

        doctors = [
            DoctorMonthlyCounts(doctor_id, names[doctor_id], counts)
            for doctor_id, counts in sorted(rows.items(), key=lambda row: names[row[0]])
        ]
        return MonthlyReport(year=year, doctors=doctors, available_years=self._years(year))

    def _years(self, selected: int) -> list[int]:
        """Años con citas, más el actual y el elegido, para que siempre se pueda volver a ellos."""
        years = {*self._counts.years_with_appointments(), self._clock.now().year, selected}
        return sorted(years, reverse=True)
