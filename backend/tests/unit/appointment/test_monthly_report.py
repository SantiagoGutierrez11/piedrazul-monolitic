"""Pruebas unitarias del reporte de citas por mes y profesional, con dobles en lugar de BD."""
from datetime import datetime
from types import SimpleNamespace

import pytest

from app.core.exceptions import ValidationError
from app.modules.appointment.application.monthly_report import MonthlyAppointmentsReport
from app.modules.appointment.infrastructure.repository import MonthlyCount

NOW = datetime(2026, 3, 11, 7, 0)


class FixedClock:
    def now(self) -> datetime:
        return NOW


class FakeCounts:
    def __init__(self, rows=(), years=()):
        self._rows, self._years = list(rows), list(years)
        self.asked_years: list[int] = []

    def count_by_month_and_doctor(self, year):
        self.asked_years.append(year)
        return self._rows

    def years_with_appointments(self):
        return self._years


class FakeDoctors:
    def __init__(self, *doctors):
        self._doctors = [SimpleNamespace(doctor_id=i, full_name=name) for i, name in doctors]

    def list_active(self):
        return self._doctors


def _report(rows=(), years=(), doctors=((1, "Dra. Laura Muñoz"), (2, "Dr. Juan Pérez"))):
    counts = FakeCounts(rows, years)
    return MonthlyAppointmentsReport(counts, FakeDoctors(*doctors), FixedClock()), counts


def test_uses_the_current_year_when_none_is_given():
    report, counts = _report()

    assert report.execute().year == 2026
    assert counts.asked_years == [2026]


def test_always_returns_twelve_months_for_every_active_doctor():
    result, _ = _report()
    result = result.execute()

    assert [d.doctor_name for d in result.doctors] == ["Dr. Juan Pérez", "Dra. Laura Muñoz"]
    assert all(d.counts == [0] * 12 for d in result.doctors)
    assert result.month_totals == [0] * 12
    assert result.total == 0


def test_places_each_count_in_its_month_and_doctor():
    rows = [
        MonthlyCount(1, "Dra. Laura Muñoz", 1, 4),
        MonthlyCount(1, "Dra. Laura Muñoz", 12, 2),
        MonthlyCount(2, "Dr. Juan Pérez", 1, 3),
    ]
    result = _report(rows)[0].execute(2025)

    by_name = {d.doctor_name: d for d in result.doctors}
    assert by_name["Dra. Laura Muñoz"].counts == [4, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 2]
    assert by_name["Dra. Laura Muñoz"].total == 6
    assert by_name["Dr. Juan Pérez"].counts[0] == 3
    assert result.month_totals[0] == 7
    assert result.month_totals[11] == 2
    assert result.total == 9


def test_keeps_the_appointments_of_a_doctor_who_is_no_longer_active():
    rows = [MonthlyCount(9, "Dr. Retirado", 6, 5)]

    result = _report(rows)[0].execute(2025)

    retirado = next(d for d in result.doctors if d.doctor_id == 9)
    assert retirado.doctor_name == "Dr. Retirado"
    assert retirado.counts[5] == 5


def test_offers_the_years_with_appointments_plus_the_current_and_the_selected_one():
    result = _report(years=[2025, 2024])[0].execute(2030)

    assert result.available_years == [2030, 2026, 2025, 2024]


@pytest.mark.parametrize("year", [1999, 2101, -5, 0])
def test_rejects_a_year_out_of_range(year):
    with pytest.raises(ValidationError, match="El año debe estar entre"):
        _report()[0].execute(year)
