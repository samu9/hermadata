from datetime import datetime

from hermadata.database.models import Animal
from hermadata.initializations import get_current_user
from hermadata.services.health_booklet_service import HealthBookletService
from hermadata.services.user_service import TokenData


def url(animal_id, activity_id=None):
    base = f"/animal/{animal_id}/health-activities"
    return base if activity_id is None else f"{base}/{activity_id}"


def upload(app, name="certificato.pdf") -> int:
    response = app.post(
        "/document", files={"doc": (name, b"%PDF-1.4 test", "application/pdf")}
    )
    assert response.status_code == 200
    return response.json()


def vaccine(vet_id=None, **extra):
    return {
        "category": "VAC",
        "activity_date": "2026-03-01",
        "description": "Polivalente",
        "vet_id": vet_id,
        "vaccine_batch": " L123 ",
        "next_due_date": "2027-03-01",
        **extra,
    }


def as_user(app, permissions):
    app.app.dependency_overrides[get_current_user] = lambda: TokenData(
        user_id=1,
        email="operator@test.it",
        is_active=True,
        is_superuser=False,
        role="operator",
        permissions=permissions,
    )


def test_old_payload_defaults_to_other(app, make_animal):
    animal_id = make_animal()
    created = app.post(
        url(animal_id),
        json={"activity_date": "2026-01-01", "description": "Bagno"},
    ).json()
    assert created["category"] == "ALT"
    assert created["vet_id"] is None
    assert created["documents"] == []


def test_vaccine_with_vet(app, make_animal, make_vet):
    animal_id, vet_id = make_animal(), make_vet()
    created = app.post(url(animal_id), json=vaccine(vet_id))
    assert created.status_code == 201
    body = created.json()
    assert body["category"] == "VAC"
    assert body["vet_id"] == vet_id
    assert body["vet_name"] == "Veterinario (Mario Rossi)"
    assert body["vaccine_batch"] == "L123"
    assert body["next_due_date"] == "2027-03-01"


def test_category_fields_are_dropped(app, make_animal, make_vet):
    animal_id, vet_id = make_animal(), make_vet()
    visit = app.post(
        url(animal_id), json={**vaccine(vet_id), "category": "VIS"}
    ).json()
    assert visit["vet_id"] == vet_id
    assert visit["vaccine_batch"] is None
    assert visit["next_due_date"] is None

    other = app.put(
        url(animal_id, visit["id"]),
        json={**vaccine(vet_id), "category": "ALT"},
    ).json()
    assert other["vet_id"] is None
    assert other["vet_name"] is None


def test_invalid_vet_and_booster(app, make_animal):
    animal_id = make_animal()
    assert app.post(url(animal_id), json=vaccine(99999999)).status_code == 422
    assert (
        app.post(
            url(animal_id), json=vaccine(next_due_date="2026-01-01")
        ).status_code
        == 422
    )
    assert (
        app.post(url(animal_id), json=vaccine(category="XXX")).status_code
        == 422
    )


def test_filter_by_category(app, make_animal):
    animal_id = make_animal()
    ids = {
        category: app.post(
            url(animal_id), json={**vaccine(), "category": category}
        ).json()["id"]
        for category in ["VAC", "VIS", "ALT"]
    }
    only_vaccines = app.get(url(animal_id), params={"category": "VAC"}).json()
    assert [a["id"] for a in only_vaccines] == [ids["VAC"]]
    two = app.get(url(animal_id), params={"category": ["VIS", "ALT"]}).json()
    assert {a["id"] for a in two} == {ids["VIS"], ids["ALT"]}


def test_documents(app, make_animal):
    animal_id = make_animal()
    activity = app.post(url(animal_id), json=vaccine()).json()
    document_id = upload(app)

    attached = app.post(
        f"{url(animal_id, activity['id'])}/documents",
        json={"document_id": document_id},
    )
    assert attached.status_code == 201
    [doc] = attached.json()["documents"]
    assert doc["document_id"] == document_id
    assert doc["filename"] == "certificato.pdf"
    assert app.get(url(animal_id)).json()[0]["documents"] == [doc]

    # Readers of the register open the document without the generic
    # download permission
    as_user(app, ["BHA"])
    opened = app.get(f"{url(animal_id, activity['id'])}/documents/{doc['id']}")
    assert opened.status_code == 200
    assert opened.json()["url"]

    as_user(app, ["BHA", "EHA"])
    detached = app.delete(
        f"{url(animal_id, activity['id'])}/documents/{doc['id']}"
    )
    assert detached.status_code == 200
    assert detached.json()["documents"] == []
    assert (
        app.get(
            f"{url(animal_id, activity['id'])}/documents/{doc['id']}"
        ).status_code
        == 404
    )


def test_documents_are_scoped_to_the_activity(app, make_animal):
    animal_id, other_id = make_animal(), make_animal()
    activity = app.post(url(animal_id), json=vaccine()).json()
    other = app.post(url(other_id), json=vaccine()).json()
    link = app.post(
        f"{url(animal_id, activity['id'])}/documents",
        json={"document_id": upload(app)},
    ).json()["documents"][0]
    assert (
        app.get(
            f"{url(other_id, other['id'])}/documents/{link['id']}"
        ).status_code
        == 404
    )
    assert (
        app.post(
            f"{url(animal_id, activity['id'])}/documents",
            json={"document_id": 99999999},
        ).status_code
        == 404
    )


