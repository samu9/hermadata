from datetime import date, datetime, timedelta

from pydantic import BaseModel, ConfigDict, Field, model_validator
from sqlalchemy import or_, select, update
from sqlalchemy.exc import NoResultFound

from hermadata.constants import AnimalEvent, ReminderUnit
from hermadata.database.models import Animal, AnimalLog, Document, Therapy, Vet
from hermadata.repositories import SQLBaseRepository


class TherapyReminder(BaseModel):
    therapy_id: int
    animal_id: int
    animal_code: str
    animal_name: str | None
    description: str
    next_due_date: date
    reminder_value: int
    reminder_unit: ReminderUnit


def _next_due_date(start: date, value: int, unit: ReminderUnit) -> date:
    today = date.today()
    if start >= today:
        return start
    current = start
    while current < today:
        if unit == ReminderUnit.day:
            current += timedelta(days=value)
        elif unit == ReminderUnit.week:
            current += timedelta(weeks=value)
        elif unit == ReminderUnit.month:
            month = current.month + value
            year = current.year + (month - 1) // 12
            month = (month - 1) % 12 + 1
            day = min(
                current.day,
                [
                    31,
                    29
                    if year % 4 == 0 and (year % 100 != 0 or year % 400 == 0)
                    else 28,
                    31,
                    30,
                    31,
                    30,
                    31,
                    31,
                    30,
                    31,
                    30,
                    31,
                ][month - 1],
            )
            current = current.replace(year=year, month=month, day=day)
        elif unit == ReminderUnit.year:
            try:
                current = current.replace(year=current.year + value)
            except ValueError:
                current = current.replace(year=current.year + value, day=28)
    return current


class TherapyCreate(BaseModel):
    vet_id: int | None = None
    start_date: date
    end_date: date | None = None
    description: str
    reminder_value: int | None = None
    reminder_unit: ReminderUnit | None = None
    user_id: int | None = None


