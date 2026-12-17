from datetime import date, datetime, timedelta, timezone
from uuid import uuid4

import pytest
from sqlalchemy import select, update
from sqlalchemy.orm import Session

from hermadata.constants import AnimalFur, EntryType, ExitType, RecurrenceType
from hermadata.database.models import (
    Animal,
    AnimalEntry,
    Breed,
    FurColor,
    MedicalActivityRecord,
)
from hermadata.models import UtilElement
from hermadata.repositories.animal.animal_repository import (
    AnimalModel,
    AnimalSearchModel,
    ExitTypeNotAllowedForRaceException,
    NoRequiredExitDataException,
    SQLAnimalRepository,
)
from hermadata.repositories.animal.models import (
    AnimalDaysQuery,
    AnimalExit,
    AnimalExitsQuery,
    AnimalOverviewQuery,
    AnimalStatsQuery,
    CompleteEntryModel,
    MedicalActivityModel,
    NewAnimalModel,
    NewEntryModel,
    UpdateAnimalEntryModel,
    UpdateAnimalModel,
)
from hermadata.repositories.breed_repository import (
    NewBreedModel,
    SQLBreedRepository,
)
from tests.utils import random_chip_code


def get_animal_id_by_code(db_session: Session, code: str) -> int:
    animal_id = db_session.execute(
        select(Animal.id).where(Animal.code == code)
    ).scalar()

    return animal_id


def test_new_animal(animal_repository: SQLAnimalRepository):
    animal_repository.new_animal(
        NewAnimalModel(
            race_id="C",
            rescue_city_code="H501",
            entry_type=EntryType.rescue.value,
            structure_id=1,
        )
    )

    assert True


def test_exit(db_session: Session, animal_repository: SQLAnimalRepository):
    new_entry = NewAnimalModel(
        race_id="C",
        rescue_city_code="H501",
        entry_type=EntryType.rescue.value,
        structure_id=1,
    )

    code = animal_repository.new_animal(new_entry)

    animal_id = db_session.execute(
        select(Animal.id).where(Animal.code == code)
    ).scalar()

    animal_repository.complete_entry(
        animal_id, CompleteEntryModel(entry_date=datetime.now().date())
    )
    exit_notes = uuid4().hex

    exit_data = AnimalExit(
        exit_date=datetime.now().date(),
        exit_type=ExitType.death,
        notes=exit_notes,
    )
    with pytest.raises(NoRequiredExitDataException):
        animal_repository.exit(animal_id=animal_id, data=exit_data)

    breed_id = db_session.execute(
        select(Breed.id).where(Breed.race_id == "C")
    ).scalar_one()
    animal_repository.update(
        animal_id,
        UpdateAnimalModel(
            chip_code=random_chip_code(),
            fur=0,
            color=0,
            birth_date=(datetime.now() - timedelta(days=100)).date(),
            breed_id=breed_id,
            sex=0,
            sterilized=True,
            size=0,
        ),
    )

    animal_repository.exit(animal_id=animal_id, data=exit_data)

    check = db_session.execute(
        select(AnimalEntry.id).where(
            AnimalEntry.animal_id == animal_id,
            AnimalEntry.exit_date.is_(None),
        )
    ).scalar()

    assert check is None

    notes_check = db_session.execute(
        select(AnimalEntry)
        .where(AnimalEntry.animal_id == animal_id)
        .order_by(AnimalEntry.created_at.desc())
    ).scalar()

    assert notes_check.exit_notes == exit_notes


@pytest.mark.skip(reason="Not used")
def test_save(db_session):
    repo = SQLAnimalRepository(session=db_session)
    race_id = "C"
    rescue_city_code = "A074"
    rescue_date = date(2020, 1, 2)

    code = repo.generate_code(race_id, rescue_city_code, rescue_date)
    model = AnimalModel(
        code=code,
        name="Leone",
        race_id=race_id,
        chip_code_set=False,
        sex=0,
        rescue_city_code=rescue_city_code,
    )
    repo.save(model)

    assert True


def test_search(animal_repository: SQLAnimalRepository, make_animal):
    now = datetime.now(tz=timezone.utc) - timedelta(seconds=10)
    test_values = [
        NewAnimalModel(
            entry_type="R",
            rescue_city_code="A074",
            race_id="C",
            structure_id=1,
        ),
        NewAnimalModel(
            entry_type="R",
            rescue_city_code="A117",
            race_id="C",
            structure_id=1,
        ),
        NewAnimalModel(
            entry_type="R",
            rescue_city_code="A109",
            race_id="G",
            structure_id=1,
        ),
    ]
    for t in test_values:
        make_animal(t)

    query = AnimalSearchModel(race_id="C", from_created_at=now)
    result = animal_repository.search(query)

    assert result.total >= 2
    assert "A117" in [i.rescue_city_code for i in result.items]


def test_update(db_session: Session, animal_repository: SQLAnimalRepository):
    new_entry_data = NewAnimalModel(
        entry_type="R",
        rescue_city_code="A117",
        race_id="C",
        structure_id=1,
    )

    code = animal_repository.new_animal(new_entry_data)

    animal_id = db_session.execute(
        select(Animal.id).where(Animal.code == code)
    ).scalar()
    animal_repository.update(
        animal_id,
        UpdateAnimalModel(
            name="Test Cat",
            sterilized=True,
        ),
    )

    name, sterilized = db_session.execute(
        select(Animal.name, Animal.sterilized).where(Animal.code == code)
    ).first()

    assert name == "Test Cat"

    assert sterilized is True

    animal_repository.update(animal_id, UpdateAnimalModel(sterilized=False))

    name, sterilized = db_session.execute(
        select(Animal.name, Animal.sterilized).where(Animal.code == code)
    ).first()

    assert name == "Test Cat"

    assert sterilized is False