def test_attach_needs_create_or_edit(app, make_animal):
    animal_id = make_animal()
    activity = app.post(url(animal_id), json=vaccine()).json()
    endpoint = f"{url(animal_id, activity['id'])}/documents"
    document_id = upload(app)
    as_user(app, ["BHA", "DHA"])
    assert (
        app.post(endpoint, json={"document_id": document_id}).status_code
        == 403
    )
    as_user(app, ["CHA"])
    assert (
        app.post(endpoint, json={"document_id": document_id}).status_code
        == 201
    )


def test_vet_options(app, make_vet):
    vet_id = make_vet()
    as_user(app, ["CHA"])
    options = app.get("/health-activities/vets", params={"q": "ross"})
    assert options.status_code == 200
    assert {"id": vet_id, "label": "Veterinario (Mario Rossi)"} in (
        options.json()
    )
    as_user(app, ["BHA"])
    assert app.get("/health-activities/vets").status_code == 403


def test_booklet_sections(app, make_animal, make_vet, monkeypatch):
    animal_id, vet_id = make_animal(), make_vet()
    app.post(url(animal_id), json=vaccine(vet_id))
    app.post(
        url(animal_id),
        json={**vaccine(vet_id), "category": "VIS", "description": "Esito"},
    )
    app.post(
        url(animal_id),
        json={
            "category": "ALT",
            "activity_date": "2026-01-01",
            "description": "Antiparassitario",
        },
    )
    later = app.post(
        url(animal_id), json=vaccine(activity_date="2026-04-01")
    ).json()
    app.post(
        f"{url(animal_id, later['id'])}/documents",
        json={"document_id": upload(app, "lotto.jpg")},
    )

    captured = {}
    original = HealthBookletService.get_variables

    def capture(service, animal_id):
        captured["variables"] = original(service, animal_id)
        return captured["variables"]

    monkeypatch.setattr(HealthBookletService, "get_variables", capture)

    response = app.get(f"/animal/{animal_id}/health-booklet")
    assert response.status_code == 200
    assert response.headers["content-type"] == "application/pdf"
    assert response.content.startswith(b"%PDF")
    assert response.headers["x-filename"].startswith("libretto_sanitario_")

    variables = captured["variables"]
    # Chronological order, oldest first
    assert [v.date for v in variables.vaccines] == [
        v.date for v in sorted(variables.vaccines, key=lambda v: v.date)
    ]
    assert len(variables.vaccines) == 2
    assert variables.vaccines[0].vet == "Veterinario (Mario Rossi)"
    assert variables.vaccines[0].batch == "L123"
    assert variables.vaccines[1].attachments == ["lotto.jpg"]
    assert [v.description for v in variables.visits] == ["Esito"]
    assert [o.description for o in variables.others] == ["Antiparassitario"]


def test_booklet_permission(app, make_animal):
    animal_id = make_animal()
    as_user(app, ["CHA"])
    assert app.get(f"/animal/{animal_id}/health-booklet").status_code == 403


def test_vet_activities(app, make_animal, make_vet, db_session):
    vet_id, other_vet = make_vet(), make_vet()
    animal_id, deleted_id = make_animal(), make_animal()
    old = app.post(
        url(animal_id), json=vaccine(vet_id, activity_date="2026-01-01")
    ).json()
    visit = app.post(
        url(animal_id),
        json={**vaccine(vet_id), "category": "VIS", "description": "Esito"},
    ).json()
    app.post(url(animal_id), json=vaccine(other_vet))
    app.post(url(deleted_id), json=vaccine(vet_id))
    removed = app.post(url(animal_id), json=vaccine(vet_id)).json()
    app.delete(url(animal_id, removed["id"]))
    db_session.get(Animal, deleted_id).deleted_at = datetime.utcnow()
    db_session.flush()

    events = app.get(f"/vet/{vet_id}/health-activities")
    assert events.status_code == 200
    assert [e["id"] for e in events.json()] == [visit["id"], old["id"]]
    animal = db_session.get(Animal, animal_id)
    assert events.json()[0]["animal_code"] == animal.code
    assert events.json()[0]["animal_id"] == animal_id

    vaccines = app.get(
        f"/vet/{vet_id}/health-activities", params={"category": "VAC"}
    ).json()
    assert [e["id"] for e in vaccines] == [old["id"]]
    assert app.get("/vet/99999999/health-activities").status_code == 404


def test_vet_activities_permissions(app, make_vet):
    vet_id = make_vet()
    for permissions in (["BAV"], ["BHA"]):
        as_user(app, permissions)
        assert app.get(f"/vet/{vet_id}/health-activities").status_code == 403
    as_user(app, ["BAV", "BHA"])
    assert app.get(f"/vet/{vet_id}/health-activities").status_code == 200
