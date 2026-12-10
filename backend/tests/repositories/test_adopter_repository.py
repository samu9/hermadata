from datetime import date
from uuid import uuid4

from sqlalchemy import select
from sqlalchemy.orm import Session

from hermadata.constants import AnimalEvent, ExitType
from hermadata.database.models import (
    AnimalDocument,
    AnimalEntry,
    AnimalLog,
    Document,
    DocumentKind,
)
from hermadata.repositories.adopter_repository import (
    AdopterActivityKind,
    AdopterSearchQuery,
    AdoptionStatus,
    IDDocumentType,
    NewAdopter,
    SQLAdopterRepository,
)
from hermadata.repositories.animal.animal_repository import (
    SQLAnimalRepository,
)
from hermadata.repositories.animal.models import (
    AnimalExit,
    CompleteEntryModel,
)


def test_save_and_search(adopter_repository: SQLAdopterRepository):
    adopter_repository.create(
        NewAdopter(
            name="Mario",
            surname="Bianchi",
            birth_city_code="H501",
            residence_city_code="H501",
            birth_date=date(1990, 1, 2),
            phone="123456",
            fiscal_code="AAAAAA12Z12Z123A",
            document_number="AA12345AA",
            document_type=IDDocumentType.driving_licence,
        )
    )

    result = adopter_repository.search(
        AdopterSearchQuery(fiscal_code="AAAAAA12Z12Z123A")
    )

    assert result.total == 1


def _adopter(name: str, surname: str, fiscal_code: str, phone="3331234567"):
    return NewAdopter(
        name=name,
        surname=surname,
        birth_city_code="H501",
        residence_city_code="H501",
        birth_date=date(1980, 1, 1),
        phone=phone,
        fiscal_code=fiscal_code,
        document_number="AA12345AA",
        document_type=IDDocumentType.identity_card,
    )


def _adopt(animal_repository, make_animal, complete_animal_data, adopter_id):
    animal_id = make_animal()
    complete_animal_data(animal_id)
    animal_repository.complete_entry(
        animal_id, CompleteEntryModel(entry_date=date(2024, 1, 1))
    )
    animal_repository.exit(
        animal_id,
        AnimalExit(
            exit_date=date(2024, 1, 2),
            exit_type=ExitType.temporary_adoption,
            adopter_id=adopter_id,
            location_address="Via Test 1",
            location_city_code="H501",
        ),
    )
    return animal_id


def test_free_text_search(adopter_repository: SQLAdopterRepository):
    tag = uuid4().hex[:8].upper()
    adopter_repository.create(_adopter(f"Q{tag}", f"S{tag}", f"FC{tag}"))

    # tokens match different fields, in any order, case-insensitive
    for q in (f"s{tag} q{tag}", f"Q{tag}", f"fc{tag[:4]}", f"S{tag} 333"):
        result = adopter_repository.search(AdopterSearchQuery(q=q))
        assert result.total == 1, q
        assert result.items[0].name == f"Q{tag}"
        assert result.items[0].city

    result = adopter_repository.search(AdopterSearchQuery(q=f"Q{tag} nope"))
    assert result.total == 0


def test_search_sort_and_counts(
    adopter_repository: SQLAdopterRepository,
    animal_repository: SQLAnimalRepository,
    make_animal,
    complete_animal_data,
):
    tag = uuid4().hex[:8].upper()
    first = adopter_repository.create(_adopter(f"A{tag}", "ZZ", f"X{tag}"))
    second = adopter_repository.create(_adopter(f"B{tag}", "AA", f"Y{tag}"))
    _adopt(animal_repository, make_animal, complete_animal_data, second.id)

    by_surname = adopter_repository.search(
        AdopterSearchQuery(q=tag, sort_field="surname", sort_order=1)
    )
    assert [i.id for i in by_surname.items] == [second.id, first.id]
    assert by_surname.items[0].adoptions_count == 1
    assert by_surname.items[0].active_adoptions_count == 1
    assert by_surname.items[1].adoptions_count == 0

    # newest first by default
    default = adopter_repository.search(AdopterSearchQuery(q=tag))
    assert [i.id for i in default.items] == [second.id, first.id]

    active = adopter_repository.search(
        AdopterSearchQuery(q=tag, with_active_adoptions=True)
    )
    assert [i.id for i in active.items] == [second.id]
    assert active.total == 1

    not_filtered = adopter_repository.search(
        AdopterSearchQuery(q=tag, with_active_adoptions=False)
    )
    assert not_filtered.total == 2


