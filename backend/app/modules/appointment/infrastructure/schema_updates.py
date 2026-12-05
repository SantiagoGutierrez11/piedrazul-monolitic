"""
Cambios de esquema del módulo de citas sobre bases ya creadas.

La aplicación crea las tablas que faltan al arrancar (`create_all`), pero nunca altera las que ya
existen. Cada cambio posterior se aplica aquí, de forma idempotente, para que una base de datos
anterior se ponga al día sin perder datos.
"""
from sqlalchemy import inspect, text
from sqlalchemy.engine import Engine

from app.modules.appointment.infrastructure.models import (
    ACTIVE_SLOT_FILTER,
    ACTIVE_SLOT_INDEX,
    AppointmentModel,
)

OLD_SLOT_CONSTRAINT = "uq_appointment_doctor_slot"


def _qualified_name(table) -> str:
    return f'"{table.schema}"."{table.name}"' if table.schema else f'"{table.name}"'


def add_cancellation_reason_column(engine: Engine) -> None:
    """Agrega `cancellation_reason` a las citas creadas antes de que se pidiera la justificación."""
    table = AppointmentModel.__table__
    existing = {column["name"] for column in inspect(engine).get_columns(table.name, schema=table.schema)}
    if "cancellation_reason" in existing:
        return
    with engine.begin() as connection:
        connection.execute(
            text(f"ALTER TABLE {_qualified_name(table)} ADD COLUMN cancellation_reason VARCHAR(255) NOT NULL DEFAULT ''")
        )


def free_slot_of_cancelled_appointments(engine: Engine) -> None:
    """
    Cambia la restricción única de horario (profesional, fecha, hora) por un índice único parcial.

    La restricción anterior no miraba el estado: una cita cancelada seguía ocupando el horario y
    nadie más podía reservarlo. El índice nuevo solo cuenta las citas no canceladas. Es menos
    estricto que la restricción, así que ninguna fila existente lo incumple.
    """
    if engine.dialect.name == "sqlite":  # solo pruebas: allí `create_all` ya crea el índice nuevo
        return
    table = AppointmentModel.__table__
    inspector = inspect(engine)
    old_constraints = {c["name"] for c in inspector.get_unique_constraints(table.name, schema=table.schema)}
    with engine.begin() as connection:
        if OLD_SLOT_CONSTRAINT in old_constraints:
            connection.execute(text(f'ALTER TABLE {_qualified_name(table)} DROP CONSTRAINT "{OLD_SLOT_CONSTRAINT}"'))
        connection.execute(
            text(
                f'CREATE UNIQUE INDEX IF NOT EXISTS "{ACTIVE_SLOT_INDEX}" ON {_qualified_name(table)} '
                f'("doctor_id", "date", "start_time") WHERE {ACTIVE_SLOT_FILTER}'
            )
        )


def apply_schema_updates(engine: Engine) -> None:
    add_cancellation_reason_column(engine)
    free_slot_of_cancelled_appointments(engine)
