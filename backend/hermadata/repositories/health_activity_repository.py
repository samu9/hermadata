from collections import defaultdict
from datetime import date, datetime
from typing import Annotated

from fastapi import HTTPException
from pydantic import BaseModel, StringConstraints, model_validator
from sqlalchemy import or_, select

from hermadata.constants import HealthActivityCategory
from hermadata.database.models import (
    Animal,
    AnimalHealthActivity,
    AnimalHealthActivityDocument,
    Document,
    Vet,
)
from hermadata.repositories import SQLBaseRepository

# Categories whose events are performed by a vet
VET_CATEGORIES = {
    HealthActivityCategory.vaccine,
    HealthActivityCategory.vet_visit,
}


class HealthActivityWrite(BaseModel):
    category: HealthActivityCategory = HealthActivityCategory.other
    activity_date: date
    # Vaccine name, visit reason/outcome or free description
    description: Annotated[
        str, StringConstraints(strip_whitespace=True, min_length=1)
    ]
    vet_id: int | None = None
    vaccine_batch: Annotated[
        str | None, StringConstraints(strip_whitespace=True, max_length=50)
    ] = None
    next_due_date: date | None = None

    @model_validator(mode="after")
    def keep_category_fields(self):
        """Drop the fields the category does not use."""
        if self.category != HealthActivityCategory.vaccine:
            self.vaccine_batch = None
            self.next_due_date = None
        if self.category not in VET_CATEGORIES:
            self.vet_id = None
        if not self.vaccine_batch:
            self.vaccine_batch = None
        if self.next_due_date and self.next_due_date < self.activity_date:
            raise ValueError(
                "Il richiamo non può precedere la data della vaccinazione"
            )
        return self


class HealthActivityDocumentRead(BaseModel):
    # Id of the link between the event and the document
    id: int
    document_id: int
    filename: str
    mimetype: str


class HealthActivityRead(BaseModel):
    id: int
    animal_id: int
    category: HealthActivityCategory
    activity_date: date
    description: str
    vet_id: int | None = None
    vet_name: str | None = None
    vaccine_batch: str | None = None
    next_due_date: date | None = None
    documents: list[HealthActivityDocumentRead] = []


class VetHealthActivityRead(HealthActivityRead):
    """A health event as listed on the profile of the vet who did it."""

    animal_code: str
    animal_name: str | None = None


class HealthVetOption(BaseModel):
    id: int
    label: str


def vet_label(business_name: str, name: str | None, surname: str | None):
    person = " ".join(part for part in (name, surname) if part)
    if person and person.lower() != business_name.lower():
        return f"{business_name} ({person})"
    return business_name


