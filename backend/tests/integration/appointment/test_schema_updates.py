"""
Una base de datos creada antes de pedir la justificación de la cancelación no tiene la columna
`cancellation_reason`. Al arrancar, la aplicación la agrega sin perder las citas que ya había.
"""
from datetime import date, time

import pytest
from sqlalchemy import inspect, text

from app.core import database
from app.core.exceptions import ConflictError
from app.modules.appointment.domain.entities import AppointmentStatus
from app.modules.appointment.infrastructure.models import AppointmentModel
from app.modules.appointment.infrastructure.schema_updates import apply_schema_updates
from tests.scheduling_helpers import GENERAL, MARIA_ID, book

TABLE = AppointmentModel.__table__


def _columns() -> set[str]:
    return {column["name"] for column in inspect(database.engine).get_columns(TABLE.name, schema=TABLE.schema)}


def test_an_old_appointment_table_gets_the_cancellation_reason_without_losing_data(db_session):
    saved = book(db_session, MARIA_ID, GENERAL, date(2026, 3, 11), time(9, 0))
    # Cierra la transacción que deja abierta la sesión: si no, DROP COLUMN espera su bloqueo para siempre.
    db_session.commit()
    with database.engine.begin() as connection:  # deja la tabla como la creó la versión anterior
        connection.execute(text(f'ALTER TABLE "{TABLE.schema}"."{TABLE.name}" DROP COLUMN cancellation_reason'))
    try:
        assert "cancellation_reason" not in _columns()

        apply_schema_updates(database.engine)

        assert "cancellation_reason" in _columns()
        with database.engine.connect() as connection:
            row = connection.execute(
                text(f'SELECT status, cancellation_reason FROM "{TABLE.schema}"."{TABLE.name}" WHERE appointment_id = :id'),
                {"id": saved.appointment_id},
            ).one()
        assert tuple(row) == ("AGENDADA", "")
    finally:
        apply_schema_updates(database.engine)  # nunca dejar la base de pruebas sin la columna


def test_applying_the_schema_updates_twice_changes_nothing(db_session):
    apply_schema_updates(database.engine)
    apply_schema_updates(database.engine)

    assert "cancellation_reason" in _columns()


# ---- Horario liberado por una cancelación (restricción única -> índice único parcial)

SLOT_INDEX = "uq_appointment_active_slot"
OLD_CONSTRAINT = "uq_appointment_doctor_slot"
QUALIFIED = f'"{TABLE.schema}"."{TABLE.name}"'


def _slot_rules() -> tuple[set[str], set[str]]:
    inspector = inspect(database.engine)
    constraints = {c["name"] for c in inspector.get_unique_constraints(TABLE.name, schema=TABLE.schema)}
    indexes = {i["name"] for i in inspector.get_indexes(TABLE.name, schema=TABLE.schema)}
    return constraints, indexes


def test_an_old_database_swaps_the_slot_constraint_for_the_partial_index(db_session):
    with database.engine.begin() as connection:  # deja la tabla como la creó la versión anterior
        connection.execute(text(f'DROP INDEX IF EXISTS "{TABLE.schema}"."{SLOT_INDEX}"'))
        connection.execute(
            text(f'ALTER TABLE {QUALIFIED} ADD CONSTRAINT "{OLD_CONSTRAINT}" UNIQUE ("doctor_id", "date", "start_time")')
        )
    try:
        constraints, indexes = _slot_rules()
        assert OLD_CONSTRAINT in constraints and SLOT_INDEX not in indexes

        apply_schema_updates(database.engine)

        constraints, indexes = _slot_rules()
        assert OLD_CONSTRAINT not in constraints
        assert SLOT_INDEX in indexes
    finally:
        apply_schema_updates(database.engine)


def test_a_cancelled_appointment_does_not_hold_the_slot_but_an_active_one_does(db_session):
    book(db_session, MARIA_ID, GENERAL, date(2026, 3, 11), time(9, 0), status=AppointmentStatus.CANCELADA)

    # La franja de una cita cancelada se puede volver a reservar, y volver a cancelar y reservar.
    book(db_session, MARIA_ID, GENERAL, date(2026, 3, 11), time(9, 0), status=AppointmentStatus.CANCELADA)
    book(db_session, MARIA_ID, GENERAL, date(2026, 3, 11), time(9, 0))

    # Pero con una cita activa en la franja, otra activa sigue siendo un conflicto.
    with pytest.raises(ConflictError):
        book(db_session, MARIA_ID, GENERAL, date(2026, 3, 11), time(9, 0))
