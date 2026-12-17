from fastapi.testclient import TestClient

from hermadata.repositories.vet_repository import VetModel


def test_create_vet(app: TestClient):
    data = {
        "business_name": "Studio Veterinario Test",
        "fiscal_code": "12345678901",
        "name": "Luigi",
        "surname": "Bianchi",
    }

    result = app.post("/vet", json=data)

    assert result.status_code == 200
    vet = result.json()
    assert vet["business_name"] == data["business_name"]
    assert vet["fiscal_code"] == data["fiscal_code"]
    assert "id" in vet


def test_search_vet(app: TestClient, make_vet):
    vet_id = make_vet()

    result = app.get("/vet/search", params={"fiscal_code": "12345678912"})

    assert result.status_code == 200
    data = result.json()
    assert "items" in data
    assert "total" in data
    assert data["total"] >= 1


def test_search_vet_by_business_name(app: TestClient, make_vet):
    make_vet()

    result = app.get("/vet/search", params={"business_name": "Veterinario"})

    assert result.status_code == 200
    data = result.json()
    assert "items" in data
    assert data["total"] >= 0


def _client_with_permissions(db_session, permissions: list[str]):
    from hermadata.dependancies import get_db_session
    from hermadata.initializations import get_current_user
    from hermadata.main import build_app
    from hermadata.services.user_service import TokenData

    def session_override():
        yield db_session

    app = build_app()
    app.dependency_overrides[get_db_session] = session_override
    app.dependency_overrides[get_current_user] = lambda: TokenData(
        user_id=2,
        email="op@test.it",
        is_active=True,
        is_superuser=False,
        role="operator",
        permissions=permissions,
    )
    return TestClient(app)


def _upload(app: TestClient) -> int:
    response = app.post(
        "/document",
        files={"doc": ("fattura.pdf", b"%PDF", "application/pdf")},
    )
    assert response.status_code == 200
    return response.json()


def test_vet_profile_documents_flow(app: TestClient, make_vet):
    vet_id = make_vet()

    response = app.put(
        f"/vet/{vet_id}",
        json={
            "business_name": "Clinica Rinnovata",
            "fiscal_code": "12345678912",
            "phone": "040123456",
            "email": "clinica@example.com",
        },
    )
    assert response.status_code == 200
    assert response.json()["business_name"] == "Clinica Rinnovata"

    invoice = app.post(
        f"/vet/{vet_id}/documents",
        json={
            "document_id": _upload(app),
            "kind": "F",
            "document_date": "2026-05-04",
            "amount": "89.90",
            "causal": "Visita di controllo",
        },
    )
    assert invoice.status_code == 200, invoice.text
    other = app.post(
        f"/vet/{vet_id}/documents",
        json={
            "document_id": _upload(app),
            "kind": "A",
            "document_date": "2026-05-01",
            "description": "Contratto",
        },
    )
    assert other.status_code == 200, other.text

    bad = app.post(
        f"/vet/{vet_id}/documents",
        json={
            "document_id": _upload(app),
            "kind": "F",
            "document_date": "2026-05-01",
        },
    )
    assert bad.status_code == 422

    docs = app.get(f"/vet/{vet_id}/documents").json()
    assert [d["kind"] for d in docs] == ["F", "A"]
    assert docs[0]["causal"] == "Visita di controllo"

    profile = app.get(f"/vet/{vet_id}/profile").json()
    assert profile["documents_count"] == 2
    assert profile["invoices_count"] == 1
    assert float(profile["invoices_total"]) == 89.90

    response = app.delete(f"/vet/{vet_id}/documents/{invoice.json()['id']}")
    assert response.status_code == 200
    assert len(app.get(f"/vet/{vet_id}/documents").json()) == 1

    assert app.get("/vet/999999/profile").status_code == 404


def test_vet_permissions(db_session, make_vet):
    vet_id = make_vet()
    browse_only = _client_with_permissions(db_session, ["BAV"])

    assert browse_only.get(f"/vet/{vet_id}/profile").status_code == 200
    assert browse_only.get(f"/vet/{vet_id}/documents").status_code == 200
    assert (
        browse_only.put(
            f"/vet/{vet_id}",
            json={"business_name": "X", "fiscal_code": "12345678912"},
        ).status_code
        == 403
    )
    assert (
        browse_only.post(
            f"/vet/{vet_id}/documents",
            json={
                "document_id": 1,
                "kind": "A",
                "document_date": "2026-01-01",
            },
        ).status_code
        == 403
    )

    nobody = _client_with_permissions(db_session, [])
    assert nobody.get(f"/vet/{vet_id}/profile").status_code == 403
    assert nobody.get("/vet/search").status_code == 403