def test_add_entry(
    db_session: Session,
    animal_repository: SQLAnimalRepository,
    complete_animal_data,
):
    data = NewAnimalModel(
        race_id="C",
        rescue_city_code="H501",
        entry_type=EntryType.rescue,
        structure_id=1,
    )
    code = animal_repository.new_animal(data)

    animal_id = get_animal_id_by_code(db_session, code)

    animal_repository.complete_entry(
        animal_id, CompleteEntryModel(entry_date=date(2024, 1, 1))
    )

    with pytest.raises(NoRequiredExitDataException):
        animal_repository.exit(
            animal_id,
            AnimalExit(
                exit_date=date(2024, 1, 2), exit_type=ExitType.disappeared
            ),
        )

    complete_animal_data(animal_id)

    animal_repository.exit(
        animal_id,
        AnimalExit(exit_date=date(2024, 1, 2), exit_type=ExitType.disappeared),
    )

    animal_repository.add_entry(
        animal_id,
        NewEntryModel(
            rescue_city_code="B180", entry_type=EntryType.confiscation
        ),
    )

    animal_repository.complete_entry(
        animal_id, CompleteEntryModel(entry_date=date(2024, 1, 3))
    )

    entries = (
        db_session.execute(
            select(AnimalEntry)
            .where(AnimalEntry.animal_id == animal_id)
            .order_by(AnimalEntry.entry_date.asc())
        )
        .scalars()
        .all()
    )

    assert len(entries) == 2
    assert entries[0].current is False


def test_count_days(
    db_session: Session,
    animal_repository: SQLAnimalRepository,
    complete_animal_data,
):
    new_animal = NewAnimalModel(
        race_id="C",
        rescue_city_code="H501",
        entry_type=EntryType.rescue.value,
        structure_id=1,
    )

    code = animal_repository.new_animal(new_animal)

    animal_id = db_session.execute(
        select(Animal.id).where(Animal.code == code)
    ).scalar_one()

    complete_animal_data(animal_id)

    animal_repository.complete_entry(
        animal_id, CompleteEntryModel(entry_date=date(2020, 1, 1))
    )

    animal_repository.exit(
        animal_id,
        AnimalExit(
            exit_date=date(2020, 1, 10), exit_type=ExitType.disappeared
        ),
    )

    animal_repository.add_entry(
        animal_id=animal_id,
        data=NewEntryModel(
            rescue_city_code="H501", entry_type=EntryType.confiscation
        ),
    )

    animal_repository.complete_entry(
        animal_id=animal_id,
        data=CompleteEntryModel(entry_date=date(2020, 1, 15)),
    )

    animal_repository.exit(
        animal_id,
        AnimalExit(
            exit_date=date(2020, 2, 10), exit_type=ExitType.disappeared.value
        ),
    )

    result = animal_repository.count_animal_days(
        AnimalDaysQuery(
            race_ids=["C", "G"],
            from_date=date(2020, 1, 1),
            to_date=date(2020, 1, 31),
            city_code="H501",
        )
    )

    assert result.total_days == 25

    cats_only = animal_repository.count_animal_days(
        AnimalDaysQuery(
            race_ids=["G"],
            from_date=date(2020, 1, 1),
            to_date=date(2020, 1, 31),
            city_code="H501",
        )
    )
    assert cats_only.total_days == 0

    result = animal_repository.count_animal_days(
        AnimalDaysQuery(
            race_ids=["C", "G"],
            from_date=date(2020, 1, 11),
            to_date=date(2020, 1, 31),
            city_code="H501",
        )
    )

    assert result.total_days == 16

    result = animal_repository.count_animal_days(
        AnimalDaysQuery(
            race_ids=["C", "G"],
            from_date=date(2020, 2, 1),
            to_date=date(2020, 2, 28),
            city_code="H501",
        )
    )

    assert result.total_days == 10

    new_animal = NewAnimalModel(
        race_id="C",
        rescue_city_code="H501",
        entry_type=EntryType.rescue.value,
        structure_id=1,
    )

    code = animal_repository.new_animal(new_animal)

    animal_id = db_session.execute(
        select(Animal.id).where(Animal.code == code)
    ).scalar_one()

    animal_repository.update(
        animal_id,
        UpdateAnimalModel(name="Test1", chip_code="000.000.000.000.000"),
    )

    animal_repository.complete_entry(
        animal_id, CompleteEntryModel(entry_date=date(2020, 1, 10))
    )

    result = animal_repository.count_animal_days(
        AnimalDaysQuery(
            race_ids=["C", "G"],
            from_date=date(2020, 1, 1),
            to_date=date(2020, 1, 31),
            city_code="H501",
        )
    )

    assert result.total_days == 46

    assert len(result.items) == 2

    result = animal_repository.count_animal_days(
        AnimalDaysQuery(
            race_ids=["C", "G"],
            from_date=date(2020, 1, 10),
            to_date=date(2020, 1, 20),
            city_code="H501",
        )
    )

    assert result.total_days == 10 + 5


def test_count_days_same_day(
    animal_repository: SQLAnimalRepository, make_animal, complete_animal_data
):
    animal_id = make_animal()

    animal_repository.complete_entry(
        animal_id, CompleteEntryModel(entry_date=date(2024, 4, 1))
    )

    complete_animal_data(animal_id)

    animal_repository.exit(
        animal_id,
        AnimalExit(exit_date=date(2024, 4, 2), exit_type=ExitType.disappeared),
    )

    days = animal_repository.count_animal_days(
        AnimalDaysQuery(
            race_ids=["C", "G"],
            from_date=date(2024, 3, 1),
            to_date=date(2024, 4, 2),
            city_code="H501",
        )
    )

    assert days


def test_born_in_structure_entry_goes_to_healthcare_without_chip(
    db_session: Session, make_animal
):
    animal_id = make_animal(
        NewAnimalModel(
            race_id="C",
            rescue_city_code="H501",
            entry_type=EntryType.born_in_structure,
            structure_id=1,
        )
    )

    animal = db_session.get(Animal, animal_id)
    # Born in structure dogs start in the sanitary stage
    assert animal.in_shelter_from is None

    entry = db_session.execute(
        select(AnimalEntry).where(
            AnimalEntry.animal_id == animal_id,
            AnimalEntry.current.is_(True),
        )
    ).scalar_one()
    assert entry.without_chip is True


