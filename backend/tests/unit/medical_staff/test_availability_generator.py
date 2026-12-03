"""Pruebas unitarias de la generación de franjas (Factory Method)."""
from dataclasses import dataclass
from datetime import time

from app.modules.medical_staff.domain.factory.availability_generator import (
    StandardAvailabilityGenerator,
    StandardGeneratorFactory,
)

@dataclass
class Hours:
    start_time: time
    end_time: time
    interval_minutes: int


# ---------------------------------------------------------------- Generador


def test_factory_creates_the_standard_generator():
    assert isinstance(StandardGeneratorFactory().get_generator(), StandardAvailabilityGenerator)


def test_only_slots_that_fit_in_the_shift_are_generated():
    slots = StandardAvailabilityGenerator().generate(Hours(time(8, 0), time(10, 0), 45), set())

    assert [slot.time for slot in slots] == [time(8, 0), time(8, 45)]


def test_occupied_slots_are_flagged_and_past_ones_dropped():
    slots = StandardAvailabilityGenerator().generate(
        Hours(time(8, 0), time(10, 0), 30), occupied={time(9, 30)}, not_before=time(8, 40)
    )

    assert [(slot.time, slot.available) for slot in slots] == [(time(9, 0), True), (time(9, 30), False)]
