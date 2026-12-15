from datetime import date, datetime, timedelta
from enum import Enum
from typing import Annotated

from pydantic import BaseModel, ConfigDict, StringConstraints
from sqlalchemy import func, insert, or_, select, true, update
from sqlalchemy.orm import aliased

from hermadata.constants import (
    EXIT_DOC_KIND_CODES,
    AnimalEvent,
    DocKindCode,
    IDDocumentType,
)
from hermadata.database.models import (
    Adopter,
    Adoption,
    Animal,
    AnimalDocument,
    AnimalEntry,
    AnimalEventType,
    AnimalLog,
    Breed,
    Comune,
    Document,
    DocumentKind,
    User,
)
from hermadata.models import PaginationResult, SearchQuery
from hermadata.repositories import SQLBaseRepository
from hermadata.repositories.animal.models import WhereClauseMapItem
from hermadata.time_utils import get_now


class AdopterNotFoundException(Exception):
    pass


class NewAdopter(BaseModel):
    name: Annotated[str, StringConstraints(to_upper=True)]
    surname: Annotated[str, StringConstraints(to_upper=True)]
    birth_date: date
    birth_city_code: str
    residence_city_code: str
    fiscal_code: Annotated[str, StringConstraints(to_upper=True)]
    phone: Annotated[str, StringConstraints(pattern=r"[\d\+\. ]+")]
    document_type: IDDocumentType
    document_number: str
    document_release_date: date | None = None
    document_issuer: (
        Annotated[
            str, StringConstraints(strip_whitespace=True, max_length=255)
        ]
        | None
    ) = None

    model_config = ConfigDict(use_enum_values=True)


class AdopterModel(NewAdopter):
    id: int
    document_type: IDDocumentType | None = None
    document_number: str | None = None


class AdopterSearchResult(AdopterModel):
    city: str | None = None
    province: str | None = None
    adoptions_count: int = 0
    active_adoptions_count: int = 0
    created_at: datetime | None = None


def _free_text_clause(value: str) -> list:
    """Every whitespace-separated token must match at least one field.

    Lets "rossi mario", "mario 333" or a fiscal-code fragment all find the
    same adopter, in any order.
    """
    clauses = []
    for token in value.split():
        clauses.append(
            or_(
                Adopter.name.contains(token, autoescape=True),
                Adopter.surname.contains(token, autoescape=True),
                Adopter.fiscal_code.contains(token, autoescape=True),
                Adopter.phone.contains(token, autoescape=True),
                Comune.name.startswith(token, autoescape=True),
            )
        )
    return clauses


def _adoptions_count(*extra):
    """Correlated count of the adopter's (non-voided) adoptions."""
    return (
        select(func.count(Adoption.id))
        .where(
            Adoption.adopter_id == Adopter.id,
            Adoption.deleted_at.is_(None),
            *extra,
        )
        .correlate(Adopter)
        .scalar_subquery()
    )


class AdopterSearchQuery(SearchQuery):
    q: str | None = None
    name: str | None = None
    surname: str | None = None
    fiscal_code: str | None = None
    phone: str | None = None
    city: str | None = None
    with_active_adoptions: bool | None = None

    _where_clause_map: dict[str, WhereClauseMapItem] = {
        "q": WhereClauseMapItem(_free_text_clause, False),
        "name": WhereClauseMapItem(
            lambda v: Adopter.name.like(f"{v}%"), False
        ),
        "surname": WhereClauseMapItem(
            lambda v: Adopter.surname.like(f"{v}%"), False
        ),
        "fiscal_code": WhereClauseMapItem(
            lambda v: Adopter.fiscal_code.like(f"{v}%"), False
        ),
        "phone": WhereClauseMapItem(
            lambda v: Adopter.phone.like(f"{v}%"), False
        ),
        "city": WhereClauseMapItem(lambda v: Comune.name.like(f"{v}%"), False),
        "with_active_adoptions": WhereClauseMapItem(
            lambda v: (
                _adoptions_count(Adoption.returned_at.is_(None)) > 0
                if v
                else true()
            ),
            False,
        ),
    }

    def as_order_by_clause(self) -> list:
        """Order by the requested field, newest adopters first by default."""
        columns: dict[str, list] = {
            "name": [Adopter.name, Adopter.surname],
            "surname": [Adopter.surname, Adopter.name],
            "fiscal_code": [Adopter.fiscal_code],
            "phone": [Adopter.phone],
            "city": [Comune.name],
            "created_at": [Adopter.created_at],
            "adoptions_count": [_adoptions_count()],
        }
        selected = columns.get(self.sort_field or "")
        if selected is None:
            return [Adopter.created_at.desc(), Adopter.id.desc()]
        if self.sort_order == -1:
            return [c.desc() for c in selected] + [Adopter.id.desc()]
        return [c.asc() for c in selected] + [Adopter.id.asc()]


