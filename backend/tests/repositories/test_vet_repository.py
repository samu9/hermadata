from datetime import date
from decimal import Decimal

import pytest
from pydantic import ValidationError
from sqlalchemy import select
from sqlalchemy.orm import Session

from hermadata.database.models import Vet
from hermadata.repositories.vet_repository import (
    NewVetDocument,
    SearchVetQuery,
    SQLVetRepository,
    VetDocumentNotFoundException,
    VetModel,
    VetNotFoundException,
)


def test_vet_repository_create(
    db_session: Session, vet_repository: SQLVetRepository
):
    data = VetModel(business_name="Veterinario 1", fiscal_code="1234567890A")

    result = vet_repository.create(data)

    check = db_session.execute(
        select(Vet).where(Vet.id == result.id)
    ).scalar_one()

    assert check.business_name == "Veterinario 1"
    assert check.fiscal_code == "1234567890A"


def test_vet_search(vet_repository: SQLVetRepository):
    vet_repository.create(
        VetModel(
            business_name="Clinica Test",
            fiscal_code="11111111111",
            name="Anna",
            surname="Verdi",
        )
    )

    result = vet_repository.search(SearchVetQuery(fiscal_code="11111111111"))

    assert result.total >= 1
    assert any(v.fiscal_code == "11111111111" for v in result.items)


def test_vet_search_no_results(vet_repository: SQLVetRepository):
    result = vet_repository.search(SearchVetQuery(fiscal_code="99999999999"))

    assert result.total == 0
    assert result.items == []


@pytest.mark.parametrize(
    "business_name,fiscal_code,name,surname",
    [
        ("Studio A", "11122233344", "Mario", "Rossi"),
        ("Clinica B", "55566677788", "Luigi", "Bianchi"),
    ],
)
def test_create_vet_parametric(
    vet_repository: SQLVetRepository,
    business_name: str,
    fiscal_code: str,
    name: str,
    surname: str,
):
    data = VetModel(
        business_name=business_name,
        fiscal_code=fiscal_code,
        name=name,
        surname=surname,
    )
    result = vet_repository.create(data)

    assert result.id is not None
    assert result.business_name == business_name
    assert result.fiscal_code == fiscal_code


def _upload(document_repository) -> int:
    from hermadata.repositories.document_repository import NewDocument

    return document_repository.new_document(
        NewDocument(
            filename="fattura.pdf",
            data=b"%PDF",
            mimetype="application/pdf",
            is_uploaded=True,
        )
    )


def test_vet_free_text_search(vet_repository: SQLVetRepository):
    vet_repository.create(
        VetModel(
            business_name="Ambulatorio Zampe Felici",
            fiscal_code="01234567890",
            name="Giulia",
            surname="Neri",
            phone="0401234567",
        )
    )
    vet_repository.create(
        VetModel(business_name="Clinica Altra", fiscal_code="09876543210")
    )

    for q in ["zampe", "neri giulia", "0401234", "01234567890"]:
        result = vet_repository.search(SearchVetQuery(q=q))
        assert [v.business_name for v in result.items] == [
            "Ambulatorio Zampe Felici"
        ], q

    by_name = vet_repository.search(SearchVetQuery(business_name="Altra"))
    assert [v.business_name for v in by_name.items] == ["Clinica Altra"]


def test_vet_update_and_profile(
    vet_repository: SQLVetRepository, document_repository
):
    vet = vet_repository.create(
        VetModel(business_name="Studio", fiscal_code="11111111111")
    )
    vet_repository.update(
        vet.id,
        VetModel(
            business_name="Studio Nuovo",
            fiscal_code="11111111111",
            phone="040 123",
            email="studio@example.com",
            address="Via Roma 1",
            city_code="L424",
            notes="",
        ),
    )

    for kind, amount, causal in [
        ("F", Decimal("120.50"), "Sterilizzazione"),
        ("F", Decimal("30"), "Visita"),
        ("A", None, None),
    ]:
        vet_repository.add_document(
            vet.id,
            NewVetDocument(
                document_id=_upload(document_repository),
                kind=kind,
                document_date=date(2026, 3, 1),
                amount=amount,
                causal=causal,
            ),
        )

    profile = vet_repository.get_profile(vet.id)
    assert profile.business_name == "Studio Nuovo"
    assert profile.email == "studio@example.com"
    assert profile.notes is None
    assert profile.city_name is not None
    assert profile.documents_count == 3
    assert profile.invoices_count == 2
    assert profile.invoices_total == Decimal("150.50")


def test_vet_documents_list_and_soft_delete(
    vet_repository: SQLVetRepository, document_repository
):
    vet = vet_repository.create(
        VetModel(business_name="Studio", fiscal_code="22222222222")
    )
    older = vet_repository.add_document(
        vet.id,
        NewVetDocument(
            document_id=_upload(document_repository),
            kind="A",
            document_date=date(2026, 1, 1),
            description="Convenzione",
        ),
    )
    newer = vet_repository.add_document(
        vet.id,
        NewVetDocument(
            document_id=_upload(document_repository),
            kind="F",
            document_date=date(2026, 2, 1),
            amount=Decimal("10"),
            causal="Vaccino",
        ),
    )
    assert newer.filename == "fattura.pdf"

    docs = vet_repository.get_documents(vet.id)
    assert [d.id for d in docs] == [newer.id, older.id]
    assert docs[1].description == "Convenzione"

    vet_repository.soft_delete_document(vet.id, newer.id)
    assert [d.id for d in vet_repository.get_documents(vet.id)] == [older.id]

    with pytest.raises(VetDocumentNotFoundException):
        vet_repository.soft_delete_document(vet.id, newer.id)


@pytest.mark.parametrize(
    "payload",
    [
        {"kind": "F", "causal": "Visita"},
        {"kind": "F", "amount": "10"},
        {"kind": "F", "amount": "-1", "causal": "Visita"},
        {"kind": "A", "amount": "10"},
        {"kind": "A", "causal": "Visita"},
        {"kind": "X"},
    ],
)
def test_new_vet_document_validation(payload: dict):
    with pytest.raises(ValidationError):
        NewVetDocument(
            document_id=1, document_date=date(2026, 1, 1), **payload
        )


def test_vet_not_found(vet_repository: SQLVetRepository):
    with pytest.raises(VetNotFoundException):
        vet_repository.get_profile(999999)
