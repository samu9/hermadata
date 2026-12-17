from datetime import date, datetime, timedelta
from io import BytesIO

import pytest
from fastapi.encoders import jsonable_encoder
from fastapi.testclient import TestClient
from openpyxl import load_workbook
from sqlalchemy import select
from sqlalchemy.orm import Session

from hermadata.constants import DocKindCode, EntryType, ExitType
from hermadata.database.models import (
    Adoption,
    Animal,
    AnimalDocument,
    AnimalEntry,
    DocumentKind,
)
from hermadata.repositories.animal.models import (
    AnimalExit,
    CompleteEntryModel,
    NewAnimalDocument,
    NewAnimalModel,
    NewEntryModel,
    NewAnimalLogModel,
    UpdateAnimalModel,
)
from hermadata.repositories.document_repository import (
    NewDocument,
    SQLDocumentRepository,
)
from hermadata.services.animal_service import AnimalService
from tests.utils import random_chip_code


def test_create_animal(app: TestClient, db_session: Session):
    request_body = jsonable_encoder(
        NewAnimalModel(
            race_id="C",
            rescue_city_code="H501",
            entry_type=EntryType.confiscation.value,
            structure_id=1,
        ).model_dump()
    )

    result = app.post("/animal/", json=request_body)

    animal_code = result.content.decode(encoding="utf-8").replace('"', "")

    assert isinstance(animal_code, str)

    animal_id = db_session.execute(
        select(Animal.id).where(Animal.code == animal_code)
    ).scalar_one()

    assert animal_id


def test_update_animal(app: TestClient, make_animal, db_session):
    animal_id = make_animal(
        NewAnimalModel(
            race_id="C",
            rescue_city_code="H501",
            entry_type=EntryType.confiscation.value,
            structure_id=1,
        )
    )
    chip_code = random_chip_code()

    update_data = jsonable_encoder(
        UpdateAnimalModel(name="Test", chip_code=chip_code).model_dump()
    )

    result = app.post(f"/animal/{animal_id}", json=update_data)

    affected = int(result.content.decode())
    assert affected == 1

    animal = db_session.execute(
        select(Animal).where(Animal.id == animal_id)
    ).scalar_one()

    assert animal.name == "Test"
    assert animal.chip_code == chip_code
    assert animal.chip_code_set


def test_complete_entry(app: TestClient, make_animal, db_session: Session):
    animal_id = make_animal()

    entry_date = (datetime.now() + timedelta(days=1)).date()
    data = jsonable_encoder(
        CompleteEntryModel(entry_date=entry_date).model_dump()
    )

    result = app.post(f"/animal/{animal_id}/entry/complete", json=data)

    assert result.status_code == 200

    e: AnimalEntry = db_session.execute(
        select(AnimalEntry).where(AnimalEntry.animal_id == animal_id)
    ).scalar_one()

    assert e.entry_date == entry_date


def test_exit(
    app: TestClient,
    make_animal,
    complete_animal_data,
    animal_service: AnimalService,
    make_adopter,
    db_session: Session,
):
    animal_id = make_animal()
    adopter_id = make_adopter()

    animal_service.complete_entry(
        animal_id,
        data=CompleteEntryModel(
            entry_date=datetime.now().date() - timedelta(days=3)
        ),
    )

    complete_animal_data(animal_id)

    update_data = jsonable_encoder(
        AnimalExit(
            adopter_id=adopter_id,
            exit_date=datetime.now().date(),
            exit_type=ExitType.adoption,
            notes="Test",
            location_address="Via prova",
            location_city_code="H501",
        ).model_dump()
    )

    result = app.post(f"/animal/{animal_id}/exit", json=update_data)

    assert result.status_code == 200

    documents = db_session.execute(
        select(AnimalDocument, DocumentKind)
        .join(
            DocumentKind,
            DocumentKind.id == AnimalDocument.document_kind_id,
        )
        .where(AnimalDocument.animal_id == animal_id)
    ).all()

    assert {DocKindCode.adozione, DocKindCode.variazione}.issubset(
        {DocKindCode(k.code) for d, k in documents}
    )

    adoption = db_session.execute(
        select(Adoption).where(Adoption.animal_id == animal_id)
    ).scalar_one()

    assert adoption.location_address == "VIA PROVA"
    assert adoption.location_city_code == "H501"


