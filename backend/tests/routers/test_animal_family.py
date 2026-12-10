import pytest
from fastapi.testclient import TestClient
from sqlalchemy import update
from sqlalchemy.orm import Session

from hermadata.constants import EntryType, Permission
from hermadata.database.models import Animal
from hermadata.initializations import get_current_user
from hermadata.repositories.animal.models import NewAnimalModel
from hermadata.services.user_service import TokenData


@pytest.fixture(autouse=True)
def rollback_family_changes(db_session: Session):
    transaction = db_session.begin_nested()
    try:
        yield
    finally:
        transaction.rollback()


def test_family_links_follow_parent_changes(app: TestClient, make_animal):
    child, sibling, half_sibling, mother, father = (
        make_animal() for _ in range(5)
    )
    child_url = f"/animal/{child}/family"
    parent_links = {"mother_id": mother, "father_id": father}

    for animal in (child, sibling):
        assert (
            app.patch(
                f"/animal/{animal}/family", json=parent_links
            ).status_code
            == 204
        )
    assert (
        app.patch(
            f"/animal/{half_sibling}/family", json={"mother_id": mother}
        ).status_code
        == 204
    )

    family = app.get(child_url).json()
    assert family["mother"]["id"] == mother
    assert family["father"]["id"] == father
    assert sorted(animal["id"] for animal in family["siblings"]) == [
        sibling,
        half_sibling,
    ]
    children = app.get(f"/animal/{mother}/family").json()["children"]
    assert sorted(animal["id"] for animal in children) == [
        child,
        sibling,
        half_sibling,
    ]

    assert app.delete(f"/animal/{mother}").status_code == 204
    assert app.get(child_url).json()["mother"] is None
    assert app.post(f"/animal/{mother}/restore").status_code == 204
    assert app.get(child_url).json()["mother"]["id"] == mother

    assert app.patch(child_url, json={"mother_id": None}).status_code == 204
    family = app.get(child_url).json()
    assert family["mother"] is None
    assert family["father"]["id"] == father
    assert [animal["id"] for animal in family["siblings"]] == [sibling]

    replacement = make_animal()
    assert (
        app.patch(child_url, json={"father_id": replacement}).status_code
        == 204
    )
    assert app.get(child_url).json()["father"]["id"] == replacement
    assert app.get(child_url).json()["siblings"] == []


def test_family_rejects_invalid_parents(app: TestClient, make_animal):
    child, parent, grandparent = (make_animal() for _ in range(3))
    cat = make_animal(
        NewAnimalModel(
            race_id="G",
            rescue_city_code="H501",
            entry_type=EntryType.rescue,
            structure_id=1,
        )
    )
    child_url = f"/animal/{child}/family"

    for payload in (
        {"mother_id": child},
        {"mother_id": cat},
        {"mother_id": parent, "father_id": parent},
    ):
        assert app.patch(child_url, json=payload).status_code == 422

    assert app.patch(child_url, json={"mother_id": parent}).status_code == 204
    assert (
        app.patch(
            f"/animal/{parent}/family", json={"father_id": grandparent}
        ).status_code
        == 204
    )
    assert (
        app.patch(
            f"/animal/{grandparent}/family", json={"mother_id": child}
        ).status_code
        == 422
    )


