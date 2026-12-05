"""
Pruebas de sistema: el stack completo corriendo (frontend, backend, PostgreSQL y Keycloak), sin dobles.

Comprueban que las piezas están conectadas entre sí, que Keycloak emite JWT que el backend acepta y
que un trámite completo atraviesa todos los módulos y todos los roles.
"""
from datetime import date, timedelta

import httpx
import pytest
from jose import jwt

from tests.e2e.conftest import FRONTEND_URL, KEYCLOAK_URL, MARIA_DOCUMENT, USERS

REALM = f"{KEYCLOAK_URL}/realms/piedrazul"


def _signing_keys() -> list[dict]:
    keys = httpx.get(f"{REALM}/protocol/openid-connect/certs", timeout=10).json()["keys"]
    return [key for key in keys if key.get("use") == "sig"]


def test_every_service_of_the_stack_is_up_and_wired(api):
    frontend = httpx.get(FRONTEND_URL, timeout=10)
    discovery = httpx.get(f"{REALM}/.well-known/openid-configuration", timeout=10).json()

    assert frontend.status_code == 200 and "<app-root" in frontend.text
    assert api.get("/auth/me").status_code == 401  # el backend responde y exige autenticación
    assert discovery["issuer"].endswith("/realms/piedrazul")
    assert any(key["alg"] == "RS256" for key in _signing_keys())


def test_keycloak_signs_the_jwt_of_every_role_and_the_backend_accepts_it(api, login):
    keys = {key["kid"]: key for key in _signing_keys()}

    for role, (email, password) in USERS.items():
        session = login(role)
        header = jwt.get_unverified_header(session.token)
        # La firma se verifica aquí con la llave pública real de Keycloak, igual que lo hace el backend.
        claims = jwt.decode(
            session.token,
            keys[header["kid"]],
            algorithms=["RS256"],
            audience="piedrazul-backend",
            options={"verify_iss": False},  # el emisor usa el nombre interno de Docker (keycloak:8080)
        )
        me = api.get("/auth/me", headers=session.headers).json()

        assert role in claims["realm_access"]["roles"]
        assert claims["exp"] - claims["iat"] == 1800
        assert (me["email"], role in me["roles"]) == (email, True)

    bad = api.post("/auth/login", json={"email": USERS["agendador"][0], "password": "incorrecta"})
    assert bad.status_code == 401


def test_the_jwt_protects_the_api_and_the_role_decides_what_is_allowed(api, login):
    scheduler, patient = login("agendador"), login("paciente")
    tampered = {"Authorization": f"Bearer {scheduler.token[:-4]}AAAA"}

    assert api.get("/appointments/upcoming").status_code == 401
    assert api.get("/appointments/upcoming", headers=tampered).status_code == 401
    assert api.get("/appointments/upcoming", headers=patient.headers).status_code == 403
    assert api.get("/patients/search", params={"document": "106"}, headers=patient.headers).status_code == 403
    assert api.get("/appointments/upcoming", headers=scheduler.headers).status_code == 200


def test_a_booking_travels_through_every_module_and_role_of_the_system(api, login):
    """Paciente agenda → agendador y médico la ven → paciente la cancela, con Keycloak y PostgreSQL reales."""
    patient, scheduler, doctor = login("paciente"), login("agendador"), login("medico")
    options = api.get("/appointments/me/options", headers=patient.headers).json()
    if options["activeAppointment"]:
        pytest.skip("La paciente de prueba ya tiene una cita activa; cancélala para recorrer el agendamiento.")

    booked = _book_first_free_slot(api, patient.headers, options["lastBookableDate"])
    appointment_id = booked["appointmentId"]
    try:
        on_day = api.get(f"/appointments/doctor/{booked['doctorId']}/date/{booked['date']}", headers=scheduler.headers)
        upcoming = api.get("/appointments/upcoming", params={"weeks": 8}, headers=doctor.headers).json()
        maria = api.get("/patients/search", params={"document": MARIA_DOCUMENT}, headers=scheduler.headers).json()[0]

        listed = [item for item in on_day.json() if item["appointmentId"] == appointment_id]
        in_report = [
            item["appointmentId"] for week in upcoming["weeks"] for item in week["appointments"]
        ]
        assert listed and listed[0]["patientName"] == "María García López"  # el agendador la ve
        assert appointment_id in in_report  # y el médico la ve en sus próximas citas
        assert maria["patientId"] == booked["patientId"]
    finally:
        cancelled = api.patch(
            f"/appointments/me/{appointment_id}/cancel",
            json={"reason": "Prueba de sistema: libero el horario"},
            headers=patient.headers,
        )

    assert cancelled.status_code == 200 and cancelled.json()["status"] == "CANCELADA"
    assert cancelled.json()["cancellationReason"] == "Prueba de sistema: libero el horario"
    history = api.get(f"/appointments/patient/{booked['patientId']}/history", headers=scheduler.headers).json()
    assert [item["status"] for item in history if item["appointmentId"] == appointment_id] == ["CANCELADA"]


def _book_first_free_slot(api: httpx.Client, headers: dict, last_bookable: str, doctor_id: int = 1) -> dict:
    """
    Reserva el primer horario libre de la Dra. Laura Muñoz desde dentro de tres días: el paciente solo
    puede cancelar con dos días de anticipación y la prueba cancela la cita al terminar. Un 409 se salta
    al siguiente: el horario lo tomó otra persona o es el de una cita cancelada (ver el xfail de
    component/appointment/test_rebook_cancelled_slot.py: la base lo sigue ocupando).
    """
    day, last = date.today() + timedelta(days=3), date.fromisoformat(last_bookable)
    while day <= last:
        slots = api.get(
            "/medical/availability", params={"doctor_id": doctor_id, "date": day.isoformat()}, headers=headers
        ).json()
        for slot in (s for s in slots.get("slots", []) if s["available"]):
            body = {"doctorId": doctor_id, "serviceType": "CONSULTA_GENERAL", "date": day.isoformat(), "startTime": slot["time"]}
            response = api.post("/appointments/autonomous", json=body, headers=headers)
            if response.status_code == 201:
                return response.json()
            assert response.status_code == 409, response.text
        day += timedelta(days=1)
    raise AssertionError("No hay ningún horario libre dentro de la ventana de agendamiento.")
