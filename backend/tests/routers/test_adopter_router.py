import json
from datetime import date

import pytest
from fastapi.encoders import jsonable_encoder
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from hermadata.database.models import Adopter
from hermadata.models import PaginationResult
from hermadata.repositories.adopter_repository import (
    AdopterModel,
    IDDocumentType,
)
from hermadata.services.adopter_service import NewAdopterRequest


@pytest.mark.parametrize("document_type", ["id", "pa", "ps"])
def test_new_adopter(
    app: TestClient,
    db_session: Session,
    document_type: str,
):
    data = NewAdopterRequest(
        name="Mario",
        surname="Rossi",
        fiscal_code="RSSMRA80A01H501U",
        document_type=IDDocumentType(document_type),
        document_number="AA12345BB",
        document_release_date=date(2022, 1, 9),
        document_issuer="Comune di Roma",
        residence_city_code="H501",
        phone="123456789",
    )

    json_data = jsonable_encoder(data.model_dump())
    response = app.post("/adopter/", json=json_data)

    assert response.status_code == 200

    content = json.loads(response.content)

    parsed = AdopterModel.model_validate(content)

    assert parsed.fiscal_code == data.fiscal_code.upper()
    assert content["document_type"] == document_type
    assert parsed.document_number == data.document_number
    assert content["document_release_date"] == "2022-01-09"

    stored = db_session.execute(
        select(Adopter).where(Adopter.id == parsed.id)
    ).scalar_one()

    assert stored.name == data.name.upper()
    assert stored.surname == data.surname.upper()
    assert stored.document_type == document_type
    assert stored.document_number == data.document_number
    assert stored.document_release_date == data.document_release_date
    assert stored.document_issuer == "Comune di Roma"

    url = f"/adopter/{parsed.id}"
    response = app.get(url)
    assert response.status_code == 200
    assert response.json()["document_release_date"] == "2022-01-09"
    assert response.json()["document_issuer"] == "Comune di Roma"

    del json_data["document_release_date"]
    del json_data["document_issuer"]
    response = app.put(url, json=json_data)
    assert response.status_code == 200
    assert response.json()["document_release_date"] == "2022-01-09"
    assert response.json()["document_issuer"] == "Comune di Roma"

    json_data["document_release_date"] = None
    json_data["document_issuer"] = " Questura di Lucca "
    response = app.put(url, json=json_data)
    assert response.status_code == 200
    assert response.json()["document_release_date"] is None
    assert response.json()["document_issuer"] == "Questura di Lucca"

    json_data["document_issuer"] = None
    response = app.put(url, json=json_data)
    assert response.status_code == 200
    assert response.json()["document_issuer"] is None


def test_search_adopter(
    app: TestClient,
    make_adopter,
    db_session: Session,
):
    adopter_id = make_adopter()

    response = app.get("/adopter/", params={})
    assert response.status_code == 200

    content = json.loads(response.content)

    parsed = PaginationResult[AdopterModel].model_validate(content)

    stored = db_session.execute(
        select(Adopter).where(Adopter.id == adopter_id)
    ).scalar_one()

    m = AdopterModel.model_validate(stored, from_attributes=True)

    assert m in parsed.items


def test_adopter_profile_endpoints(app: TestClient, make_adopter):
    adopter_id = make_adopter()

    profile = app.get(f"/adopter/{adopter_id}/profile")
    assert profile.status_code == 200
    content = profile.json()
    assert content["id"] == adopter_id
    assert content["residence_city_name"]
    assert content["adoptions_count"] == 0

    assert app.get(f"/adopter/{adopter_id}/adoptions").json() == []
    assert app.get(f"/adopter/{adopter_id}/documents").json() == []

    activity = app.get(f"/adopter/{adopter_id}/activity").json()
    assert [a["kind"] for a in activity] == ["adopter_created"]


def test_adopter_profile_not_found(app: TestClient):
    assert app.get("/adopter/999999999/profile").status_code == 404
    assert app.get("/adopter/999999999/activity").status_code == 404
    assert app.get("/adopter/999999999").status_code == 404


def test_adopter_free_text_search(app: TestClient, make_adopter):
    make_adopter()

    response = app.get("/adopter/search", params={"q": "rossi mario"})
    assert response.status_code == 200
    content = response.json()
    assert content["total"] >= 1
    assert {"adoptions_count", "active_adoptions_count", "province"} <= set(
        content["items"][0]
    )