def test_count_days_excludes_pro_bono_entries(
    animal_repository: SQLAnimalRepository, make_animal, complete_animal_data
):
    query = AnimalDaysQuery(
        race_ids=["C"],
        from_date=date(2031, 1, 1),
        to_date=date(2031, 1, 31),
        city_code="H501",
    )
    baseline = animal_repository.count_animal_days(query).total_days

    liv_id = make_animal(
        NewAnimalModel(
            race_id="C",
            rescue_city_code="H501",
            entry_type=EntryType.liv,
            structure_id=1,
        )
    )
    animal_repository.complete_entry(
        liv_id, CompleteEntryModel(entry_date=date(2031, 1, 10))
    )
    complete_animal_data(liv_id)

    # LIV entries are pro bono: not accounted to the municipality
    assert animal_repository.count_animal_days(query).total_days == baseline

    rescue_id = make_animal()
    animal_repository.complete_entry(
        rescue_id, CompleteEntryModel(entry_date=date(2031, 1, 10))
    )
    complete_animal_data(rescue_id)

    assert (
        animal_repository.count_animal_days(query).total_days == baseline + 21
    )


def test_count_exits(
    empty_db,
    make_animal,
    animal_repository: SQLAnimalRepository,
    complete_animal_data,
):
    animal_id1 = make_animal()

    animal_repository.complete_entry(
        animal_id1, CompleteEntryModel(entry_date=date(2024, 1, 1))
    )

    complete_animal_data(animal_id1)

    animal_repository.exit(
        animal_id1,
        AnimalExit(exit_date=date(2024, 1, 3), exit_type=ExitType.death),
    )

    animal_id2 = make_animal()

    animal_repository.complete_entry(
        animal_id2, CompleteEntryModel(entry_date=date(2024, 1, 1))
    )

    complete_animal_data(animal_id2)

    animal_repository.exit(
        animal_id2,
        AnimalExit(exit_date=date(2024, 3, 1), exit_type=ExitType.death),
    )

    query = AnimalExitsQuery(
        race_ids=["C", "G"],
        from_date=date(2024, 1, 1),
        to_date=date(2024, 2, 1),
        exit_types=[ExitType.death],
        city_code="H501",
    )

    result = animal_repository.count_animal_exits(query)

    assert result.total == 1
    assert result.items[0].exit_date == date(2024, 1, 3)
    assert result.items[0].exit_type == ExitType.death

    cats_only = query.model_copy(update={"race_ids": ["G"]})
    assert animal_repository.count_animal_exits(cats_only).total == 0

    other_types = query.model_copy(
        update={"exit_types": [ExitType.adoption, ExitType.disappeared]}
    )
    assert animal_repository.count_animal_exits(other_types).total == 0

    all_types = query.model_copy(update={"exit_types": []})
    assert animal_repository.count_animal_exits(all_types).total == 1

    query = AnimalExitsQuery(
        race_ids=["C", "G"],
        from_date=date(2024, 1, 1),
        to_date=date(2024, 4, 1),
        exit_types=[ExitType.death],
        city_code="H501",
    )

    result = animal_repository.count_animal_exits(query)

    assert result.total == 2
    # sorted by exit date
    assert [i.exit_date for i in result.items] == [
        date(2024, 1, 3),
        date(2024, 3, 1),
    ]


def test_add_medical_activity_and_records(
    make_animal, make_vet, animal_repository: SQLAnimalRepository
):
    animal_id = make_animal()
    vet_id = make_vet()

    data = MedicalActivityModel(
        recurrence_type=RecurrenceType.WEEKLY,
        recurrence_value=1,
        vet_id=vet_id,
        name="Medicinale",
        from_date=date(2020, 1, 1),
    )

    medical_activity = animal_repository.new_medical_activity(
        animal_id=animal_id, data=data
    )

    assert medical_activity.from_date == date(2020, 1, 1)

    assert medical_activity.animal_id == animal_id

    medical_activity_record = animal_repository.add_medical_activity_record(
        medical_activity_id=medical_activity.id
    )

    assert medical_activity_record.created_at.date() == datetime.now().date()


def test_get_variation_report_variables(
    empty_db,
    make_animal,
    animal_repository: SQLAnimalRepository,
    breed_repository: SQLBreedRepository,
):
    animal_id = make_animal()

    breed = breed_repository.create(
        data=NewBreedModel(race_id="C", name="Test")
    )

    fur_color = animal_repository.add_fur_color(name=uuid4().hex)
    animal_repository.update(
        animal_id,
        updates=UpdateAnimalModel(
            name="Gino",
            birth_date=datetime.now().date() - timedelta(days=365 * 4 - 1),
            chip_code="123.123.123.123.123",
            fur=AnimalFur.cordato,
            sex=0,
            breed_id=breed.id,
            color=fur_color.id,
            size=0,
            sterilized=False,
        ),
    )
    animal_repository.complete_entry(
        animal_id, data=CompleteEntryModel(entry_date=datetime.now().date())
    )

    animal_repository.exit(
        animal_id,
        data=AnimalExit(
            exit_date=datetime.now().date(), exit_type=ExitType.disappeared
        ),
    )

    variables = animal_repository.get_variation_report_variables(
        animal_id=animal_id
    )

    assert "3" in variables.animal.age or "anni" in variables.animal.age
    assert variables.animal.fur_color == fur_color.label


@pytest.mark.skip(reason="Not implemented yet")
def test_get_pending_therapies(
    empty_db, make_animal, animal_repository: SQLAnimalRepository
):
    animal1_id = make_animal()
    _ = make_animal()

    medical_activity = animal_repository.new_medical_activity(
        animal_id=animal1_id,
        data=MedicalActivityModel(
            recurrence_type=RecurrenceType.WEEKLY,
            recurrence_value=1,
            name="Test",
            from_date=(datetime.now() - timedelta(days=10)).date(),
        ),
    )

    animal_repository.add_medical_activity_record(medical_activity.id)

    animal_repository.session.execute(
        update(MedicalActivityRecord)
        .where(
            MedicalActivityRecord.medical_activity_id == medical_activity.id
        )
        .values(
            {
                MedicalActivityRecord.created_at: datetime.now()
                - timedelta(days=8)
            }
        )
    )
    result = animal_repository.get_pending_medical_activities(
        animal_id=animal1_id
    )

    assert result