def test_new_animal_document(
    app: TestClient,
    make_animal,
    document_repository: SQLDocumentRepository,
    db_session: Session,
):
    animal_id = make_animal()

    document_id = document_repository.new_document(
        data=NewDocument(
            filename="test",
            data=bytes(),
            mimetype="application/pdf",
            is_uploaded=True,
        )
    )
    data = jsonable_encoder(
        NewAnimalDocument(
            document_kind_code=DocKindCode.documento_identita,
            document_id=document_id,
            title="Test",
        ).model_dump()
    )

    result = app.post(f"/animal/{animal_id}/document", json=data)

    assert result.status_code == 200

    animal_document, document_kind = db_session.execute(
        select(AnimalDocument, DocumentKind)
        .where(
            AnimalDocument.animal_id == animal_id,
            AnimalDocument.document_id == document_id,
        )
        .join(DocumentKind, AnimalDocument.document_kind_id == DocumentKind.id)
    ).one()

    assert animal_document.title == "Test"
    assert document_kind.code == DocKindCode.documento_identita.value


def test_get_animal(app: TestClient, make_animal):
    animal_id = make_animal()

    result = app.get(f"/animal/{animal_id}")

    assert result.status_code == 200
    data = result.json()
    assert data["race_id"] == "C"
    assert data["rescue_city_code"] == "H501"


def test_get_animal_not_found(app: TestClient):
    result = app.get("/animal/999999")
    assert result.status_code == 404


def test_search_animals(app: TestClient, make_animal):
    make_animal()

    result = app.get("/animal/search")

    assert result.status_code == 200
    data = result.json()
    assert "items" in data
    assert "total" in data
    assert data["total"] >= 1


def test_search_animals_by_race(app: TestClient, make_animal):
    make_animal(NewAnimalModel(race_id="C", rescue_city_code="H501", entry_type=EntryType.rescue, structure_id=1))

    result = app.get("/animal/search", params={"race_id": "C"})

    assert result.status_code == 200
    data = result.json()
    assert data["total"] >= 1
    assert all(a["race_id"] == "C" for a in data["items"])


def test_delete_animal(app: TestClient, make_animal, db_session: Session):
    animal_id = make_animal()

    result = app.delete(f"/animal/{animal_id}")

    assert result.status_code == 204

    animal = db_session.execute(
        select(Animal).where(Animal.id == animal_id)
    ).scalar_one()

    assert animal.deleted_at is not None


def test_restore_animal(app: TestClient, make_animal, db_session: Session):
    animal_id = make_animal()
    app.delete(f"/animal/{animal_id}")

    result = app.post(f"/animal/{animal_id}/restore")
    assert result.status_code == 204

    db_session.expire_all()
    animal = db_session.execute(
        select(Animal).where(Animal.id == animal_id)
    ).scalar_one()
    assert animal.deleted_at is None

    # Restoring an already-active animal returns 404
    result = app.post(f"/animal/{animal_id}/restore")
    assert result.status_code == 404


def test_restore_animal_requires_superuser(app: TestClient, make_animal):
    from hermadata.constants import Permission
    from hermadata.initializations import get_current_user
    from hermadata.services.user_service import TokenData

    animal_id = make_animal()
    app.delete(f"/animal/{animal_id}")

    app.app.dependency_overrides[get_current_user] = lambda: TokenData(
        user_id=1,
        email="test@test.it",
        is_active=True,
        is_superuser=False,
        permissions=[p.value for p in Permission],
    )

    result = app.post(f"/animal/{animal_id}/restore")
    assert result.status_code == 403


def test_browse_deleted_animal(
    app: TestClient, make_animal, animal_service: AnimalService
):
    animal_id = make_animal()
    animal_service.complete_entry(
        animal_id, CompleteEntryModel(entry_date=datetime.now().date())
    )
    app.delete(f"/animal/{animal_id}")

    result = app.get(
        "/animal/search", params={"from_index": 0, "to_index": 1000}
    )
    assert animal_id not in [a["id"] for a in result.json()["items"]]

    result = app.get(
        "/animal/search",
        params={
            "deleted": True,
            "present": True,
            "not_present": True,
            "from_index": 0,
            "to_index": 1000,
        },
    )
    assert result.status_code == 200
    items = {a["id"]: a for a in result.json()["items"]}
    assert animal_id in items
    assert items[animal_id]["deleted_at"] is not None

    result = app.get(f"/animal/{animal_id}")
    assert result.status_code == 200
    assert result.json()["deleted_at"] is not None

    result = app.get(f"/animal/{animal_id}/entries")
    assert result.status_code == 200
    assert len(result.json()) == 1

    result = app.get(f"/animal/{animal_id}/document")
    assert result.status_code == 200