class AdopterProfile(AdopterModel):
    birth_city_name: str | None = None
    birth_province: str | None = None
    residence_city_name: str | None = None
    residence_province: str | None = None
    created_at: datetime | None = None
    updated_at: datetime | None = None
    adoptions_count: int = 0
    active_adoptions_count: int = 0


class AdoptionStatus(str, Enum):
    active = "active"
    returned = "returned"
    cancelled = "cancelled"


class AdopterAdoption(BaseModel):
    """An animal linked to the adopter through an adoption."""

    adoption_id: int
    animal_id: int
    animal_code: str
    animal_name: str | None = None
    race_id: str
    breed_name: str | None = None
    sex: int | None = None
    chip_code: str | None = None
    animal_deleted: bool = False
    animal_entry_id: int
    entry_date: date | None = None
    exit_date: date | None = None
    exit_type: str | None = None
    location_address: str | None = None
    location_city_name: str | None = None
    created_at: datetime
    completed_at: datetime | None = None
    returned_at: datetime | None = None
    deleted_at: datetime | None = None
    status: AdoptionStatus


class AdopterDocument(BaseModel):
    document_id: int
    animal_id: int
    animal_code: str
    animal_name: str | None = None
    animal_entry_id: int | None = None
    document_kind_code: str
    document_kind_name: str | None = None
    title: str | None = None
    dirty: bool = False
    created_at: datetime


class AdopterActivityKind(str, Enum):
    adopter_created = "adopter_created"
    adopter_updated = "adopter_updated"
    animal_event = "animal_event"


class AdopterActivity(BaseModel):
    kind: AdopterActivityKind
    created_at: datetime
    event_code: str | None = None
    description: str
    animal_id: int | None = None
    animal_code: str | None = None
    animal_name: str | None = None
    user_name: str | None = None
    data: dict | None = None


# Animal events that concern the adoption relationship. Data edits,
# therapies, moves... are about the animal and stay on its own timeline.
ADOPTION_EVENT_CODES: tuple[str, ...] = (
    AnimalEvent.exit_.value,
    AnimalEvent.exit_deleted.value,
    AnimalEvent.new_entry.value,
    AnimalEvent.temp_adoption_confirmed.value,
    AnimalEvent.temp_adoption_undone.value,
    AnimalEvent.document_rerendered.value,
)

# Margin around the adoption window when matching animal logs: the exit log
# and the adoption row are written in the same request, a few ms apart.
_LOG_WINDOW_MARGIN = timedelta(minutes=5)


