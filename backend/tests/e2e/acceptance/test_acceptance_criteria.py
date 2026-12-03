"""
Pruebas de aceptación: los criterios de aceptación de las historias de usuario, tal como los
escribió el equipo (Dado/Cuando/Entonces), ejecutados contra el stack real.

    E7-HU1  docs/historias-de-usuario/E7-HU1-historial-por-cedula.md
    E5-HU4  exportación de la agenda a CSV
"""
import csv
import io

from tests.e2e.conftest import MARIA_DOCUMENT


def _history_of(api, headers, document: str) -> tuple[dict, list[dict]]:
    patient = api.get("/patients/search", params={"document": document}, headers=headers).json()[0]
    history = api.get(f"/appointments/patient/{patient['patientId']}/history", headers=headers)
    assert history.status_code == 200
    return patient, history.json()


def test_e7_hu1_escenario_1_search_an_existing_id_number_and_see_the_complete_history(api, login):
    # Dado que soy agendador y María García López (CC 1061234567) tiene citas registradas
    scheduler = login("agendador")

    # Cuando escribo 106123 en el campo de cédula y elijo a María en la lista de sugerencias
    suggestions = api.get("/patients/search", params={"document": "106123"}, headers=scheduler.headers).json()
    maria, history = _history_of(api, scheduler.headers, MARIA_DOCUMENT)

    # Entonces veo su nombre, su cédula y su teléfono
    assert "María García López" in [patient["fullName"] for patient in suggestions]
    assert (maria["fullName"], maria["documentType"], maria["documentNumber"]) == ("María García López", "CC", MARIA_DOCUMENT)
    assert maria["phone"]
    # Y veo todas sus citas (incluidas las canceladas), de la más reciente a la más antigua
    assert {"ATENDIDA", "CANCELADA"} <= {item["status"] for item in history}
    ordered = [(item["date"], item["startTime"]) for item in history]
    assert ordered == sorted(ordered, reverse=True)
    for column in ("date", "startTime", "doctorName", "serviceType", "status"):
        assert all(item[column] for item in history)


def test_e5_hu4_export_the_agenda_of_a_professional_to_csv(api, login):
    # Dado que soy agendador y la Dra. Laura Muñoz tiene una cita atendida en una fecha
    scheduler, doctor = login("agendador"), login("medico")
    _, history = _history_of(api, scheduler.headers, MARIA_DOCUMENT)
    attended = next(item for item in history if item["status"] == "ATENDIDA")
    url = f"/appointments/doctor/{attended['doctorId']}/date/{attended['date']}/export"

    # Cuando exporto su agenda de esa fecha
    response = api.get(url, headers=scheduler.headers)

    # Entonces descargo un archivo CSV para Excel con las citas del día, sin las canceladas
    assert response.status_code == 200
    assert response.headers["content-type"] == "text/csv; charset=utf-8"
    assert response.headers["content-disposition"].startswith('attachment; filename="citas_')
    assert response.content.startswith(b"\xef\xbb\xbf")  # UTF-8 con BOM: Excel respeta las tildes
    rows = list(csv.reader(io.StringIO(response.content.decode("utf-8-sig")), delimiter=";"))
    assert rows[0] == ["Hora", "Paciente", "Documento", "Teléfono", "Servicio", "Estado"]
    assert "María García López" in [row[1] for row in rows[1:]]
    assert "Cancelada" not in [row[5] for row in rows[1:]]
    # Y un médico solo puede exportar su propia agenda
    other_doctor = 2 if attended["doctorId"] != 2 else 3
    forbidden = api.get(f"/appointments/doctor/{other_doctor}/date/{attended['date']}/export", headers=doctor.headers)
    assert forbidden.status_code == 403


def test_e7_hu1_escenario_5_a_patient_cannot_consult_the_history_of_another_patient(api, login):
    # Dado que inicié sesión como paciente
    patient, scheduler = login("paciente"), login("agendador")
    carlos = api.get("/patients/search", params={"document": "1061234890"}, headers=scheduler.headers).json()[0]

    # Cuando intento consultar el historial de otro paciente o buscar pacientes por cédula
    history = api.get(f"/appointments/patient/{carlos['patientId']}/history", headers=patient.headers)
    search = api.get("/patients/search", params={"document": "106123"}, headers=patient.headers)

    # Entonces la API responde 403 y no entrega ningún dato
    assert (history.status_code, search.status_code) == (403, 403)
    assert history.json() == {"message": "No tienes permiso para realizar esta operación"}