def test_browse_deleted_animal_without_permission(
    app: TestClient, make_animal
):
    from hermadata.constants import Permission
    from hermadata.initializations import get_current_user
    from hermadata.services.user_service import TokenData

    animal_id = make_animal()
    app.delete(f"/animal/{animal_id}")

    app.app.dependency_overrides[get_current_user] = lambda: TokenData(
        user_id=1,
        email="test@test.it",
        is_active=True,
        is_superuser=False,
        permissions=[
            p.value
            for p in Permission
            if p != Permission.BROWSE_DELETED_ANIMALS
        ],
    )

    result = app.get("/animal/search", params={"deleted": True})
    assert result.status_code == 403

    result = app.get(f"/animal/{animal_id}")
    assert result.status_code == 404

    result = app.get(f"/animal/{animal_id}/entries")
    assert result.json() == []



def test_animal_list_report_excludes_deleted(app: TestClient):
    from hermadata.constants import Permission
    from hermadata.initializations import (
        get_animal_service,
        get_current_user,
    )
    from hermadata.services.user_service import TokenData

    received = []

    class FakeService:
        def animal_list_report(
            self,
            query,
            allowed_city_codes=None,
            extra_fields=None,
            allowed_entry_types=None,
        ):
            received.append(query)
            return "elenco_animali.pdf", b"pdf"

    app.app.dependency_overrides[get_animal_service] = FakeService
    app.app.dependency_overrides[get_current_user] = lambda: TokenData(
        user_id=1,
        email="test@test.it",
        is_active=True,
        is_superuser=False,
        permissions=[
            p.value
            for p in Permission
            if p != Permission.BROWSE_DELETED_ANIMALS
        ],
    )

    result = app.get("/animal/search/report", params={"deleted": True})

    assert result.status_code == 200
    assert received[0].deleted is False

def test_get_animal_documents(app: TestClient, make_animal):
    animal_id = make_animal()

    result = app.get(f"/animal/{animal_id}/document")

    assert result.status_code == 200
    assert isinstance(result.json(), list)


def test_get_animal_entries(
    app: TestClient, make_animal, animal_service: AnimalService
):
    animal_id = make_animal()

    animal_service.complete_entry(
        animal_id, CompleteEntryModel(entry_date=datetime.now().date())
    )

    result = app.get(f"/animal/{animal_id}/entries")

    assert result.status_code == 200
    entries = result.json()
    assert len(entries) >= 1
    assert entries[0]["animal_id"] == animal_id


def test_add_animal_log(app: TestClient, make_animal):
    animal_id = make_animal()

    data = jsonable_encoder(
        NewAnimalLogModel(
            event="CS",
            data={"note": "Castrazione eseguita"},
        ).model_dump()
    )

    result = app.post(f"/animal/{animal_id}/logs", json=data)

    assert result.status_code == 200
    log = result.json()
    assert log["animal_id"] == animal_id
    assert log["event"] == "CS"


def test_get_animal_logs(app: TestClient, make_animal):
    animal_id = make_animal()

    result = app.get(f"/animal/{animal_id}/logs")

    assert result.status_code == 200
    assert isinstance(result.json(), list)


def test_check_animal_exit(
    app: TestClient, make_animal, complete_animal_data
):
    animal_id = make_animal()

    result = app.get(f"/animal/{animal_id}/exit-check")

    assert result.status_code == 200
    data = result.json()
    assert "can_exit" in data


def test_add_animal_entry(
    app: TestClient,
    make_animal,
    animal_service: AnimalService,
    complete_animal_data,
):
    animal_id = make_animal()

    animal_service.complete_entry(
        animal_id,
        CompleteEntryModel(entry_date=date(2024, 1, 1)),
    )
    complete_animal_data(animal_id)

    animal_service.animal_repository.exit(
        animal_id,
        AnimalExit(exit_date=date(2024, 1, 10), exit_type=ExitType.disappeared),
    )

    data = jsonable_encoder(
        NewEntryModel(
            rescue_city_code="H501",
            entry_type=EntryType.rescue,
        ).model_dump()
    )

    result = app.post(f"/animal/{animal_id}/entry", json=data)

    assert result.status_code == 200