def test_get_fur_colors(
    animal_repository: SQLAnimalRepository, db_session: Session
):
    color_name = uuid4().hex
    c = FurColor(name=color_name)
    db_session.add(c)
    db_session.flush()
    result = animal_repository.get_fur_colors()

    assert len(result) > 0

    assert isinstance(result[0], UtilElement)

    assert color_name in [r.label for r in result]


def test_new_fur_color(
    animal_repository: SQLAnimalRepository, db_session: Session
):
    name = uuid4().hex
    result = animal_repository.add_fur_color(name)

    assert isinstance(result, UtilElement)

    db_session.execute(
        select(FurColor).where(
            FurColor.id == result.id, FurColor.name == result.label
        )
    ).scalar_one()


def test_get_animal(
    db_session: Session,
    animal_repository: SQLAnimalRepository,
    make_animal,
):
    from hermadata.repositories.animal.animal_repository import (
        AnimalNotPresentException,
    )
    from hermadata.repositories.animal.models import AnimalQueryModel

    animal_id = make_animal()

    animal = animal_repository.get(AnimalQueryModel(id=animal_id))

    assert animal.race_id == "C"
    assert animal.rescue_city_code == "H501"


def test_soft_delete_animal(
    db_session: Session,
    animal_repository: SQLAnimalRepository,
    make_animal,
):
    animal_id = make_animal()

    animal_repository.soft_delete_animal(animal_id)

    animal = db_session.execute(
        select(Animal).where(Animal.id == animal_id)
    ).scalar_one()

    assert animal.deleted_at is not None


def test_add_and_get_logs(
    animal_repository: SQLAnimalRepository,
    make_animal,
):
    from hermadata.repositories.animal.models import NewAnimalLogModel

    animal_id = make_animal()

    log = animal_repository.add_log(
        animal_id,
        NewAnimalLogModel(event="CS", data={"note": "test log"}),
    )

    assert log.animal_id == animal_id
    assert log.event == "CS"

    logs = animal_repository.get_logs(animal_id)

    assert len(logs) >= 1
    assert any(l.event == "CS" for l in logs)


def test_get_animal_entries(
    db_session: Session,
    animal_repository: SQLAnimalRepository,
    make_animal,
):
    animal_id = make_animal()

    animal_repository.complete_entry(
        animal_id, CompleteEntryModel(entry_date=date(2024, 1, 1))
    )

    entries = animal_repository.get_animal_entries(animal_id)

    assert len(entries) >= 1
    assert entries[0].animal_id == animal_id


def test_check_exit_requirements_missing_fields(
    animal_repository: SQLAnimalRepository,
    make_animal,
):
    animal_id = make_animal()

    animal_repository.complete_entry(
        animal_id, CompleteEntryModel(entry_date=date(2024, 1, 1))
    )

    result = animal_repository.check_exit_requirements(animal_id)

    assert result.can_exit is False
    assert len(result.missing_fields) > 0


def test_check_exit_requirements_can_exit(
    animal_repository: SQLAnimalRepository,
    make_animal,
    complete_animal_data,
):
    animal_id = make_animal()

    animal_repository.complete_entry(
        animal_id, CompleteEntryModel(entry_date=date(2024, 1, 1))
    )
    complete_animal_data(animal_id)

    result = animal_repository.check_exit_requirements(animal_id)

    assert result.can_exit is True
    assert result.missing_fields == []


def test_get_documents(
    animal_repository: SQLAnimalRepository,
    make_animal,
):
    animal_id = make_animal()

    docs = animal_repository.get_documents(animal_id)

    assert isinstance(docs, list)


def test_move_to_shelter(
    db_session: Session,
    animal_repository: SQLAnimalRepository,
    make_animal,
):
    from datetime import datetime, timezone

    animal_id = make_animal()

    animal_repository.complete_entry(
        animal_id, CompleteEntryModel(entry_date=date(2024, 1, 1))
    )

    now = datetime.now(timezone.utc)
    animal_repository.move_to_shelter(animal_id, now, structure_id=1)

    animal = db_session.execute(
        select(Animal).where(Animal.id == animal_id)
    ).scalar_one()

    assert animal.in_shelter_from is not None
    assert animal.structure_id == 1


@pytest.mark.parametrize(
    "entry_type",
    [EntryType.rescue, EntryType.confiscation, EntryType.private_surrender],
)
def test_new_animal_various_entry_types(
    animal_repository: SQLAnimalRepository, entry_type: EntryType
):
    code = animal_repository.new_animal(
        NewAnimalModel(
            race_id="C",
            rescue_city_code="H501",
            entry_type=entry_type,
            structure_id=1,
        )
    )

    assert code is not None
    assert len(code) > 0


def test_generate_code(animal_repository: SQLAnimalRepository):
    code1 = animal_repository.generate_code(
        race_id="C", rescue_city_code="H501"
    )
    code2 = animal_repository.generate_code(
        race_id="C", rescue_city_code="H501"
    )

    assert code1 is not None
    assert code2 is not None
    assert isinstance(code1, str)


def test_count_animal_entries(
    empty_db,
    animal_repository: SQLAnimalRepository,
    make_animal,
    complete_animal_data,
):
    from hermadata.repositories.animal.models import AnimalEntriesQuery

    animal_id = make_animal()

    animal_repository.complete_entry(
        animal_id, CompleteEntryModel(entry_date=date(2024, 1, 2))
    )

    query = AnimalEntriesQuery(
        race_ids=["C", "G"],
        from_date=date(2024, 1, 1),
        to_date=date(2024, 12, 31),
        entry_types=[EntryType.rescue],
        city_code="H501",
    )

    result = animal_repository.count_animal_entries(query)

    assert result.total >= 1

    cats_only = query.model_copy(update={"race_ids": ["G"]})
    assert animal_repository.count_animal_entries(cats_only).total == 0

    other_types = query.model_copy(
        update={"entry_types": [EntryType.confiscation]}
    )
    assert animal_repository.count_animal_entries(other_types).total == 0

    all_types = query.model_copy(update={"entry_types": []})
    assert (
        animal_repository.count_animal_entries(all_types).total == result.total
    )


