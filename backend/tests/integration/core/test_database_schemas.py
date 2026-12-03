"""Integración con PostgreSQL: cada módulo es dueño de sus tablas en su propio schema."""
from sqlalchemy import inspect

from app.core.database import engine


def test_each_module_owns_its_tables_in_its_own_schema():
    inspector = inspect(engine)

    tables = {schema: set(inspector.get_table_names(schema=schema)) for schema in inspector.get_schema_names()}

    assert {"appointment", "patient_authorization"} <= tables["appointment"]
    assert "patient" in tables["patient"]
    assert "doctor" in tables["medical_staff"]
    assert {"doctor_schedule", "system_parameter"} <= tables["configuration"]
    # Ninguna tabla de negocio cae en el schema por defecto: ningún módulo invade el de otro.
    assert not {"appointment", "patient", "doctor"} & tables["public"]
