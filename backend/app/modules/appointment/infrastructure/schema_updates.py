"""
Cambios de esquema del módulo de citas sobre bases ya creadas.

La aplicación crea las tablas que faltan al arrancar (`create_all`), pero nunca altera las que ya
existen. Cada cambio posterior se aplica aquí, de forma idempotente, para que una base de datos
anterior se ponga al día sin perder datos.
"""
from sqlalchemy import inspect, text
from sqlalchemy.engine import Engine

from app.modules.appointment.infrastructure.models import AppointmentModel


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


def apply_schema_updates(engine: Engine) -> None:
    add_cancellation_reason_column(engine)