class SQLAdopterRepository(SQLBaseRepository):
    def create(self, data: NewAdopter) -> AdopterModel:
        dump = data.model_dump()
        result = self.session.execute(insert(Adopter).values(**dump))

        self.session.flush()

        adopter_id = result.lastrowid

        return AdopterModel.model_validate({**dump, "id": adopter_id})

    def search(
        self, query: AdopterSearchQuery
    ) -> PaginationResult[AdopterSearchResult]:
        where = query.as_where_clause()

        count_stmt = (
            select(func.count("*"))
            .select_from(Adopter)
            .join(
                Comune, Adopter.residence_city_code == Comune.id, isouter=True
            )
            .where(*where)
        )
        total = self.session.execute(count_stmt).scalar_one()

        stmt = (
            select(
                Adopter,
                Comune.name.label("city"),
                Comune.provincia.label("province"),
                _adoptions_count().label("adoptions_count"),
                _adoptions_count(Adoption.returned_at.is_(None)).label(
                    "active_adoptions_count"
                ),
            )
            .join(
                Comune, Adopter.residence_city_code == Comune.id, isouter=True
            )
            .where(*where)
            .order_by(*query.as_order_by_clause())
        )
        if query.from_index is not None:
            stmt = stmt.offset(query.from_index)
        if query.to_index is not None:
            stmt = stmt.limit(query.to_index - query.from_index or 0)

        rows = self.session.execute(stmt)

        response = [
            AdopterSearchResult.model_validate(
                {
                    **AdopterModel.model_validate(
                        row.Adopter, from_attributes=True
                    ).model_dump(),
                    "city": row.city,
                    "province": row.province,
                    "adoptions_count": row.adoptions_count,
                    "active_adoptions_count": row.active_adoptions_count,
                    "created_at": row.Adopter.created_at,
                }
            )
            for row in rows
        ]

        return PaginationResult(items=response, total=total)

    def get_by_id(self, id: int) -> AdopterModel:
        result = self.session.get(Adopter, id)
        if not result:
            raise AdopterNotFoundException()
        return AdopterModel.model_validate(result, from_attributes=True)

    def update(self, id: int, data: NewAdopter) -> int:
        """Update an adopter and return the number of updated rows."""
        result = self.session.execute(
            update(Adopter)
            .where(Adopter.id == id)
            .values(
                **data.model_dump(exclude_unset=True),
                updated_at=get_now().replace(tzinfo=None),
            )
        )
        self.session.flush()
        return result.rowcount

    def mark_adopter_documents_dirty(self, adopter_id: int) -> int:
        """Flag rendered adoption and variation PDFs linked to the adopter."""
        adopter_document_kinds = select(DocumentKind.id).where(
            DocumentKind.code.in_(
                (DocKindCode.adozione.value, DocKindCode.variazione.value)
            )
        )
        rendered_document_ids = select(Document.id).where(
            Document.is_uploaded.is_(False)
        )
        entry_ids = (
            select(Adoption.animal_entry_id)
            .where(
                Adoption.adopter_id == adopter_id,
                Adoption.deleted_at.is_(None),
            )
            .scalar_subquery()
        )
        result = self.session.execute(
            update(AnimalDocument)
            .where(
                AnimalDocument.animal_entry_id.in_(entry_ids),
                AnimalDocument.deleted_at.is_(None),
                AnimalDocument.dirty.is_(False),
                AnimalDocument.document_kind_id.in_(adopter_document_kinds),
                AnimalDocument.document_id.in_(rendered_document_ids),
            )
            .values(dirty=True)
        )
        self.session.flush()
        return result.rowcount

    def get_profile(self, id: int) -> AdopterProfile:
        birth_city = aliased(Comune)
        residence_city = aliased(Comune)
        row = self.session.execute(
            select(
                Adopter,
                birth_city.name.label("birth_city_name"),
                birth_city.provincia.label("birth_province"),
                residence_city.name.label("residence_city_name"),
                residence_city.provincia.label("residence_province"),
                _adoptions_count().label("adoptions_count"),
                _adoptions_count(Adoption.returned_at.is_(None)).label(
                    "active_adoptions_count"
                ),
            )
            .join(
                birth_city,
                birth_city.id == Adopter.birth_city_code,
                isouter=True,
            )
            .join(
                residence_city,
                residence_city.id == Adopter.residence_city_code,
                isouter=True,
            )
            .where(Adopter.id == id)
        ).first()
        if row is None:
            raise AdopterNotFoundException()

        return AdopterProfile.model_validate(
            {
                **AdopterModel.model_validate(
                    row.Adopter, from_attributes=True
                ).model_dump(),
                "birth_city_name": row.birth_city_name,
                "birth_province": row.birth_province,
                "residence_city_name": row.residence_city_name,
                "residence_province": row.residence_province,
                "created_at": row.Adopter.created_at,
                "updated_at": row.Adopter.updated_at,
                "adoptions_count": row.adoptions_count,
                "active_adoptions_count": row.active_adoptions_count,
            }
        )

    def get_adoptions(
        self, adopter_id: int, include_deleted_animals: bool = False
    ) -> list[AdopterAdoption]:
        """Every animal adopted by the adopter, most recent first.

        Voided adoptions (exit deleted by a superuser) are listed too, with
        status ``cancelled``, so the history stays readable.
        """
        location_city = aliased(Comune)
        rows = self.session.execute(
            select(
                Adoption,
                Animal.code,
                Animal.name,
                Animal.race_id,
                Animal.sex,
                Animal.chip_code,
                Animal.deleted_at.label("animal_deleted_at"),
                Breed.name.label("breed_name"),
                AnimalEntry.entry_date,
                AnimalEntry.exit_date,
                AnimalEntry.exit_type,
                location_city.name.label("location_city_name"),
            )
            .join(Animal, Animal.id == Adoption.animal_id)
            .join(AnimalEntry, AnimalEntry.id == Adoption.animal_entry_id)
            .join(Breed, Breed.id == Animal.breed_id, isouter=True)
            .join(
                location_city,
                location_city.id == Adoption.location_city_code,
                isouter=True,
            )
            .where(
                Adoption.adopter_id == adopter_id,
                *(
                    []
                    if include_deleted_animals
                    else [Animal.deleted_at.is_(None)]
                ),
            )
            .order_by(Adoption.created_at.desc(), Adoption.id.desc())
        ).all()

        result = []
        for row in rows:
            adoption: Adoption = row.Adoption
            if adoption.deleted_at is not None:
                status = AdoptionStatus.cancelled
            elif adoption.returned_at is not None:
                status = AdoptionStatus.returned
            else:
                status = AdoptionStatus.active
            result.append(
                AdopterAdoption(
                    adoption_id=adoption.id,
                    animal_id=adoption.animal_id,
                    animal_code=row.code,
                    animal_name=row.name,
                    race_id=row.race_id,
                    breed_name=row.breed_name,
                    sex=row.sex,
                    chip_code=row.chip_code,
                    animal_deleted=row.animal_deleted_at is not None,
                    animal_entry_id=adoption.animal_entry_id,
                    entry_date=row.entry_date,
                    exit_date=row.exit_date,
                    exit_type=row.exit_type,
                    location_address=adoption.location_address,
                    location_city_name=row.location_city_name,
                    created_at=adoption.created_at,
                    completed_at=adoption.completed_at,
                    returned_at=adoption.returned_at,
                    deleted_at=adoption.deleted_at,
                    status=status,
                )
            )
        return result

    def get_documents(
        self, adopter_id: int, include_deleted_animals: bool = False
    ) -> list[AdopterDocument]:
        """Exit documents (adoption, affido, variation...) of the adopter.

        A document belongs to the adopter when it is tied to the entry of
        one of their (non-voided) adoptions.
        """
        rows = self.session.execute(
            select(
                AnimalDocument.document_id,
                AnimalDocument.animal_id,
                AnimalDocument.animal_entry_id,
                AnimalDocument.title,
                AnimalDocument.dirty,
                AnimalDocument.created_at,
                Animal.code,
                Animal.name,
                DocumentKind.code.label("kind_code"),
                DocumentKind.name.label("kind_name"),
            )
            .join(
                Adoption,
                Adoption.animal_entry_id == AnimalDocument.animal_entry_id,
            )
            .join(Animal, Animal.id == AnimalDocument.animal_id)
            .join(
                DocumentKind,
                DocumentKind.id == AnimalDocument.document_kind_id,
            )
            .where(
                Adoption.adopter_id == adopter_id,
                Adoption.deleted_at.is_(None),
                AnimalDocument.deleted_at.is_(None),
                DocumentKind.code.in_(EXIT_DOC_KIND_CODES),
                *(
                    []
                    if include_deleted_animals
                    else [Animal.deleted_at.is_(None)]
                ),
            )
            .order_by(AnimalDocument.created_at.desc())
        ).all()

        return [
            AdopterDocument(
                document_id=row.document_id,
                animal_id=row.animal_id,
                animal_code=row.code,
                animal_name=row.name,
                animal_entry_id=row.animal_entry_id,
                document_kind_code=row.kind_code,
                document_kind_name=row.kind_name,
                title=row.title,
                dirty=row.dirty,
                created_at=row.created_at,
            )
            for row in rows
        ]

    def get_activity(
        self, adopter_id: int, include_deleted_animals: bool = False
    ) -> list[AdopterActivity]:
        """Timeline of the adopter, most recent first.

        Adopters have no log of their own: the timeline is built from the
        adopter record and from the adoption-related events (exit, temporary
        adoption confirmed/undone, re-entry, exit deleted, document
        re-rendered) logged on the adopted animals while each adoption was
        in place.
        """
        adopter = self.session.get(Adopter, adopter_id)
        if adopter is None:
            raise AdopterNotFoundException()

        activities: list[AdopterActivity] = [
            AdopterActivity(
                kind=AdopterActivityKind.adopter_created,
                created_at=adopter.created_at,
                description="Anagrafica creata",
            )
        ]
        if adopter.updated_at:
            activities.append(
                AdopterActivity(
                    kind=AdopterActivityKind.adopter_updated,
                    created_at=adopter.updated_at,
                    description="Anagrafica modificata",
                )
            )

        adoptions = self.get_adoptions(adopter_id, include_deleted_animals)
        logs = []
        if adoptions:
            logs = self.session.execute(
                select(
                    AnimalLog,
                    AnimalEventType.description,
                    User.name.label("user_name"),
                    User.surname.label("user_surname"),
                    User.email.label("user_email"),
                )
                .join(
                    AnimalEventType,
                    AnimalEventType.code == AnimalLog.event,
                    isouter=True,
                )
                .join(User, User.id == AnimalLog.user_id, isouter=True)
                .where(
                    AnimalLog.animal_id.in_({a.animal_id for a in adoptions}),
                    AnimalLog.event.in_(ADOPTION_EVENT_CODES),
                )
                .order_by(AnimalLog.created_at, AnimalLog.id)
            ).all()

        seen_logs: set[int] = set()
        for adoption in adoptions:
            animal_info = {
                "animal_id": adoption.animal_id,
                "animal_code": adoption.animal_code,
                "animal_name": adoption.animal_name,
            }
            matched: set[str] = set()
            for row in logs:
                log: AnimalLog = row.AnimalLog
                if log.id in seen_logs or not _log_belongs_to_adoption(
                    log, adoption, adopter_id, matched
                ):
                    continue
                seen_logs.add(log.id)
                matched.add(log.event)
                user_name = (
                    " ".join(p for p in (row.user_name, row.user_surname) if p)
                    or row.user_email
                )
                activities.append(
                    AdopterActivity(
                        kind=AdopterActivityKind.animal_event,
                        created_at=log.created_at,
                        event_code=log.event,
                        description=row.description or log.event,
                        user_name=user_name,
                        data=log.data,
                        **animal_info,
                    )
                )
            activities.extend(_fallback_activities(adoption, matched))

        # Timestamps have a one-second resolution: break ties on insertion
        # order (adopter record first, then logs chronologically) so the
        # newest-first timeline never puts an effect before its cause.
        ordered = sorted(
            enumerate(activities),
            key=lambda item: (item[1].created_at, item[0]),
            reverse=True,
        )
        return [activity for _, activity in ordered]