def test_count_animal_entries_ordered_by_date(
    empty_db,
    animal_repository: SQLAnimalRepository,
    make_animal,
):
    from hermadata.repositories.animal.models import AnimalEntriesQuery

    for entry_date in (date(2024, 3, 1), date(2024, 1, 5), date(2024, 2, 9)):
        animal_id = make_animal()
        animal_repository.complete_entry(
            animal_id, CompleteEntryModel(entry_date=entry_date)
        )

    result = animal_repository.count_animal_entries(
        AnimalEntriesQuery(
            race_ids=["C", "G"],
            from_date=date(2024, 1, 1),
            to_date=date(2024, 12, 31),
            city_code="H501",
        )
    )

    dates = [item.entry_date for item in result.items]
    assert dates == sorted(dates)
    assert len(dates) == 3


def test_temporary_adoption_exit(
    db_session: Session,
    animal_repository: SQLAnimalRepository,
    complete_animal_data,
):
    """Test that an animal can exit with temporary adoption exit type."""
    from hermadata.repositories.adopter_repository import (
        IDDocumentType,
        NewAdopter,
        SQLAdopterRepository,
    )

    data = NewAnimalModel(
        race_id="C",
        rescue_city_code="H501",
        entry_type=EntryType.rescue,
        structure_id=1,
    )
    code = animal_repository.new_animal(data)
    animal_id = get_animal_id_by_code(db_session, code)

    animal_repository.complete_entry(
        animal_id, CompleteEntryModel(entry_date=date(2024, 1, 1))
    )
    complete_animal_data(animal_id)

    # Create an adopter
    adopter_repo = SQLAdopterRepository()(db_session)
    adopter = adopter_repo.create(
        NewAdopter(
            fiscal_code="RSSMRO11A22B123Z",
            name="Test",
            surname="Adopter",
            birth_city_code="H501",
            birth_date=date(1970, 1, 1),
            phone="1234567890",
            residence_city_code="H501",
            document_type=IDDocumentType.identity_card,
            document_number="AA99999XX",
        )
    )

    # Exit with temporary adoption
    animal_repository.exit(
        animal_id,
        AnimalExit(
            exit_date=date(2024, 1, 10),
            exit_type=ExitType.temporary_adoption,
            adopter_id=adopter.id,
            location_address="Via Test 1",
            location_city_code="H501",
        ),
    )

    # Verify exit was recorded
    entry = db_session.execute(
        select(AnimalEntry).where(
            AnimalEntry.animal_id == animal_id,
            AnimalEntry.current.is_(True),
        )
    ).scalar_one()

    assert entry.exit_type == ExitType.temporary_adoption
    assert entry.exit_date == date(2024, 1, 10)


def test_confirm_temporary_adoption(
    db_session: Session,
    animal_repository: SQLAnimalRepository,
    complete_animal_data,
):
    """Test confirming a temporary adoption updates exit_type to adoption."""
    from hermadata.repositories.adopter_repository import (
        IDDocumentType,
        NewAdopter,
        SQLAdopterRepository,
    )

    data = NewAnimalModel(
        race_id="C",
        rescue_city_code="H501",
        entry_type=EntryType.rescue,
        structure_id=1,
    )
    code = animal_repository.new_animal(data)
    animal_id = get_animal_id_by_code(db_session, code)

    animal_repository.complete_entry(
        animal_id, CompleteEntryModel(entry_date=date(2024, 2, 1))
    )
    complete_animal_data(animal_id)

    adopter_repo = SQLAdopterRepository()(db_session)
    adopter = adopter_repo.create(
        NewAdopter(
            fiscal_code="RSSMRO22B33C234A",
            name="Confirm",
            surname="Adopter",
            birth_city_code="H501",
            birth_date=date(1975, 5, 5),
            phone="9876543210",
            residence_city_code="H501",
            document_type=IDDocumentType.identity_card,
            document_number="BB88888YY",
        )
    )

    # Exit with temporary adoption
    animal_repository.exit(
        animal_id,
        AnimalExit(
            exit_date=date(2024, 2, 10),
            exit_type=ExitType.temporary_adoption,
            adopter_id=adopter.id,
            location_address="Via Confirm 1",
            location_city_code="H501",
        ),
    )

    # Confirm the temporary adoption
    animal_repository.confirm_temporary_adoption(animal_id, date(2024, 3, 1))

    # Verify exit_type changed to adoption
    entry = db_session.execute(
        select(AnimalEntry).where(
            AnimalEntry.animal_id == animal_id,
            AnimalEntry.current.is_(True),
        )
    ).scalar_one()

    assert entry.exit_type == ExitType.adoption
    assert entry.exit_date == date(2024, 3, 1)


