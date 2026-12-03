"""
Fixtures de integración: PostgreSQL real, con los schemas por módulo y las restricciones únicas
de verdad (SQLite no tiene schemas, así que no puede probarlas).

La app decide al importarse si usa schemas según `DATABASE_URL`, así que estas pruebas solo corren
cuando esa variable apunta a PostgreSQL. Se pueden ejecutar junto con las demás (las de componente
usan SQLite en memoria con schemas simulados, ver `tests/conftest.py`):

    docker compose run --rm -e DATABASE_URL=postgresql+psycopg2://postgres:postgres@db:5432/piedrazul_test \
        tests tests/integration

En VS Code la variable se carga con `python.envFile` desde `backend/tests/test.env`. Sin ella
(SQLite) o con PostgreSQL apagado, las pruebas se saltan. Por seguridad solo corren en una base cuyo
nombre termina en `_test`: al terminar cada prueba se vacían todas las tablas.
"""
import pytest
from sqlalchemy import create_engine, text
from sqlalchemy.exc import OperationalError

from app.core import database
from app.core.database import SUPPORTS_SCHEMAS, Base, init_db


@pytest.fixture(scope="session", autouse=True)
def _postgres_test_database():
    if not SUPPORTS_SCHEMAS:
        pytest.skip("Las pruebas de integración necesitan PostgreSQL: define DATABASE_URL (base *_test).")
    url = database.engine.url
    if not (url.database or "").endswith("_test"):
        pytest.fail(
            f"Por seguridad estas pruebas vacían las tablas y solo corren en una base *_test, no en '{url.database}'."
        )

    # La base de pruebas se crea sola la primera vez, conectándose a la base de mantenimiento.
    admin = create_engine(url.set(database="postgres"), isolation_level="AUTOCOMMIT")
    try:
        with admin.connect() as connection:
            exists = connection.scalar(text("SELECT 1 FROM pg_database WHERE datname = :name"), {"name": url.database})
            if not exists:
                connection.execute(text(f'CREATE DATABASE "{url.database}"'))
    except OperationalError:
        pytest.skip("PostgreSQL no responde: enciéndelo con `docker compose up -d db`.")
    finally:
        admin.dispose()

    init_db()


def _truncate_all() -> None:
    tables = ", ".join(
        f'"{table.schema}"."{table.name}"' if table.schema else f'"{table.name}"'
        for table in Base.metadata.sorted_tables
    )
    with database.engine.begin() as connection:
        connection.execute(text(f"TRUNCATE {tables} RESTART IDENTITY CASCADE"))


@pytest.fixture()
def db_session():
    """Sesión sobre PostgreSQL; reemplaza a la de SQLite en memoria del conftest raíz."""
    session = database.SessionLocal()
    try:
        yield session
    finally:
        session.rollback()
        session.close()
        _truncate_all()