def _log_belongs_to_adoption(
    log: AnimalLog,
    adoption: AdopterAdoption,
    adopter_id: int,
    matched: set[str],
) -> bool:
    """Whether an animal log describes this adoption.

    The log must be on the adopted animal, within the adoption lifetime. An
    exit towards another adopter is not ours, and only the first re-entry
    (the one that closed the adoption) counts. A re-rendered document must
    belong to the adoption entry.
    """
    if log.animal_id != adoption.animal_id:
        return False
    start = adoption.created_at - _LOG_WINDOW_MARGIN
    closed_at = adoption.deleted_at or adoption.returned_at
    # returned_at is stored as a date (midnight): keep the whole day
    end = (
        closed_at + timedelta(days=1) + _LOG_WINDOW_MARGIN
        if closed_at
        else None
    )
    if log.created_at < start or (end is not None and log.created_at > end):
        return False
    if log.event == AnimalEvent.exit_.value:
        return (log.data or {}).get("adopter_id") in (None, adopter_id)
    if log.event == AnimalEvent.new_entry.value:
        return log.event not in matched
    if log.event == AnimalEvent.document_rerendered.value:
        # only the documents of this adoption, not other animal documents
        entry_id = (log.data or {}).get("animal_entry_id")
        return entry_id == adoption.animal_entry_id
    return True