class TherapyUpdate(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    vet_id: int | None = None
    start_date: date
    end_date: date | None
    description: str = Field(min_length=5)
    reminder_value: int | None = Field(ge=1, le=999)
    reminder_unit: ReminderUnit | None
    prescription_document_id: int | None = None
    transport_document_id: int | None = None

    @model_validator(mode="after")
    def validate_details(self):
        if self.end_date and self.end_date < self.start_date:
            raise ValueError("La data di fine precede la data di inizio")
        if (self.reminder_value is None) != (self.reminder_unit is None):
            raise ValueError("Specificare valore e unità del reminder")
        return self


class InvalidVet(ValueError):
    pass


class TherapyVet(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    business_name: str
    name: str | None
    surname: str | None


class TherapyRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    vet: TherapyVet | None
    animal_id: int
    start_date: date
    end_date: date | None = None
    description: str
    reminder_value: int | None = None
    reminder_unit: ReminderUnit | None = None
    animal_log_id: int | None = None
    prescription_document_id: int | None = None
    transport_document_id: int | None = None


class SQLTherapyRepository(SQLBaseRepository):
    def _get_vet(self, vet_id: int | None) -> Vet | None:
        if vet_id is None:
            return None
        vet = self.session.get(Vet, vet_id)
        if vet is None:
            raise InvalidVet("Veterinario non trovato")
        return vet

    def create(self, animal_id: int, data: TherapyCreate) -> TherapyRead:
        vet = self._get_vet(data.vet_id)
        log = AnimalLog(
            animal_id=animal_id,
            event=AnimalEvent.therapy.value,
            data={"description": data.description},
            user_id=data.user_id,
        )
        self.session.add(log)
        self.session.flush()

        therapy = Therapy(
            vet=vet,
            animal_id=animal_id,
            start_date=data.start_date,
            end_date=data.end_date,
            description=data.description,
            reminder_value=data.reminder_value,
            reminder_unit=data.reminder_unit,
            animal_log_id=log.id,
        )
        self.session.add(therapy)
        self.session.flush()

        return TherapyRead.model_validate(therapy)

    def update_therapy(
        self, animal_id: int, therapy_id: int, data: TherapyUpdate
    ) -> TherapyRead:
        therapy = self.session.execute(
            select(Therapy).where(
                Therapy.id == therapy_id,
                Therapy.animal_id == animal_id,
                Therapy.deleted_at.is_(None),
            )
        ).scalar_one()
        for doc_id in (data.prescription_document_id, data.transport_document_id):
            if doc_id is not None and self.session.get(Document, doc_id) is None:
                raise ValueError("Documento non trovato")

        # Omitted attachments stay linked. Explicit null detaches a document.
        if "vet_id" in data.model_fields_set:
            therapy.vet = self._get_vet(data.vet_id)
        fields = data.model_dump(exclude_unset=True, exclude={"vet_id"})
        for field, value in fields.items():
            setattr(therapy, field, value)
        self.session.flush()
        return TherapyRead.model_validate(therapy)

    def attach_document(
        self,
        therapy_id: int,
        animal_id: int,
        doc_type: str,
        document_id: int,
    ) -> TherapyRead:
        therapy = self.session.execute(
            select(Therapy).where(
                Therapy.id == therapy_id, Therapy.animal_id == animal_id
            )
        ).scalar_one_or_none()

        if therapy is None:
            raise NoResultFound(f"Therapy {therapy_id} not found")

        if doc_type == "prescription":
            therapy.prescription_document_id = document_id
        elif doc_type == "transport":
            therapy.transport_document_id = document_id
        else:
            raise ValueError(f"Invalid doc_type: {doc_type}")

        self.session.flush()
        return TherapyRead.model_validate(therapy)

    def delete_therapy(
        self, therapy_id: int, animal_id: int, user_id: int | None = None
    ) -> TherapyRead:
        therapy = self.session.execute(
            select(Therapy).where(
                Therapy.id == therapy_id,
                Therapy.animal_id == animal_id,
                Therapy.deleted_at.is_(None),
            )
        ).scalar_one_or_none()

        if therapy is None:
            raise NoResultFound(f"Therapy {therapy_id} not found")

        therapy.deleted_at = datetime.utcnow()

        log = AnimalLog(
            animal_id=animal_id,
            event=AnimalEvent.therapy_deleted.value,
            data={"description": therapy.description},
            user_id=user_id,
        )
        self.session.add(log)
        self.session.flush()
        return TherapyRead.model_validate(therapy)

    def end_therapy(self, therapy_id: int, animal_id: int) -> TherapyRead:
        therapy = self.session.execute(
            select(Therapy).where(
                Therapy.id == therapy_id, Therapy.animal_id == animal_id
            )
        ).scalar_one_or_none()

        if therapy is None:
            raise NoResultFound(f"Therapy {therapy_id} not found")

        therapy.end_date = date.today()
        self.session.flush()

        return TherapyRead.model_validate(therapy)

    def get_reminders(
        self, structure_ids: list[int], days: int = 30
    ) -> list[TherapyReminder]:
        rows = self.session.execute(
            select(Therapy, Animal.id, Animal.code, Animal.name)
            .join(Animal, Therapy.animal_id == Animal.id)
            .where(
                or_(Therapy.end_date.is_(None), Therapy.end_date >= date.today()),
                Therapy.deleted_at.is_(None),
                Therapy.reminder_value.is_not(None),
                Therapy.reminder_unit.is_not(None),
                Animal.deleted_at.is_(None),
                Animal.structure_id.in_(structure_ids),
            )
        ).all()

        cutoff = date.today() + timedelta(days=days)
        results: list[TherapyReminder] = []

        for therapy, animal_id, animal_code, animal_name in rows:
            next_due = _next_due_date(
                therapy.start_date,
                therapy.reminder_value,
                ReminderUnit(therapy.reminder_unit),
            )
            if next_due <= cutoff and (not therapy.end_date or next_due <= therapy.end_date):
                results.append(
                    TherapyReminder(
                        therapy_id=therapy.id,
                        animal_id=animal_id,
                        animal_code=animal_code,
                        animal_name=animal_name,
                        description=therapy.description,
                        next_due_date=next_due,
                        reminder_value=therapy.reminder_value,
                        reminder_unit=ReminderUnit(therapy.reminder_unit),
                    )
                )

        results.sort(key=lambda r: r.next_due_date)
        return results

    def get_by_animal(self, animal_id: int) -> list[TherapyRead]:
        rows = (
            self.session.execute(
                select(Therapy)
                .where(
                    Therapy.animal_id == animal_id,
                    Therapy.deleted_at.is_(None),
                )
                .order_by(Therapy.start_date.desc())
            )
            .scalars()
            .all()
        )
        return [TherapyRead.model_validate(r) for r in rows]
