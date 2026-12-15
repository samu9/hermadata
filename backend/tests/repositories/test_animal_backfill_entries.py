"""Back-filling past stays on an animal that already has a later one.

Operators add an animal's older stays (entry + exit) after its latest one
was recorded. Those must not become the current stay, nor mark the
latest stay's adoption as returned.
"""

from datetime import date

import pytest
from sqlalchemy import select
from sqlalchemy.orm import Session

from hermadata.constants import EntryType, ExitType
from hermadata.database.models import Adoption, Animal, AnimalEntry
from hermadata.repositories.animal.animal_repository import (
    EntryOverlapException,
    ExitOverlapException,
    SQLAnimalRepository,
)
from hermadata.repositories.animal.models import (
    AnimalExit,
    CompleteEntryModel,
    NewAnimalModel,
    NewEntryModel,
)


@pytest.fixture
def adopted_dog(
    db_session: Session,
    animal_repository: SQLAnimalRepository,
    complete_animal_data,
    make_adopter,
) -> tuple[int, int]:
    """A dog in for 2024-11-11 → 2024-11-12, adopted. Returns
    (animal_id, adopter_id)."""
    code = animal_repository.new_animal(
        NewAnimalModel(
            race_id="C",
            rescue_city_code="H501",
            entry_type=EntryType.rescue,
            structure_id=1,
        )
    )
    animal_id = db_session.execute(
        select(Animal.id).where(Animal.code == code)
    ).scalar_one()
    animal_repository.complete_entry(
        animal_id, CompleteEntryModel(entry_date=date(2024, 11, 11))
    )
    complete_animal_data(animal_id)
    adopter_id = make_adopter()
    animal_repository.exit(
        animal_id,
        AnimalExit(
            exit_date=date(2024, 11, 12),
            exit_type=ExitType.adoption,
            adopter_id=adopter_id,
        ),
    )
    return animal_id, adopter_id


def _entries(db_session: Session, animal_id: int) -> list[AnimalEntry]:
    return (
        db_session.execute(
            select(AnimalEntry)
            .where(AnimalEntry.animal_id == animal_id)
            .order_by(AnimalEntry.entry_date)
        )
        .scalars()
        .all()
    )


def _adoptions(db_session: Session, animal_id: int) -> list[Adoption]:
    return (
        db_session.execute(
            select(Adoption)
            .where(Adoption.animal_id == animal_id)
            .order_by(Adoption.id)
        )
        .scalars()
        .all()
    )


def _add_stay(
    animal_repository: SQLAnimalRepository,
    animal_id: int,
    entry_date: date,
    exit_date: date,
    adopter_id: int,
) -> int:
    animal_repository.add_entry(
        animal_id,
        NewEntryModel(rescue_city_code="H501", entry_type=EntryType.rescue),
    )
    animal_repository.complete_entry(
        animal_id, CompleteEntryModel(entry_date=entry_date)
    )
    return animal_repository.exit(
        animal_id,
        AnimalExit(
            exit_date=exit_date,
            exit_type=ExitType.adoption,
            adopter_id=adopter_id,
        ),
    )


def test_backfilled_stay_keeps_latest_current(
    db_session: Session, animal_repository: SQLAnimalRepository, adopted_dog
):
    animal_id, adopter_id = adopted_dog

    exited_id = _add_stay(
        animal_repository,
        animal_id,
        date(2024, 7, 30),
        date(2024, 7, 31),
        adopter_id,
    )

    past, latest = _entries(db_session, animal_id)
    assert exited_id == past.id
    assert past.exit_date == date(2024, 7, 31)
    assert past.current is False
    assert latest.current is True

    latest_adoption, past_adoption = _adoptions(db_session, animal_id)
    # The latest adoption is untouched: the dog never came back.
    assert latest_adoption.returned_at is None
    # The past one ends when the dog came back for the next stay.
    assert past_adoption.animal_entry_id == past.id
    assert past_adoption.returned_at.date() == date(2024, 11, 11)


def test_two_backfilled_stays(
    db_session: Session, animal_repository: SQLAnimalRepository, adopted_dog
):
    animal_id, adopter_id = adopted_dog

    _add_stay(
        animal_repository,
        animal_id,
        date(2024, 3, 1),
        date(2024, 3, 2),
        adopter_id,
    )
    _add_stay(
        animal_repository,
        animal_id,
        date(2024, 7, 30),
        date(2024, 7, 31),
        adopter_id,
    )

    entries = _entries(db_session, animal_id)
    assert [e.current for e in entries] == [False, False, True]

    returned = {
        a.animal_entry_id: a.returned_at and a.returned_at.date()
        for a in _adoptions(db_session, animal_id)
    }
    assert returned == {
        entries[0].id: date(2024, 7, 30),
        entries[1].id: date(2024, 11, 11),
        entries[2].id: None,
    }


def test_new_stay_after_latest_returns_adoption(
    db_session: Session, animal_repository: SQLAnimalRepository, adopted_dog
):
    animal_id, _ = adopted_dog

    animal_repository.add_entry(
        animal_id,
        NewEntryModel(rescue_city_code="H501", entry_type=EntryType.rescue),
    )
    animal_repository.complete_entry(
        animal_id, CompleteEntryModel(entry_date=date(2024, 12, 1))
    )

    old, new = _entries(db_session, animal_id)
    assert new.current is True
    assert old.current is False
    (adoption,) = _adoptions(db_session, animal_id)
    assert adoption.returned_at.date() == date(2024, 12, 1)


def test_entry_date_inside_existing_stay_is_rejected(
    animal_repository: SQLAnimalRepository, adopted_dog
):
    animal_id, _ = adopted_dog
    animal_repository.add_entry(
        animal_id,
        NewEntryModel(rescue_city_code="H501", entry_type=EntryType.rescue),
    )

    with pytest.raises(EntryOverlapException):
        animal_repository.complete_entry(
            animal_id, CompleteEntryModel(entry_date=date(2024, 11, 11))
        )


def test_backfilled_exit_after_next_entry_is_rejected(
    animal_repository: SQLAnimalRepository, adopted_dog
):
    animal_id, adopter_id = adopted_dog
    animal_repository.add_entry(
        animal_id,
        NewEntryModel(rescue_city_code="H501", entry_type=EntryType.rescue),
    )
    animal_repository.complete_entry(
        animal_id, CompleteEntryModel(entry_date=date(2024, 7, 30))
    )

    with pytest.raises(ExitOverlapException):
        animal_repository.exit(
            animal_id,
            AnimalExit(
                exit_date=date(2024, 11, 20),
                exit_type=ExitType.adoption,
                adopter_id=adopter_id,
            ),
        )
