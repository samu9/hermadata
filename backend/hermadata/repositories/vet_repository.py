from datetime import date, datetime
from decimal import Decimal
from typing import Annotated

from pydantic import (
    BaseModel,
    ConfigDict,
    EmailStr,
    Field,
    StringConstraints,
    model_validator,
)
from sqlalchemy import func, insert, or_, select, update

from hermadata.constants import VetDocumentKind
from hermadata.database.models import (
    Comune,
    Document,
    Vet,
    VetDocument,
    VetServiceRecord,
)
from hermadata.models import PaginationResult, SearchQuery
from hermadata.repositories import SQLBaseRepository
from hermadata.repositories.animal.models import WhereClauseMapItem
from hermadata.time_utils import get_now

OptionalText = (
    Annotated[str, StringConstraints(strip_whitespace=True, max_length=255)]
    | None
)


class VetNotFoundException(Exception):
    pass


class VetDocumentNotFoundException(Exception):
    pass


def _empty_to_none(data):
    """Blank optional strings from the forms are stored as NULL."""
    if isinstance(data, dict):
        return {
            k: (None if isinstance(v, str) and not v.strip() else v)
            for k, v in data.items()
        }
    return data


class VetModel(BaseModel):
    id: int | None = None
    business_name: Annotated[
        str, StringConstraints(strip_whitespace=True, max_length=100)
    ]
    fiscal_code: Annotated[
        str,
        StringConstraints(strip_whitespace=True, to_upper=True, max_length=16),
    ]
    name: OptionalText = None
    surname: OptionalText = None
    phone: (
        Annotated[
            str,
            StringConstraints(strip_whitespace=True, pattern=r"^[\d\+\. ]+$"),
        ]
        | None
    ) = None
    email: EmailStr | None = None
    address: OptionalText = None
    city_code: str | None = None
    notes: str | None = None

    _blank = model_validator(mode="before")(_empty_to_none)


class VetSearchResult(VetModel):
    city: str | None = None
    province: str | None = None
    documents_count: int = 0
    created_at: datetime | None = None


class VetProfile(VetModel):
    city_name: str | None = None
    province: str | None = None
    documents_count: int = 0
    invoices_count: int = 0
    invoices_total: Decimal = Decimal("0")
    created_at: datetime | None = None
    updated_at: datetime | None = None


def _free_text_clause(value: str) -> list:
    """Every whitespace-separated token must match at least one field."""
    return [
        or_(
            Vet.business_name.contains(token, autoescape=True),
            Vet.name.contains(token, autoescape=True),
            Vet.surname.contains(token, autoescape=True),
            Vet.fiscal_code.contains(token, autoescape=True),
            Vet.phone.contains(token, autoescape=True),
            Comune.name.startswith(token, autoescape=True),
        )
        for token in value.split()
    ]


def _documents_count(*extra):
    return (
        select(func.count(VetDocument.id))
        .where(
            VetDocument.vet_id == Vet.id,
            VetDocument.deleted_at.is_(None),
            *extra,
        )
        .correlate(Vet)
        .scalar_subquery()
    )


class SearchVetQuery(SearchQuery):
    q: str | None = None
    fiscal_code: str | None = None
    business_name: str | None = None

    _where_clause_map: dict[str, WhereClauseMapItem] = {
        "q": WhereClauseMapItem(_free_text_clause, False),
        "fiscal_code": WhereClauseMapItem(
            lambda v: Vet.fiscal_code.like(f"{v}%"), False
        ),
        "business_name": WhereClauseMapItem(
            lambda v: Vet.business_name.contains(v, autoescape=True), False
        ),
    }

    def as_order_by_clause(self) -> list:
        """Order by the requested field, alphabetical by default."""
        columns: dict[str, list] = {
            "business_name": [Vet.business_name],
            "name": [Vet.surname, Vet.name],
            "surname": [Vet.surname, Vet.name],
            "fiscal_code": [Vet.fiscal_code],
            "phone": [Vet.phone],
            "city": [Comune.name],
            "created_at": [Vet.created_at],
            "documents_count": [_documents_count()],
        }
        selected = columns.get(self.sort_field or "")
        if selected is None:
            return [Vet.business_name.asc(), Vet.id.asc()]
        if self.sort_order == -1:
            return [c.desc() for c in selected] + [Vet.id.desc()]
        return [c.asc() for c in selected] + [Vet.id.asc()]


class NewVetDocument(BaseModel):
    """Metadata of a document uploaded on a vet's profile.

    An invoice (F) carries amount and causal; other documents (A) only a
    date. Both may have a free-text description.
    """

    document_id: int
    kind: VetDocumentKind
    document_date: date
    amount: Decimal | None = Field(
        default=None, ge=0, max_digits=15, decimal_places=2
    )
    causal: OptionalText = None
    description: OptionalText = None

    model_config = ConfigDict(use_enum_values=True)

    _blank = model_validator(mode="before")(_empty_to_none)

    @model_validator(mode="after")
    def _check_kind_fields(self):
        if self.kind == VetDocumentKind.invoice:
            if self.amount is None:
                raise ValueError("amount is required for invoices")
            if self.causal is None:
                raise ValueError("causal is required for invoices")
        elif self.amount is not None or self.causal is not None:
            raise ValueError("amount and causal are only allowed on invoices")
        return self


class VetDocumentModel(BaseModel):
    id: int
    vet_id: int
    document_id: int
    kind: VetDocumentKind
    document_date: date
    amount: Decimal | None = None
    causal: str | None = None
    description: str | None = None
    filename: str
    mimetype: str
    created_at: datetime

    model_config = ConfigDict(use_enum_values=True)