def test_undo_temporary_adoption(
    db_session: Session,
    animal_repository: SQLAnimalRepository,
    complete_animal_data,
):
    """Test undoing a temporary adoption adds a rientro entry."""
    from hermadata.database.models import Adoption
    from hermadata.repositories.adopter_repository import (
        IDDocumentType,
        NewAdopter,
        SQLAdopterRepository,
    )

    data = NewAnimalModel(
        race_id="C",
        rescue_city_code="H501",
        entry_type=EntryType.rescue,
        structure_id=1,
    )
    code = animal_repository.new_animal(data)
    animal_id = get_animal_id_by_code(db_session, code)

    animal_repository.complete_entry(
        animal_id, CompleteEntryModel(entry_date=date(2024, 3, 1))
    )
    complete_animal_data(animal_id)

    adopter_repo = SQLAdopterRepository()(db_session)
    adopter = adopter_repo.create(
        NewAdopter(
            fiscal_code="RSSMRO33C44D345B",
            name="Undo",
            surname="Adopter",
            birth_city_code="H501",
            birth_date=date(1980, 6, 6),
            phone="1111111111",
            residence_city_code="H501",
            document_type=IDDocumentType.identity_card,
            document_number="CC77777ZZ",
        )
    )

    # Exit with temporary adoption
    animal_repository.exit(
        animal_id,
        AnimalExit(
            exit_date=date(2024, 3, 10),
            exit_type=ExitType.temporary_adoption,
            adopter_id=adopter.id,
            location_address="Via Undo 1",
            location_city_code="H501",
        ),
    )

    # Undo the temporary adoption
    today = date.today()
    animal_repository.undo_temporary_adoption(animal_id)

    # Verify a new rientro entry was added
    entries = (
        db_session.execute(
            select(AnimalEntry)
            .where(AnimalEntry.animal_id == animal_id)
            .order_by(AnimalEntry.created_at.asc())
        )
        .scalars()
        .all()
    )

    assert len(entries) == 2
    # New entry should have rientro type and previous origin city
    new_entry = entries[1]
    assert new_entry.entry_type == EntryType.rientro
    assert new_entry.origin_city_code == "H501"
    assert new_entry.current is True
    # Entry date should be set to today
    assert new_entry.entry_date == today

    # Old adoption should be closed
    adoption = db_session.execute(
        select(Adoption).where(
            Adoption.animal_id == animal_id,
        )
    ).scalar_one()
    assert adoption.returned_at is not None


def test_get_animal_adopter(
    animal_repository: SQLAnimalRepository,
    make_animal,
    make_adopter,
    complete_animal_data,
):
    """get_animal_adopter returns the adopter of the active adoption."""
    animal_id = make_animal()

    # No adoption yet.
    assert animal_repository.get_animal_adopter(animal_id) is None

    complete_animal_data(animal_id)
    animal_repository.complete_entry(
        animal_id, CompleteEntryModel(entry_date=date(2024, 1, 1))
    )

    adopter_id = make_adopter()
    animal_repository.exit(
        animal_id,
        AnimalExit(
            exit_date=date(2024, 1, 2),
            exit_type=ExitType.adoption,
            adopter_id=adopter_id,
            location_address="Via Test",
            location_city_code="H501",
        ),
    )

    adopter = animal_repository.get_animal_adopter(animal_id)
    assert adopter is not None
    assert adopter.id == adopter_id
    assert adopter.name == "MARIO"


@pytest.fixture
def stats_animals(
    empty_db,
    db_session: Session,
    animal_repository: SQLAnimalRepository,
    make_animal,
):
    """
    Animals around March 2019:
    - PD (G224): entered 2019-03-05, present
    - TO (A074): entered 2019-03-10, adopted 2019-03-20
    - TO (A117): entered 2019-01-10, present
    - MI (F205): entered 2019-01-01, dead 2019-02-01 (before the period)
    - RM (H501): entered 2019-03-01, exit scheduled in the future
    """
    rows = [
        ("G224", date(2019, 3, 5), None, None),
        ("A074", date(2019, 3, 10), date(2019, 3, 20), ExitType.adoption),
        ("A117", date(2019, 1, 10), None, None),
        ("F205", date(2019, 1, 1), date(2019, 2, 1), ExitType.death),
        (
            "H501",
            date(2019, 3, 1),
            date.today() + timedelta(days=30),
            ExitType.death,
        ),
    ]
    for city, entry_date, exit_date, exit_type in rows:
        animal_id = make_animal(
            NewAnimalModel(
                race_id="C",
                rescue_city_code=city,
                entry_type=EntryType.rescue,
                structure_id=1,
            )
        )
        db_session.execute(
            update(AnimalEntry)
            .where(AnimalEntry.animal_id == animal_id)
            .values(
                entry_date=entry_date,
                exit_date=exit_date,
                exit_type=exit_type,
            )
        )
    db_session.flush()


def _stats(repo: SQLAnimalRepository, **kwargs):
    result = repo.get_stats(
        AnimalStatsQuery(
            from_date=date(2019, 3, 1),
            to_date=date(2019, 3, 31),
            **{k: v for k, v in kwargs.items() if k != "allowed"},
        ),
        allowed_city_codes=kwargs.get("allowed"),
    )
    return (
        result.total_animals,
        result.present_animals,
        result.adopted_animals,
        result.entered_animals,
    )


def test_get_stats(stats_animals, animal_repository: SQLAnimalRepository):
    # total, present (today), adopted, entered
    assert _stats(animal_repository) == (4, 3, 1, 3)


def test_get_stats_province_filter(
    stats_animals, animal_repository: SQLAnimalRepository
):
    assert _stats(animal_repository, province="TO") == (2, 1, 1, 1)
    assert _stats(animal_repository, province="MI") == (0, 0, 0, 0)


def test_get_stats_city_filter(
    stats_animals, animal_repository: SQLAnimalRepository
):
    assert _stats(animal_repository, city_code="G224") == (1, 1, 0, 1)
    assert _stats(animal_repository, city_code="A074") == (1, 0, 1, 1)
    # A comune outside the selected provincia matches nothing
    assert _stats(animal_repository, province="PD", city_code="A074") == (
        0,
        0,
        0,
        0,
    )


def test_get_stats_allowed_city_codes(
    stats_animals, animal_repository: SQLAnimalRepository
):
    assert _stats(animal_repository, allowed=["A117"]) == (1, 1, 0, 0)
    assert _stats(
        animal_repository, province="TO", allowed=["A117", "G224"]
    ) == (1, 1, 0, 0)


def test_search_rescue_province(
    stats_animals, animal_repository: SQLAnimalRepository
):
    result = animal_repository.search(
        AnimalSearchModel(rescue_province="TO", present=True, not_present=True)
    )

    assert result.total == 2
    assert {i.rescue_city_code for i in result.items} == {"A074", "A117"}