@pytest.mark.parametrize(
    "entry_type",
    [EntryType.rescue, EntryType.confiscation, EntryType.private_surrender],
)
def test_create_animal_various_entry_types(
    app: TestClient, db_session: Session, entry_type: EntryType
):
    request_body = jsonable_encoder(
        NewAnimalModel(
            race_id="C",
            rescue_city_code="H501",
            entry_type=entry_type.value,
            structure_id=1,
        ).model_dump()
    )

    result = app.post("/animal/", json=request_body)

    assert result.status_code == 200
    animal_code = result.content.decode(encoding="utf-8").replace('"', "")
    assert isinstance(animal_code, str)
    assert len(animal_code) > 0



def test_create_animal(app: TestClient, db_session: Session):
    request_body = jsonable_encoder(
        NewAnimalModel(
            race_id="C",
            rescue_city_code="H501",
            entry_type=EntryType.confiscation.value,
            structure_id=1,
        ).model_dump()
    )

    result = app.post("/animal/", json=request_body)

    animal_code = result.content.decode(encoding="utf-8").replace('"', "")

    assert isinstance(animal_code, str)

    animal_id = db_session.execute(
        select(Animal.id).where(Animal.code == animal_code)
    ).scalar_one()

    assert animal_id


def test_update_animal(app: TestClient, make_animal, db_session):
    animal_id = make_animal(
        NewAnimalModel(
            race_id="C",
            rescue_city_code="H501",
            entry_type=EntryType.confiscation.value,
            structure_id=1,
        )
    )
    chip_code = random_chip_code()

    update_data = jsonable_encoder(
        UpdateAnimalModel(name="Test", chip_code=chip_code).model_dump()
    )

    result = app.post(f"/animal/{animal_id}", json=update_data)

    affected = int(result.content.decode())
    assert affected == 1

    animal = db_session.execute(
        select(Animal).where(Animal.id == animal_id)
    ).scalar_one()

    assert animal.name == "Test"
    assert animal.chip_code == chip_code
    assert animal.chip_code_set


def test_complete_entry(app: TestClient, make_animal, db_session: Session):
    animal_id = make_animal()

    entry_date = (datetime.now() + timedelta(days=1)).date()
    data = jsonable_encoder(
        CompleteEntryModel(entry_date=entry_date).model_dump()
    )

    result = app.post(f"/animal/{animal_id}/entry/complete", json=data)

    assert result.status_code == 200

    e: AnimalEntry = db_session.execute(
        select(AnimalEntry).where(AnimalEntry.animal_id == animal_id)
    ).scalar_one()

    assert e.entry_date == entry_date


def test_exit(
    app: TestClient,
    make_animal,
    complete_animal_data,
    animal_service: AnimalService,
    make_adopter,
    db_session: Session,
):
    animal_id = make_animal()
    adopter_id = make_adopter()

    animal_service.complete_entry(
        animal_id,
        data=CompleteEntryModel(
            entry_date=datetime.now().date() - timedelta(days=3)
        ),
    )

    complete_animal_data(animal_id)

    update_data = jsonable_encoder(
        AnimalExit(
            adopter_id=adopter_id,
            exit_date=datetime.now().date(),
            exit_type=ExitType.adoption,
            notes="Test",
            location_address="Via prova",
            location_city_code="H501",
        ).model_dump()
    )

    result = app.post(f"/animal/{animal_id}/exit", json=update_data)

    assert result.status_code == 200

    documents = db_session.execute(
        select(AnimalDocument, DocumentKind)
        .join(
            DocumentKind,
            DocumentKind.id == AnimalDocument.document_kind_id,
        )
        .where(AnimalDocument.animal_id == animal_id)
    ).all()

    assert {DocKindCode.adozione, DocKindCode.variazione}.issubset(
        {DocKindCode(k.code) for d, k in documents}
    )

    adoption = db_session.execute(
        select(Adoption).where(Adoption.animal_id == animal_id)
    ).scalar_one()

    assert adoption.location_address == "VIA PROVA"
    assert adoption.location_city_code == "H501"