def test_family_respects_city_scope_and_edit_permission(
    app: TestClient, make_animal
):
    child, visible_parent = make_animal(), make_animal()
    hidden_parent = make_animal(
        NewAnimalModel(
            race_id="C",
            rescue_city_code="F205",
            entry_type=EntryType.rescue,
            structure_id=1,
        )
    )
    url = f"/animal/{child}/family"
    assert app.patch(url, json={"mother_id": hidden_parent}).status_code == 204

    visible_code = app.get(f"/animal/{visible_parent}").json()["code"]
    hidden_code = app.get(f"/animal/{hidden_parent}").json()["code"]

    user = TokenData(
        user_id=1,
        email="test@test.it",
        is_active=True,
        is_superuser=False,
        permissions=[
            Permission.EDIT_ANIMAL,
            Permission.BROWSE_PRESENT_ANIMALS,
        ],
        city_codes=["H501"],
    )
    app.app.dependency_overrides[get_current_user] = lambda: user

    family = app.get(url).json()
    assert family["mother"] is None
    assert family["mother_hidden"] is True
    assert family["father_hidden"] is False
    # A parent the user cannot see must not be silently replaced or removed.
    for payload in ({"mother_id": visible_parent}, {"mother_id": None}):
        assert app.patch(url, json=payload).status_code == 422
    assert app.get(f"/animal/{hidden_parent}/family").status_code == 404
    assert app.patch(url, json={"father_id": hidden_parent}).status_code == 422
    for term, expected in (
        (visible_code, [visible_parent]),
        (hidden_code, []),
    ):
        results = app.get(f"{url}/candidates", params={"term": term})
        assert results.status_code == 200
        assert [row["id"] for row in results.json()] == expected

    user.permissions = []
    assert app.get(url).status_code == 200
    assert app.patch(url, json={"mother_id": None}).status_code == 403


@pytest.mark.parametrize(
    ("field", "sex", "message"),
    [
        ("mother_id", 0, "Un maschio non può essere registrato come madre"),
        ("father_id", 1, "Una femmina non può essere registrata come padre"),
    ],
)
def test_family_rejects_conflicting_parent_sex(
    app: TestClient, make_animal, db_session: Session, field, sex, message
):
    child, parent = make_animal(), make_animal()
    db_session.execute(
        update(Animal).where(Animal.id == parent).values(sex=sex)
    )
    result = app.patch(f"/animal/{child}/family", json={field: parent})
    assert result.status_code == 422
    assert result.json()["detail"] == message

    db_session.execute(
        update(Animal).where(Animal.id == parent).values(sex=1 - sex)
    )
    assert (
        app.patch(f"/animal/{child}/family", json={field: parent}).status_code
        == 204
    )


def test_family_hides_siblings_through_hidden_parent(
    app: TestClient, make_animal
):
    child, sibling = make_animal(), make_animal()
    hidden_parent = make_animal(
        NewAnimalModel(
            race_id="C",
            rescue_city_code="F205",
            entry_type=EntryType.rescue,
            structure_id=1,
        )
    )
    for animal in (child, sibling):
        assert (
            app.patch(
                f"/animal/{animal}/family", json={"mother_id": hidden_parent}
            ).status_code
            == 204
        )
    app.app.dependency_overrides[get_current_user] = lambda: TokenData(
        user_id=1,
        email="test@test.it",
        is_active=True,
        is_superuser=False,
        permissions=[Permission.BROWSE_PRESENT_ANIMALS],
        city_codes=["H501"],
    )
    family = app.get(f"/animal/{child}/family").json()
    assert family["mother_hidden"] is True
    assert family["siblings"] == []


@pytest.mark.parametrize(
    ("field", "conflicting_sex"), [("mother_id", 0), ("father_id", 1)]
)
def test_sex_change_cannot_contradict_parent_role(
    app: TestClient, make_animal, field, conflicting_sex
):
    child, parent = make_animal(), make_animal()
    assert (
        app.patch(f"/animal/{child}/family", json={field: parent}).status_code
        == 204
    )

    result = app.post(f"/animal/{parent}", json={"sex": conflicting_sex})
    assert result.status_code == 400
    assert "genitore" in result.json()["detail"]
    assert app.get(f"/animal/{parent}").json()["sex"] is None

    assert (
        app.post(
            f"/animal/{parent}", json={"sex": 1 - conflicting_sex}
        ).status_code
        == 200
    )

    # Once the link is gone the sex can change freely.
    assert (
        app.patch(f"/animal/{child}/family", json={field: None}).status_code
        == 204
    )
    assert (
        app.post(
            f"/animal/{parent}", json={"sex": conflicting_sex}
        ).status_code
        == 200
    )