@pytest.fixture
def entry_type_animals(
    empty_db,
    db_session: Session,
    make_animal,
) -> dict[EntryType, int]:
    """Two dogs from H501 in March 2019, one per entry type, both adopted
    before the end of the month."""
    rows = [
        (EntryType.rescue, date(2019, 3, 5), date(2019, 3, 20)),
        (EntryType.private_surrender, date(2019, 3, 10), date(2019, 3, 25)),
    ]
    ids = {}
    for entry_type, entry_date, exit_date in rows:
        animal_id = make_animal(
            NewAnimalModel(
                race_id="C",
                rescue_city_code="H501",
                entry_type=entry_type,
                structure_id=1,
            )
        )
        db_session.execute(
            update(AnimalEntry)
            .where(AnimalEntry.animal_id == animal_id)
            .values(
                entry_date=entry_date,
                exit_date=exit_date,
                exit_type=ExitType.adoption,
            )
        )
        ids[entry_type] = animal_id
    db_session.flush()
    return ids


ALLOWED_RESCUE = [EntryType.rescue.value]


def test_search_allowed_entry_types(
    entry_type_animals, animal_repository: SQLAnimalRepository
):
    query = AnimalSearchModel(present=True, not_present=True)

    assert animal_repository.search(query).total == 2

    result = animal_repository.search(
        query, allowed_entry_types=ALLOWED_RESCUE
    )
    assert [i.id for i in result.items] == [
        entry_type_animals[EntryType.rescue]
    ]
    assert (
        len(
            animal_repository.search_for_list_report(
                query, allowed_entry_types=ALLOWED_RESCUE
            )
        )
        == 1
    )


def test_get_allowed_entry_types(
    entry_type_animals, animal_repository: SQLAnimalRepository
):
    from sqlalchemy.exc import NoResultFound

    from hermadata.repositories.animal.models import AnimalQueryModel

    rescue_id = entry_type_animals[EntryType.rescue]
    surrender_id = entry_type_animals[EntryType.private_surrender]

    animal_repository.get(
        AnimalQueryModel(id=rescue_id), allowed_entry_types=ALLOWED_RESCUE
    )
    with pytest.raises(NoResultFound):
        animal_repository.get(
            AnimalQueryModel(id=surrender_id),
            allowed_entry_types=ALLOWED_RESCUE,
        )


def test_get_stats_allowed_entry_types(
    entry_type_animals, animal_repository: SQLAnimalRepository
):
    query = AnimalStatsQuery(
        from_date=date(2019, 3, 1), to_date=date(2019, 3, 31)
    )

    result = animal_repository.get_stats(query)
    assert (result.total_animals, result.adopted_animals) == (2, 2)

    result = animal_repository.get_stats(
        query, allowed_entry_types=ALLOWED_RESCUE
    )
    assert (
        result.total_animals,
        result.adopted_animals,
        result.entered_animals,
    ) == (1, 1, 1)


def test_reports_allowed_entry_types(
    entry_type_animals, animal_repository: SQLAnimalRepository
):
    from hermadata.repositories.animal.models import AnimalEntriesQuery

    base = {
        "race_ids": ["C"],
        "from_date": date(2019, 3, 1),
        "to_date": date(2019, 3, 31),
        "city_code": "H501",
    }

    entries = AnimalEntriesQuery(**base)
    assert animal_repository.count_animal_entries(entries).total == 2
    result = animal_repository.count_animal_entries(entries, ALLOWED_RESCUE)
    assert [i.entry_type for i in result.items] == [EntryType.rescue]

    exits = AnimalExitsQuery(**base)
    assert animal_repository.count_animal_exits(exits).total == 2
    assert (
        animal_repository.count_animal_exits(exits, ALLOWED_RESCUE).total == 1
    )

    days = AnimalDaysQuery(**base)
    assert len(animal_repository.count_animal_days(days).items) == 2
    # rescued on the 5th, adopted on the 20th
    result = animal_repository.count_animal_days(days, ALLOWED_RESCUE)
    assert result.total_days == 15

    overview = AnimalOverviewQuery(
        race_ids=["C"],
        from_date=date(2019, 3, 1),
        to_date=date(2019, 3, 31),
        entry_types=[EntryType.rescue, EntryType.private_surrender],
        exit_types=[ExitType.adoption],
    )
    result = animal_repository.get_animal_overview(overview, ALLOWED_RESCUE)
    assert {i.type for i in result.entries} == {EntryType.rescue}
    assert len(result.exits) == 1


def _make_completed_animal(
    animal_repository: SQLAnimalRepository,
    db_session: Session,
    complete_animal_data,
    race_id: str,
) -> int:
    code = animal_repository.new_animal(
        NewAnimalModel(
            race_id=race_id,
            rescue_city_code="H501",
            entry_type=EntryType.rescue,
            structure_id=1,
        )
    )
    animal_id = get_animal_id_by_code(db_session, code)
    animal_repository.complete_entry(
        animal_id, CompleteEntryModel(entry_date=date(2024, 1, 1))
    )
    complete_animal_data(animal_id)
    return animal_id


def test_exit_territory_release_allowed_for_cat(
    animal_repository: SQLAnimalRepository,
    db_session: Session,
    complete_animal_data,
):
    animal_id = _make_completed_animal(
        animal_repository, db_session, complete_animal_data, "G"
    )

    animal_repository.exit(
        animal_id,
        AnimalExit(
            exit_date=date(2024, 1, 2),
            exit_type=ExitType.territory_release,
        ),
    )

    entry = db_session.execute(
        select(AnimalEntry).where(
            AnimalEntry.animal_id == animal_id,
            AnimalEntry.current.is_(True),
        )
    ).scalar_one()
    assert entry.exit_type == ExitType.territory_release


def test_exit_territory_release_rejected_for_dog(
    animal_repository: SQLAnimalRepository,
    db_session: Session,
    complete_animal_data,
):
    animal_id = _make_completed_animal(
        animal_repository, db_session, complete_animal_data, "C"
    )

    with pytest.raises(ExitTypeNotAllowedForRaceException):
        animal_repository.exit(
            animal_id,
            AnimalExit(
                exit_date=date(2024, 1, 2),
                exit_type=ExitType.territory_release,
            ),
        )


