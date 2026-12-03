"""Pruebas unitarias del caso de uso de búsqueda de pacientes por cédula, con un repositorio doble (E7-HU1)."""
import pytest

from app.core.exceptions import ValidationError
from app.core.security import Role
from app.modules.patient.application.document_search import (
    MAX_SUGGESTIONS,
    SEARCH_ROLES,
    SearchPatientsByDocument,
)
from app.modules.patient.domain.entities import Patient


class FakeRepository:
    def __init__(self, patients=()):
        self._patients = list(patients)
        self.calls = []

    def find_by_document_prefix(self, prefix, limit):
        self.calls.append((prefix, limit))
        return self._patients


def _patient(document: str) -> Patient:
    return Patient(patient_id=1, first_name="María", last_name="García", phone="3000000000", document_number=document)


def test_it_asks_the_repository_with_the_typed_prefix_and_the_suggestion_limit():
    repository = FakeRepository([_patient("1061234567")])

    result = SearchPatientsByDocument(repository).execute(" 106123 ")

    assert repository.calls == [("106123", MAX_SUGGESTIONS)]
    assert [patient.document_number for patient in result] == ["1061234567"]


def test_with_fewer_than_three_digits_it_does_not_even_query():
    repository = FakeRepository([_patient("1061234567")])

    assert SearchPatientsByDocument(repository).execute("10") == []
    assert repository.calls == []


@pytest.mark.parametrize("text", ["1.061.234", "10612a", "106 123", ""])
def test_an_invalid_id_number_is_rejected_without_querying(text):
    repository = FakeRepository()

    with pytest.raises(ValidationError):
        SearchPatientsByDocument(repository).execute(text)

    assert repository.calls == []


def test_only_staff_roles_can_search_patients():
    assert set(SEARCH_ROLES) == {Role.MEDICO, Role.AGENDADOR, Role.ADMINISTRADOR}
