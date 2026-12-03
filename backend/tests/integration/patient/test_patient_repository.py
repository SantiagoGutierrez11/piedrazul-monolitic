"""Integración con PostgreSQL: el repositorio de pacientes (búsqueda por cédula y restricciones únicas)."""
import pytest

from app.core.exceptions import ConflictError
from app.modules.patient.domain.entities import DocumentType, Patient
from app.modules.patient.infrastructure.repository import PatientRepository


def _patient(patient_id: int, document: str) -> Patient:
    return Patient(
        patient_id=patient_id,
        first_name="Paciente",
        last_name=str(patient_id),
        phone="3000000000",
        document_type=DocumentType.CC,
        document_number=document,
    )


def test_prefix_search_puts_the_exact_match_first_and_honours_the_limit(db_session):
    repository = PatientRepository(db_session)
    for patient_id, document in [(1, "1061234567"), (2, "1061"), (3, "10612345"), (4, "2000000")]:
        repository.save(_patient(patient_id, document))

    found = repository.find_by_document_prefix("1061", limit=2)

    assert [patient.document_number for patient in found] == ["1061", "10612345"]


def test_wildcards_in_the_prefix_are_taken_literally(db_session):
    repository = PatientRepository(db_session)
    repository.save(_patient(1, "1061234567"))

    assert repository.find_by_document_prefix("1%", limit=8) == []
    assert repository.find_by_document_prefix("_061", limit=8) == []


def test_the_database_rejects_two_patients_with_the_same_document(db_session):
    repository = PatientRepository(db_session)
    repository.save(_patient(1, "1061234567"))

    with pytest.raises(ConflictError) as error:
        repository.save(_patient(2, "1061234567"))

    assert error.value.message == "Ya existe un paciente registrado con ese correo o documento"
