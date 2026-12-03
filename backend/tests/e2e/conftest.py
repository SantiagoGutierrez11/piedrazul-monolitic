"""
Fixtures de las pruebas de extremo a extremo (sistema y aceptación).

No usan dobles de ninguna clase: hablan por HTTP con el stack real de Docker (frontend, backend,
PostgreSQL y Keycloak), inician sesión con Keycloak y viajan con JWT reales. Se saltan solas si el
stack no está levantado o si no tiene los datos de ejemplo:

    docker compose up -d
    docker compose exec backend python -m app.seed
    docker compose run --rm tests tests/e2e

Desde Windows, sin el servicio `tests`, las direcciones por defecto apuntan a localhost.
"""
import os
from dataclasses import dataclass

import httpx
import pytest

API_URL = os.getenv("E2E_API_URL", "http://localhost:8000/api/v1").rstrip("/")
KEYCLOAK_URL = os.getenv("E2E_KEYCLOAK_URL", "http://localhost:8080").rstrip("/")
FRONTEND_URL = os.getenv("E2E_FRONTEND_URL", "http://localhost:4200").rstrip("/")

# Usuarios de prueba importados desde keycloak/realm-piedrazul.json (solo para desarrollo).
USERS = {
    "administrador": ("admin@piedrazul.com", "admin123"),
    "agendador": ("agendador@piedrazul.com", "agendador123"),
    "medico": ("medico@piedrazul.com", "medico123"),
    "paciente": ("paciente@piedrazul.com", "paciente123"),
}

MARIA_DOCUMENT = "1061234567"  # paciente@piedrazul.com en los datos de ejemplo (app/seed.py)


@dataclass(frozen=True)
class Session:
    """Una persona con sesión iniciada en Keycloak."""

    role: str
    token: str
    headers: dict


@pytest.fixture(scope="session")
def api() -> httpx.Client:
    with httpx.Client(base_url=API_URL, timeout=20) as client:
        yield client


@pytest.fixture(scope="session", autouse=True)
def _stack_is_up(api):
    health = API_URL.split("/api/v1")[0] + "/health"
    try:
        httpx.get(health, timeout=5).raise_for_status()
        httpx.get(f"{KEYCLOAK_URL}/realms/piedrazul/.well-known/openid-configuration", timeout=5).raise_for_status()
    except httpx.HTTPError:
        pytest.skip("El stack no está levantado: ejecuta `docker compose up -d` (backend y Keycloak).")


@pytest.fixture(scope="session")
def login(api):
    """Inicia sesión una sola vez por rol (el token dura 30 minutos) y reutiliza la sesión."""
    sessions: dict[str, Session] = {}

    def _login(role: str) -> Session:
        if role not in sessions:
            email, password = USERS[role]
            response = api.post("/auth/login", json={"email": email, "password": password})
            assert response.status_code == 200, f"No se pudo iniciar sesión como {role}: {response.text}"
            token = response.json()["accessToken"]
            sessions[role] = Session(role, token, {"Authorization": f"Bearer {token}"})
        return sessions[role]

    return _login


@pytest.fixture(scope="session", autouse=True)
def _demo_data_is_loaded(api, _stack_is_up, login):
    found = api.get("/patients/search", params={"document": MARIA_DOCUMENT[:6]}, headers=login("agendador").headers)
    if MARIA_DOCUMENT not in [patient["documentNumber"] for patient in found.json()]:
        pytest.skip("Faltan los datos de ejemplo: ejecuta `docker compose exec backend python -m app.seed`.")