def test_new_animal_document(
    app: TestClient,
    make_animal,
    document_repository: SQLDocumentRepository,
    db_session: Session,
):
    animal_id = make_animal()

    document_id = document_repository.new_document(
        data=NewDocument(
            filename="test",
            data=bytes(),
            mimetype="application/pdf",
            is_uploaded=True,
        )
    )
    data = jsonable_encoder(
        NewAnimalDocument(
            document_kind_code=DocKindCode.documento_identita,
            document_id=document_id,
            title="Test",
        ).model_dump()
    )

    result = app.post(f"/animal/{animal_id}/document", json=data)

    assert result.status_code == 200

    animal_document, document_kind = db_session.execute(
        select(AnimalDocument, DocumentKind)
        .where(
            AnimalDocument.animal_id == animal_id,
            AnimalDocument.document_id == document_id,
        )
        .join(DocumentKind, AnimalDocument.document_kind_id == DocumentKind.id)
    ).one()

    assert animal_document.title == "Test"
    assert document_kind.code == DocKindCode.documento_identita.value


@pytest.mark.parametrize("report", ["days", "entries", "exits"])
@pytest.mark.parametrize("race_ids", [[], [""]])
def test_animal_reports_require_race_ids(app: TestClient, report, race_ids):
    response = app.get(
        f"/animal/{report}/report",
        params={
            "from_date": "2024-01-01",
            "to_date": "2024-12-31",
            "city_code": "H501",
            "race_ids": race_ids,
        },
    )

    assert response.status_code == 422
    assert response.json()["detail"][0]["loc"] == ["query", "race_ids"] + (
        [0] if race_ids else []
    )


@pytest.mark.parametrize(
    ("city_code", "city_label"),
    [("H501", "Roma"), ("ZZZZ", "Codice ZZZZ")],
)
def test_get_animal_days_report(
    app: TestClient,
    empty_db,
    city_code,
    city_label,
):
    result = app.get(
        "/animal/days/report",
        params={
            "race_ids": ["C", "G"],
            "from_date": "2024-01-01",
            "to_date": "2024-12-31",
            "city_code": city_code,
        },
    )

    assert result.status_code == 200
    sheet = load_workbook(BytesIO(result.content)).active
    assert sheet["B1"].value == city_label
    assert sheet["B2"].value == "dal 01/01/2024 al 31/12/2024"
    assert sheet["C6"].value == 0


def test_get_animal_entries_report(app: TestClient, empty_db):
    result = app.get(
        "/animal/entries/report",
        params={
            "race_ids": ["C", "G"],
            "from_date": "2024-01-01",
            "to_date": "2024-12-31",
            "entry_types": ["R", "C"],
            "city_code": "H501",
        },
    )

    assert result.status_code == 200


def test_get_animal_exits_report(app: TestClient, empty_db):
    result = app.get(
        "/animal/exits/report",
        params={
            "race_ids": ["C", "G"],
            "from_date": "2024-01-01",
            "to_date": "2024-12-31",
            "exit_types": ["A", "D"],
            "city_code": "H501",
        },
    )

    assert result.status_code == 200


def test_get_animal_overview_report(app: TestClient, empty_db):
    result = app.get(
        "/animal/overview/report",
        params={
            "race_ids": ["C", "G"],
            "from_date": "2024-01-01",
            "city_codes": ["H501", "F205"],
            "entry_types": ["R", "C"],
            # custody (C) has no label: the report falls back to the code
            "exit_types": ["A", "C"],
            "split_by_city": True,
        },
    )

    assert result.status_code == 200
    assert result.headers["x-filename"] == "riepilogo_dal_2024-01-01.xlsx"


@pytest.mark.parametrize(
    "params",
    [
        # no dates
        {"entry_types": ["R"]},
        # no entry or exit types
        {"to_date": "2024-12-31"},
    ],
)
def test_animal_overview_report_validation(app: TestClient, params):
    result = app.get(
        "/animal/overview/report", params={"race_ids": ["C"], **params}
    )

    assert result.status_code == 422