def _fallback_activities(
    adoption: AdopterAdoption, matched: set[str]
) -> list[AdopterActivity]:
    """Activities read from the adoption record when no log covers them.

    Older adoptions may predate the event log: each one should still show
    on the timeline with its exit and, if any, its return or cancellation.
    """
    animal_info = {
        "kind": AdopterActivityKind.animal_event,
        "animal_id": adoption.animal_id,
        "animal_code": adoption.animal_code,
        "animal_name": adoption.animal_name,
    }
    result = []
    if AnimalEvent.exit_.value not in matched:
        result.append(
            AdopterActivity(
                created_at=adoption.created_at,
                event_code=AnimalEvent.exit_.value,
                description="Uscita",
                data={
                    "exit_type": adoption.exit_type,
                    "exit_date": (
                        adoption.exit_date.isoformat()
                        if adoption.exit_date
                        else None
                    ),
                },
                **animal_info,
            )
        )
    returned_logged = matched & {
        AnimalEvent.new_entry.value,
        AnimalEvent.temp_adoption_undone.value,
    }
    if adoption.returned_at and not returned_logged:
        result.append(
            AdopterActivity(
                created_at=adoption.returned_at,
                event_code=AnimalEvent.new_entry.value,
                description="Rientro da adozione",
                **animal_info,
            )
        )
    if adoption.deleted_at and AnimalEvent.exit_deleted.value not in matched:
        result.append(
            AdopterActivity(
                created_at=adoption.deleted_at,
                event_code=AnimalEvent.exit_deleted.value,
                description="Uscita eliminata",
                **animal_info,
            )
        )
    return result