class AddMedicalRecordModel(BaseModel):
    causal: str
    price: int
    animal_id: int
    performed_at: date


class SQLVetRepository(SQLBaseRepository):
    def create(self, data: VetModel) -> VetModel:
        dump = data.model_dump(exclude={"id"})
        result = self.session.execute(insert(Vet).values(**dump))

        self.session.flush()

        return VetModel.model_validate({**dump, "id": result.lastrowid})

    def search(
        self, query: SearchVetQuery
    ) -> PaginationResult[VetSearchResult]:
        where = query.as_where_clause()

        total = self.session.execute(
            select(func.count("*"))
            .select_from(Vet)
            .join(Comune, Vet.city_code == Comune.id, isouter=True)
            .where(*where)
        ).scalar_one()

        stmt = (
            select(
                Vet,
                Comune.name.label("city"),
                Comune.provincia.label("province"),
                _documents_count().label("documents_count"),
            )
            .join(Comune, Vet.city_code == Comune.id, isouter=True)
            .where(*where)
            .order_by(*query.as_order_by_clause())
        )
        if query.from_index is not None:
            stmt = stmt.offset(query.from_index)
        if query.to_index is not None:
            stmt = stmt.limit(query.to_index - (query.from_index or 0))

        items = [
            VetSearchResult.model_validate(
                {
                    **VetModel.model_validate(
                        row.Vet, from_attributes=True
                    ).model_dump(),
                    "city": row.city,
                    "province": row.province,
                    "documents_count": row.documents_count,
                    "created_at": row.Vet.created_at,
                }
            )
            for row in self.session.execute(stmt)
        ]

        return PaginationResult(items=items, total=total)

    def _ensure_exists(self, vet_id: int) -> Vet:
        vet = self.session.get(Vet, vet_id)
        if vet is None:
            raise VetNotFoundException()
        return vet

    def get_by_id(self, vet_id: int) -> VetModel:
        return VetModel.model_validate(
            self._ensure_exists(vet_id), from_attributes=True
        )

    def get_profile(self, vet_id: int) -> VetProfile:
        invoice = VetDocument.kind == VetDocumentKind.invoice.value
        invoices_total = (
            select(func.coalesce(func.sum(VetDocument.amount), 0))
            .where(
                VetDocument.vet_id == Vet.id,
                VetDocument.deleted_at.is_(None),
                invoice,
            )
            .correlate(Vet)
            .scalar_subquery()
        )
        row = self.session.execute(
            select(
                Vet,
                Comune.name.label("city_name"),
                Comune.provincia.label("province"),
                _documents_count().label("documents_count"),
                _documents_count(invoice).label("invoices_count"),
                invoices_total.label("invoices_total"),
            )
            .join(Comune, Vet.city_code == Comune.id, isouter=True)
            .where(Vet.id == vet_id)
        ).first()
        if row is None:
            raise VetNotFoundException()

        return VetProfile.model_validate(
            {
                **VetModel.model_validate(
                    row.Vet, from_attributes=True
                ).model_dump(),
                "city_name": row.city_name,
                "province": row.province,
                "documents_count": row.documents_count,
                "invoices_count": row.invoices_count,
                "invoices_total": row.invoices_total,
                "created_at": row.Vet.created_at,
                "updated_at": row.Vet.updated_at,
            }
        )

    def update(self, vet_id: int, data: VetModel) -> VetModel:
        self._ensure_exists(vet_id)
        self.session.execute(
            update(Vet)
            .where(Vet.id == vet_id)
            .values(
                **data.model_dump(exclude={"id"}),
                updated_at=get_now().replace(tzinfo=None),
            )
        )
        self.session.flush()
        return self.get_by_id(vet_id)

    def _documents_stmt(self):
        return (
            select(
                VetDocument.id,
                VetDocument.vet_id,
                VetDocument.document_id,
                VetDocument.kind,
                VetDocument.document_date,
                VetDocument.amount,
                VetDocument.causal,
                VetDocument.description,
                Document.filename,
                Document.mimetype,
                VetDocument.created_at,
            )
            .join(Document, Document.id == VetDocument.document_id)
            .where(VetDocument.deleted_at.is_(None))
        )

    def get_documents(self, vet_id: int) -> list[VetDocumentModel]:
        self._ensure_exists(vet_id)
        rows = self.session.execute(
            self._documents_stmt()
            .where(VetDocument.vet_id == vet_id)
            .order_by(VetDocument.document_date.desc(), VetDocument.id.desc())
        ).all()
        return [
            VetDocumentModel.model_validate(r, from_attributes=True)
            for r in rows
        ]

    def add_document(
        self, vet_id: int, data: NewVetDocument
    ) -> VetDocumentModel:
        self._ensure_exists(vet_id)
        record = VetDocument(vet_id=vet_id, **data.model_dump())
        self.session.add(record)
        self.session.flush()

        row = self.session.execute(
            self._documents_stmt().where(VetDocument.id == record.id)
        ).one()
        return VetDocumentModel.model_validate(row, from_attributes=True)

    def soft_delete_document(self, vet_id: int, vet_document_id: int):
        result = self.session.execute(
            update(VetDocument)
            .where(
                VetDocument.id == vet_document_id,
                VetDocument.vet_id == vet_id,
                VetDocument.deleted_at.is_(None),
            )
            .values(deleted_at=get_now().replace(tzinfo=None))
        )
        if result.rowcount == 0:
            raise VetDocumentNotFoundException()
        self.session.flush()

    def add_vet_service_record(self, vet_id: int, data: AddMedicalRecordModel):
        record = VetServiceRecord(**data.model_dump(), vet_id=vet_id)
        self.session.add(record)
        self.session.flush()
