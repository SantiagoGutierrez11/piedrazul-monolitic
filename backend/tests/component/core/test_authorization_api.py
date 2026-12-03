"""Pruebas de componente: control de acceso por rol en las rutas protegidas (JWT firmado, BD en memoria)."""
from app.core.security import Role

WINDOW_URL = "/api/v1/configuration/global/appointment-window"


def _bearer(token: str) -> dict:
    return {"Authorization": f"Bearer {token}"}


# ---------------------------------------------------------------- Rutas protegidas


def test_request_without_token_is_rejected(real_tokens, client):
    response = client.get("/api/v1/medical/doctors")

    assert response.status_code == 401
    assert response.headers["www-authenticate"] == "Bearer"


def test_role_without_permission_is_forbidden(real_tokens, client):
    token = real_tokens.token(roles=["agendador"])

    response = client.put(WINDOW_URL, json={"weeks": 6}, headers=_bearer(token))

    assert response.status_code == 403
    assert response.json() == {"message": "No tienes permiso para realizar esta operación"}


def test_administrator_can_update_configuration(real_tokens, client):
    token = real_tokens.token(roles=["administrador"])

    response = client.put(WINDOW_URL, json={"weeks": 6}, headers=_bearer(token))

    assert response.status_code == 200
    assert response.json() == {"weeks": 6}


def test_any_authenticated_role_can_read_configuration(client, login_as):
    login_as(Role.PACIENTE)

    assert client.get("/api/v1/configuration/global").status_code == 200


def test_patient_cannot_list_a_doctor_agenda(client, login_as):
    login_as(Role.PACIENTE)

    assert client.get("/api/v1/appointments/doctor/1/date/2026-03-10").status_code == 403