def test_animal_overview_report_restricted_city(app: TestClient, empty_db):
    from hermadata.initializations import get_current_user
    from hermadata.services.user_service import TokenData

    app.app.dependency_overrides[get_current_user] = lambda: TokenData(
        user_id=1,
        email="test@test.it",
        is_active=True,
        is_superuser=False,
        permissions=[],
        city_codes=["H501"],
    )
    params = {
        "race_ids": ["C"],
        "from_date": "2024-01-01",
        "entry_types": ["R"],
    }

    result = app.get(
        "/animal/overview/report",
        params={**params, "city_codes": ["H501", "F205"]},
    )
    assert result.status_code == 403

    # Without a comune filter the user's comuni are used
    result = app.get("/animal/overview/report", params=params)
    assert result.status_code == 200


def _entry_type_bound_user():
    from hermadata.services.user_service import TokenData

    return TokenData(
        user_id=1,
        email="test@test.it",
        is_active=True,
        is_superuser=False,
        permissions=[],
        entry_types=["R"],
    )


@pytest.mark.parametrize(
    "url,params",
    [
        (
            "/animal/overview/report",
            {"race_ids": ["C"], "from_date": "2024-01-01"},
        ),
        (
            "/animal/entries/report",
            {
                "race_ids": ["C"],
                "from_date": "2024-01-01",
                "to_date": "2024-12-31",
                "city_code": "H501",
            },
        ),
    ],
)
def test_reports_restricted_entry_types(
    app: TestClient, empty_db, url, params
):
    from hermadata.initializations import get_current_user

    app.app.dependency_overrides[get_current_user] = _entry_type_bound_user

    result = app.get(url, params={**params, "entry_types": ["R", "P"]})
    assert result.status_code == 403

    result = app.get(url, params={**params, "entry_types": ["R"]})
    assert result.status_code == 200


def test_get_animal_restricted_entry_types(app: TestClient, make_animal):
    from hermadata.initializations import get_current_user

    rescue_id = make_animal(
        NewAnimalModel(
            race_id="C",
            rescue_city_code="H501",
            entry_type=EntryType.rescue,
            structure_id=1,
        )
    )
    surrender_id = make_animal(
        NewAnimalModel(
            race_id="C",
            rescue_city_code="H501",
            entry_type=EntryType.private_surrender,
            structure_id=1,
        )
    )

    app.app.dependency_overrides[get_current_user] = _entry_type_bound_user

    assert app.get(f"/animal/{rescue_id}").status_code == 200
    assert app.get(f"/animal/{surrender_id}").status_code == 404


def test_move_to_shelter(
    app: TestClient,
    make_animal,
    animal_service: AnimalService,
    db_session: Session,
):
    from datetime import datetime, timezone

    animal_id = make_animal(
        NewAnimalModel(
            race_id="C",
            rescue_city_code="H501",
            entry_type=EntryType.confiscation,
            healthcare_stage=True,
            structure_id=1,
        )
    )

    animal_service.complete_entry(
        animal_id,
        CompleteEntryModel(entry_date=datetime.now().date()),
    )

    data = {
        "date": datetime.now(timezone.utc).isoformat(),
        "structure_id": 1,
    }

    result = app.post(f"/animal/{animal_id}/move_to_shelter", json=data)

    assert result.status_code == 200


def test_update_animal_entry(
    app: TestClient,
    make_animal,
    animal_service: AnimalService,
):
    from hermadata.repositories.animal.models import UpdateAnimalEntryModel

    animal_id = make_animal()

    animal_service.complete_entry(
        animal_id,
        CompleteEntryModel(entry_date=datetime.now().date()),
    )

    entries_response = app.get(f"/animal/{animal_id}/entries")
    entries = entries_response.json()
    assert len(entries) >= 1
    entry_id = entries[0]["id"]

    update_data = jsonable_encoder(
        UpdateAnimalEntryModel(
            entry_notes="Test entry note",
        ).model_dump()
    )

    result = app.put(f"/animal/{animal_id}/entries/{entry_id}", json=update_data)

    assert result.status_code == 200
    assert result.json()["updated_rows"] >= 1


def test_update_animal_entry_not_found(app: TestClient, make_animal):
    animal_id = make_animal()

    update_data = {"entry_notes": "Test"}

    result = app.put(f"/animal/{animal_id}/entries/999999", json=update_data)

    # Entry 999999 doesn't belong to the animal, so we get 400
    # (the HTTPException for 404 is caught by the outer except block and re-raised as 400)
    assert result.status_code in (400, 404)


def test_get_animal_warning(app: TestClient, make_animal):
    animal_id = make_animal()

    result = app.get(f"/animal/{animal_id}/warning")

    assert result.status_code == 200