class SQLHealthActivityRepository(SQLBaseRepository):
    def require_animal(self, animal_id: int):
        animal = self.session.scalar(
            select(Animal.id).where(
                Animal.id == animal_id, Animal.deleted_at.is_(None)
            )
        )
        if animal is None:
            raise HTTPException(404, "Animale non trovato")

    def require_vet(self, vet_id: int | None):
        if vet_id is not None and self.session.get(Vet, vet_id) is None:
            raise HTTPException(422, "Veterinario non trovato")

    def get_activity(self, animal_id: int, activity_id: int):
        self.require_animal(animal_id)
        activity = self.session.scalar(
            select(AnimalHealthActivity).where(
                AnimalHealthActivity.id == activity_id,
                AnimalHealthActivity.animal_id == animal_id,
                AnimalHealthActivity.deleted_at.is_(None),
            )
        )
        if activity is None:
            raise HTTPException(404, "Attività sanitaria non trovata")
        return activity

    def _read(
        self, activities: list[AnimalHealthActivity]
    ) -> list[HealthActivityRead]:
        """Add vet names and documents to the events."""
        vet_ids = {a.vet_id for a in activities if a.vet_id is not None}
        vets = {
            row.id: vet_label(row.business_name, row.name, row.surname)
            for row in self.session.execute(
                select(Vet.id, Vet.business_name, Vet.name, Vet.surname).where(
                    Vet.id.in_(vet_ids)
                )
            )
        }
        documents = defaultdict(list)
        if activities:
            rows = self.session.execute(
                select(
                    AnimalHealthActivityDocument.id,
                    AnimalHealthActivityDocument.health_activity_id,
                    Document.id.label("document_id"),
                    Document.filename,
                    Document.mimetype,
                )
                .join(
                    Document,
                    Document.id == AnimalHealthActivityDocument.document_id,
                )
                .where(
                    AnimalHealthActivityDocument.health_activity_id.in_(
                        [a.id for a in activities]
                    )
                )
                .order_by(AnimalHealthActivityDocument.id)
            )
            for row in rows:
                documents[row.health_activity_id].append(
                    HealthActivityDocumentRead(
                        id=row.id,
                        document_id=row.document_id,
                        filename=row.filename,
                        mimetype=row.mimetype,
                    )
                )
        return [
            HealthActivityRead(
                id=a.id,
                animal_id=a.animal_id,
                category=a.category,
                activity_date=a.activity_date,
                description=a.description,
                vet_id=a.vet_id,
                vet_name=vets.get(a.vet_id),
                vaccine_batch=a.vaccine_batch,
                next_due_date=a.next_due_date,
                documents=documents[a.id],
            )
            for a in activities
        ]

    def list_activities(
        self,
        animal_id: int,
        description: str | None = None,
        from_date: date | None = None,
        to_date: date | None = None,
        categories: list[HealthActivityCategory] | None = None,
        oldest_first: bool = False,
    ) -> list[HealthActivityRead]:
        self.require_animal(animal_id)
        if from_date and to_date and from_date > to_date:
            raise HTTPException(422, "Intervallo di date non valido")
        query = select(AnimalHealthActivity).where(
            AnimalHealthActivity.animal_id == animal_id,
            AnimalHealthActivity.deleted_at.is_(None),
        )
        if description and description.strip():
            query = query.where(
                AnimalHealthActivity.description.icontains(
                    description.strip(), autoescape=True
                )
            )
        if from_date:
            query = query.where(
                AnimalHealthActivity.activity_date >= from_date
            )
        if to_date:
            query = query.where(AnimalHealthActivity.activity_date <= to_date)
        if categories:
            query = query.where(
                AnimalHealthActivity.category.in_(
                    [c.value for c in categories]
                )
            )
        if oldest_first:
            order = (
                AnimalHealthActivity.activity_date.asc(),
                AnimalHealthActivity.id.asc(),
            )
        else:
            order = (
                AnimalHealthActivity.activity_date.desc(),
                AnimalHealthActivity.id.desc(),
            )
        rows = self.session.scalars(query.order_by(*order)).all()
        return self._read(list(rows))

    def get(self, animal_id: int, activity_id: int) -> HealthActivityRead:
        return self._read([self.get_activity(animal_id, activity_id)])[0]

    def create(self, animal_id: int, data: HealthActivityWrite):
        self.require_animal(animal_id)
        self.require_vet(data.vet_id)
        activity = AnimalHealthActivity(
            animal_id=animal_id,
            **data.model_dump(exclude={"category"}),
            category=data.category.value,
        )
        self.session.add(activity)
        self.session.flush()
        return self._read([activity])[0]

    def update(
        self, animal_id: int, activity_id: int, data: HealthActivityWrite
    ):
        activity = self.get_activity(animal_id, activity_id)
        self.require_vet(data.vet_id)
        for field, value in data.model_dump(exclude={"category"}).items():
            setattr(activity, field, value)
        activity.category = data.category.value
        self.session.flush()
        return self._read([activity])[0]

    def delete(self, animal_id: int, activity_id: int):
        activity = self.get_activity(animal_id, activity_id)
        activity.deleted_at = datetime.utcnow()
        self.session.flush()

    def attach_document(
        self, animal_id: int, activity_id: int, document_id: int
    ) -> HealthActivityRead:
        activity = self.get_activity(animal_id, activity_id)
        if self.session.get(Document, document_id) is None:
            raise HTTPException(404, "Documento non trovato")
        self.session.add(
            AnimalHealthActivityDocument(
                health_activity_id=activity.id, document_id=document_id
            )
        )
        self.session.flush()
        return self._read([activity])[0]

    def _get_document_link(
        self, animal_id: int, activity_id: int, link_id: int
    ) -> AnimalHealthActivityDocument:
        activity = self.get_activity(animal_id, activity_id)
        link = self.session.scalar(
            select(AnimalHealthActivityDocument).where(
                AnimalHealthActivityDocument.id == link_id,
                AnimalHealthActivityDocument.health_activity_id == activity.id,
            )
        )
        if link is None:
            raise HTTPException(404, "Documento non trovato")
        return link

    def get_document_id(
        self, animal_id: int, activity_id: int, link_id: int
    ) -> int:
        return self._get_document_link(
            animal_id, activity_id, link_id
        ).document_id

    def detach_document(
        self, animal_id: int, activity_id: int, link_id: int
    ) -> HealthActivityRead:
        link = self._get_document_link(animal_id, activity_id, link_id)
        self.session.delete(link)
        self.session.flush()
        return self.get(animal_id, activity_id)

    def list_by_vet(
        self,
        vet_id: int,
        categories: list[HealthActivityCategory] | None = None,
    ) -> list[VetHealthActivityRead]:
        """Health events of any animal performed by the vet, newest first.
        Events of deleted animals are left out."""
        if self.session.get(Vet, vet_id) is None:
            raise HTTPException(404, "Veterinario non trovato")
        query = (
            select(AnimalHealthActivity, Animal.code, Animal.name)
            .join(Animal, Animal.id == AnimalHealthActivity.animal_id)
            .where(
                AnimalHealthActivity.vet_id == vet_id,
                AnimalHealthActivity.deleted_at.is_(None),
                Animal.deleted_at.is_(None),
            )
        )
        if categories:
            query = query.where(
                AnimalHealthActivity.category.in_(
                    [c.value for c in categories]
                )
            )
        rows = self.session.execute(
            query.order_by(
                AnimalHealthActivity.activity_date.desc(),
                AnimalHealthActivity.id.desc(),
            )
        ).all()
        reads = self._read([row[0] for row in rows])
        return [
            VetHealthActivityRead(
                **read.model_dump(), animal_code=row.code, animal_name=row.name
            )
            for read, row in zip(reads, rows, strict=True)
        ]

    def vet_options(
        self, q: str | None = None, limit: int = 20
    ) -> list[HealthVetOption]:
        """Vets to pick from on a vaccine or visit."""
        query = select(Vet.id, Vet.business_name, Vet.name, Vet.surname)
        if q and q.strip():
            term = q.strip()
            query = query.where(
                or_(
                    Vet.business_name.icontains(term, autoescape=True),
                    Vet.name.icontains(term, autoescape=True),
                    Vet.surname.icontains(term, autoescape=True),
                )
            )
        rows = self.session.execute(
            query.order_by(Vet.business_name).limit(limit)
        )
        return [
            HealthVetOption(
                id=row.id,
                label=vet_label(row.business_name, row.name, row.surname),
            )
            for row in rows
        ]
