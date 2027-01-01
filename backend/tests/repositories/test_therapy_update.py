from datetime import date, datetime

import pytest
from pydantic import ValidationError
from sqlalchemy import create_engine
from sqlalchemy.exc import NoResultFound
from sqlalchemy.orm import Session

from hermadata.database.models import AnimalLog, Comune, Document, Therapy, Vet, VetDocument
from hermadata.repositories.therapy_repository import SQLTherapyRepository, TherapyCreate, TherapyUpdate


def details(**changes):
    values = dict(
        start_date=date(2020, 1, 1),
        end_date=date(2020, 1, 2),
        description="Updated notes",
        reminder_unit="week",
        reminder_value=1,
    )
    return TherapyUpdate(**(values | changes))


@pytest.fixture
def repo():
    engine = create_engine("sqlite://")
    Document.__table__.create(engine)
    Vet.__table__.create(engine)
    Comune.__table__.create(engine)
    VetDocument.__table__.create(engine)
    AnimalLog.__table__.create(engine)
    Therapy.__table__.create(engine)
    with Session(engine) as session:
        for i in (1, 2, 3):
            session.add(Document(
                id=i, storage_service="dd", key=str(i), filename="test.pdf",
                mimetype="application/pdf", is_uploaded=True,
            ))
        session.add(Therapy(
            id=1, animal_id=2, description="Original", start_date=date.today(),
            prescription_document_id=1, transport_document_id=2,
        ))
        session.commit()
        yield SQLTherapyRepository()(session)


def test_edit_and_reopen(repo):
    repo.update_therapy(2, 1, details(prescription_document_id=3))
    repo.session.expire_all()
    saved, = repo.get_by_animal(2)
    assert saved.description == "Updated notes"
    assert saved.start_date == date(2020, 1, 1)
    assert saved.end_date == date(2020, 1, 2)
    assert saved.reminder_unit == "week"
    assert saved.prescription_document_id == 3
    assert saved.transport_document_id == 2

    updated = repo.update_therapy(2, 1, details(
        end_date=None, reminder_unit=None, reminder_value=None,
        transport_document_id=None,
    ))
    assert updated.end_date is updated.reminder_value is updated.reminder_unit is None
    assert updated.transport_document_id is None
    assert repo.session.get(Document, 2) is not None


def test_reject_invalid_targets(repo):
    with pytest.raises(NoResultFound):
        repo.update_therapy(3, 1, details())
    with pytest.raises(ValueError):
        repo.update_therapy(2, 1, details(transport_document_id=999))
    assert repo.session.get(Therapy, 1).description == "Original"
    repo.session.get(Therapy, 1).deleted_at = datetime.now()
    with pytest.raises(NoResultFound):
        repo.update_therapy(2, 1, details())


@pytest.mark.parametrize("changes", [
    {"end_date": date(2019, 12, 31)},
    {"reminder_value": 0},
    {"reminder_unit": None},
    {"description": "     "},
])
def test_invalid_details(changes):
    with pytest.raises(ValidationError):
        details(**changes)


def test_optional_vet(repo):
    repo.session.add(Vet(id=5, business_name="Clinica Verde", fiscal_code="123"))
    created = repo.create(2, TherapyCreate(
        start_date=date.today(), description="New therapy", vet_id=5,
    ))
    assert created.vet.business_name == "Clinica Verde"
    repo.session.expire_all()
    assert repo.update_therapy(2, created.id, details()).vet.id == 5
    assert repo.update_therapy(2, created.id, details(vet_id=None)).vet is None
    assert repo.update_therapy(2, 1, details(vet_id=5)).vet.id == 5
    with pytest.raises(ValueError):
        repo.update_therapy(2, 1, details(vet_id=999))
    assert repo.create(2, TherapyCreate(
        start_date=date.today(), description="No link",
    )).vet is None


def test_vet_autocomplete(repo):
    from hermadata.repositories.vet_repository import SearchVetQuery, SQLVetRepository

    repo.session.add_all([
        Vet(id=1, name="Anna", surname="Rossi", business_name="Clinica Verde", fiscal_code="123"),
        Vet(id=2, business_name="Clinica Blu", fiscal_code="456"),
    ])
    vets = SQLVetRepository()(repo.session)
    for term in ("rossi anna", "VERDE", "123"):
        assert [v.id for v in vets.search(SearchVetQuery(q=term)).items] == [1]
    result = vets.search(SearchVetQuery(q="clinica", to_index=1))
    assert result.total == 2
    assert len(result.items) == 1