def test_update_entry_territory_release_rejected_for_dog(
    animal_repository: SQLAnimalRepository,
    db_session: Session,
    complete_animal_data,
):
    animal_id = _make_completed_animal(
        animal_repository, db_session, complete_animal_data, "C"
    )
    animal_repository.exit(
        animal_id,
        AnimalExit(exit_date=date(2024, 1, 2), exit_type=ExitType.death),
    )
    entry_id = animal_repository.get_current_entry_id(animal_id)

    with pytest.raises(ExitTypeNotAllowedForRaceException):
        animal_repository.update_animal_entry(
            entry_id,
            UpdateAnimalEntryModel(exit_type=ExitType.territory_release),
        )


@pytest.fixture
def overview_animals(
    empty_db,
    db_session: Session,
    make_animal,
):
    """
    - dog1 RM (H501): rescue 2024-01-05, adopted 2024-02-10, then a second
      rescue entry 2024-03-01 (must be counted once)
    - dog2 RM (H501): confiscation 2024-01-10, dead 2024-01-20
    - cat1 MI (F205): rescue 2024-01-15, adopted 2024-03-05
    - dog3 RM (H501): rescue 2023-06-01 (before the period)
    - dog4 RM (H501): rescue 2024-01-07, deleted
    """
    rows = [
        (
            "C",
            "H501",
            EntryType.rescue,
            date(2024, 1, 5),
            date(2024, 2, 10),
            ExitType.adoption,
        ),
        (
            "C",
            "H501",
            EntryType.confiscation,
            date(2024, 1, 10),
            date(2024, 1, 20),
            ExitType.death,
        ),
        (
            "G",
            "F205",
            EntryType.rescue,
            date(2024, 1, 15),
            date(2024, 3, 5),
            ExitType.adoption,
        ),
        ("C", "H501", EntryType.rescue, date(2023, 6, 1), None, None),
        ("C", "H501", EntryType.rescue, date(2024, 1, 7), None, None),
    ]
    ids = []
    for race, city, entry_type, entry_date, exit_date, exit_type in rows:
        animal_id = make_animal(
            NewAnimalModel(
                race_id=race,
                rescue_city_code=city,
                entry_type=entry_type,
                structure_id=1,
            )
        )
        ids.append(animal_id)
        db_session.execute(
            update(AnimalEntry)
            .where(AnimalEntry.animal_id == animal_id)
            .values(
                entry_date=entry_date,
                exit_date=exit_date,
                exit_type=exit_type,
            )
        )
    db_session.add(
        AnimalEntry(
            animal_id=ids[0],
            entry_type=EntryType.rescue,
            entry_date=date(2024, 3, 1),
            origin_city_code="H501",
            current=False,
        )
    )
    db_session.execute(
        update(Animal)
        .where(Animal.id == ids[4])
        .values(deleted_at=datetime.now(timezone.utc))
    )
    db_session.flush()
    return ids


def _presences(items):
    return sorted(
        (i.animal_id, i.city_code, i.race_id, i.type, i.day) for i in items
    )


def test_get_animal_overview(
    overview_animals, animal_repository: SQLAnimalRepository
):
    dog1, dog2, cat1, _, _ = overview_animals

    result = animal_repository.get_animal_overview(
        AnimalOverviewQuery(
            race_ids=["C", "G"],
            from_date=date(2024, 1, 1),
            to_date=date(2024, 12, 31),
            entry_types=[EntryType.rescue, EntryType.confiscation],
            exit_types=[ExitType.adoption],
        )
    )

    # One item per movement day: dog1's two rescue entries are both there
    assert _presences(result.entries) == sorted(
        [
            (dog1, "H501", "C", "R", date(2024, 1, 5)),
            (dog1, "H501", "C", "R", date(2024, 3, 1)),
            (dog2, "H501", "C", "C", date(2024, 1, 10)),
            (cat1, "F205", "G", "R", date(2024, 1, 15)),
        ]
    )
    assert _presences(result.exits) == sorted(
        [
            (dog1, "H501", "C", "A", date(2024, 2, 10)),
            (cat1, "F205", "G", "A", date(2024, 3, 5)),
        ]
    )
    assert set(result.cities) == {"H501", "F205"}
    assert result.races == {"C": "Cane", "G": "Gatto"}


def test_get_animal_overview_filters(
    overview_animals, animal_repository: SQLAnimalRepository
):
    dog1, _, cat1, dog3, _ = overview_animals

    # Only the entries section, only Milano
    result = animal_repository.get_animal_overview(
        AnimalOverviewQuery(
            race_ids=["C", "G"],
            from_date=date(2024, 1, 1),
            city_codes=["F205"],
            entry_types=[EntryType.rescue],
        )
    )
    assert result.exits is None
    assert _presences(result.entries) == [
        (cat1, "F205", "G", "R", date(2024, 1, 15))
    ]
    assert set(result.cities) == {"F205"}

    # Only the end date: older entries are included
    result = animal_repository.get_animal_overview(
        AnimalOverviewQuery(
            race_ids=["C"],
            to_date=date(2024, 1, 6),
            entry_types=[EntryType.rescue],
        )
    )
    assert _presences(result.entries) == sorted(
        [
            (dog1, "H501", "C", "R", date(2024, 1, 5)),
            (dog3, "H501", "C", "R", date(2023, 6, 1)),
        ]
    )

    # Race filter, exits only
    result = animal_repository.get_animal_overview(
        AnimalOverviewQuery(
            race_ids=["G"],
            from_date=date(2024, 1, 1),
            exit_types=[ExitType.death],
        )
    )
    assert result.entries is None
    assert result.exits == []
    assert result.races == {"G": "Gatto"}


@pytest.mark.parametrize(
    "kwargs",
    [
        # no dates
        {"entry_types": [EntryType.rescue]},
        # no types
        {"from_date": date(2024, 1, 1)},
        # inverted period
        {
            "from_date": date(2024, 2, 1),
            "to_date": date(2024, 1, 1),
            "entry_types": [EntryType.rescue],
        },
    ],
)
def test_animal_overview_query_validation(kwargs):
    with pytest.raises(ValueError):
        AnimalOverviewQuery(race_ids=["C"], **kwargs)
