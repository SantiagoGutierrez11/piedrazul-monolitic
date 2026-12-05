"""
Una base de datos creada antes de pedir la justificación de la cancelación no tiene la columna
`cancellation_reason`. Al arrancar, la aplicación la agrega sin perder las citas que ya había.
"""
from datetime import date, time

from sqlalchemy import inspect, text

from app.core import database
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