def test_profile_adoptions_documents_activity(
    db_session: Session,
    adopter_repository: SQLAdopterRepository,
    animal_repository: SQLAnimalRepository,
    make_animal,
    complete_animal_data,
):
    tag = uuid4().hex[:8].upper()
    adopter = adopter_repository.create(_adopter(f"P{tag}", "R", f"P{tag}"))
    animal_id = _adopt(
        animal_repository, make_animal, complete_animal_data, adopter.id
    )

    entry_id = db_session.execute(
        select(AnimalEntry.id).where(
            AnimalEntry.animal_id == animal_id, AnimalEntry.current.is_(True)
        )
    ).scalar_one()
    kind_id = db_session.execute(
        select(DocumentKind.id).where(DocumentKind.code == "AD")
    ).scalar_one()
    document = Document(
        storage_service="d",
        key=uuid4().hex,
        filename="adozione.pdf",
        mimetype="application/pdf",
        is_uploaded=False,
    )
    db_session.add(document)
    db_session.flush()
    db_session.add(
        AnimalDocument(
            animal_id=animal_id,
            document_id=document.id,
            document_kind_id=kind_id,
            animal_entry_id=entry_id,
            title="Adozione",
        )
    )
    db_session.flush()

    profile = adopter_repository.get_profile(adopter.id)
    assert profile.residence_city_name
    assert profile.birth_city_name
    assert profile.adoptions_count == 1
    assert profile.active_adoptions_count == 1

    adoptions = adopter_repository.get_adoptions(adopter.id)
    assert len(adoptions) == 1
    assert adoptions[0].animal_id == animal_id
    assert adoptions[0].status == AdoptionStatus.active
    assert adoptions[0].exit_type == ExitType.temporary_adoption.value
    assert adoptions[0].location_address == "VIA TEST 1"

    documents = adopter_repository.get_documents(adopter.id)
    assert [d.document_id for d in documents] == [document.id]
    assert documents[0].document_kind_code == "AD"

    # the temporary adoption is undone: the animal comes back
    animal_repository.undo_temporary_adoption(animal_id)

    adoptions = adopter_repository.get_adoptions(adopter.id)
    assert adoptions[0].status == AdoptionStatus.returned
    assert (
        adopter_repository.get_profile(adopter.id).active_adoptions_count == 0
    )

    activity = adopter_repository.get_activity(adopter.id)
    codes = [a.event_code for a in activity]
    assert activity[-1].kind == AdopterActivityKind.adopter_created
    assert codes.count(AnimalEvent.exit_.value) == 1
    assert AnimalEvent.temp_adoption_undone.value in codes
    assert codes.count(AnimalEvent.new_entry.value) == 1
    assert all(
        a.animal_id == animal_id
        for a in activity
        if a.kind == AdopterActivityKind.animal_event
    )


def test_update_sets_updated_at(adopter_repository: SQLAdopterRepository):
    tag = uuid4().hex[:8].upper()
    adopter = adopter_repository.create(_adopter(f"U{tag}", "R", f"U{tag}"))
    assert adopter_repository.get_profile(adopter.id).updated_at is None

    adopter_repository.update(adopter.id, _adopter(f"U{tag}", "X", f"U{tag}"))

    assert adopter_repository.get_profile(adopter.id).updated_at is not None
    kinds = [a.kind for a in adopter_repository.get_activity(adopter.id)]
    assert AdopterActivityKind.adopter_updated in kinds


def test_activity_rerendered_documents_of_the_adoption_only(
    db_session: Session,
    adopter_repository: SQLAdopterRepository,
    animal_repository: SQLAnimalRepository,
    make_animal,
    complete_animal_data,
):
    tag = uuid4().hex[:8].upper()
    adopter = adopter_repository.create(_adopter(f"D{tag}", "R", f"D{tag}"))
    animal_id = _adopt(
        animal_repository, make_animal, complete_animal_data, adopter.id
    )
    entry_id = adopter_repository.get_adoptions(adopter.id)[0].animal_entry_id

    for logged_entry_id in (entry_id, entry_id + 1000000):
        db_session.add(
            AnimalLog(
                animal_id=animal_id,
                event=AnimalEvent.document_rerendered.value,
                data={"animal_entry_id": logged_entry_id},
            )
        )
    db_session.flush()

    rerendered = [
        a
        for a in adopter_repository.get_activity(adopter.id)
        if a.event_code == AnimalEvent.document_rerendered.value
    ]
    assert [a.data["animal_entry_id"] for a in rerendered] == [entry_id]
