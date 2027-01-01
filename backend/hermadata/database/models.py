from datetime import date, datetime

from sqlalchemy import (
    DECIMAL,
    JSON,
    Boolean,
    Date,
    DateTime,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
    true,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship
from sqlalchemy.sql import expression, func

from hermadata.constants import (
    AnimalFur,
    AnimalSize,
    AnimalStage,
    EntryType,
    ExitType,
    ReminderUnit,
    StructureType,
)


class Base(DeclarativeBase):
    pass


class Structure(Base):
    __tablename__ = "structure"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(100))
    city_id: Mapped[str | None] = mapped_column(
        ForeignKey("comune.id"), nullable=True
    )
    address: Mapped[str | None] = mapped_column(String(200), nullable=True)
    structure_type: Mapped[StructureType] = mapped_column(
        String(1), nullable=False
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(), server_default=func.now()
    )
    updated_at: Mapped[datetime | None] = mapped_column(
        DateTime(), server_onupdate=func.now(), nullable=True
    )


class Animal(Base):
    __tablename__ = "animal"
    id: Mapped[int] = mapped_column(primary_key=True)
    code: Mapped[str] = mapped_column(String(13), unique=True)
    race_id: Mapped[str] = mapped_column(ForeignKey("race.id"))

    stage: Mapped[AnimalStage] = mapped_column(String(1), nullable=True)

    name: Mapped[str | None] = mapped_column(String(100), nullable=True)
    chip_code: Mapped[str] = mapped_column(
        String(100), nullable=True, unique=True
    )
    chip_code_set: Mapped[bool] = mapped_column(
        server_default=expression.false(), default=False
    )
    breed_id: Mapped[str | None] = mapped_column(
        ForeignKey("breed.id"), nullable=True
    )
    sex: Mapped[int | None] = mapped_column(nullable=True)
    birth_date: Mapped[date | None] = mapped_column(Date(), nullable=True)
    in_shelter_from: Mapped[datetime | None] = mapped_column(
        DateTime(), nullable=True
    )

    sterilized: Mapped[bool | None] = mapped_column(nullable=True)
    adoptable: Mapped[bool | None] = mapped_column(nullable=True)
    adoptability_index: Mapped[int | None] = mapped_column(nullable=True)
    # behaviour: Mapped[str] = mapped_column(String(100), nullable=True)
    color: Mapped[int | None] = mapped_column(Integer(), nullable=True)
    size: Mapped[AnimalSize | None] = mapped_column(Integer(), nullable=True)
    fur: Mapped[AnimalFur | None] = mapped_column(Integer(), nullable=True)
    # features: Mapped[str] = mapped_column(String(100), nullable=True)

    created_at: Mapped[datetime] = mapped_column(
        DateTime(), server_default=func.now()
    )
    updated_at: Mapped[datetime | None] = mapped_column(
        DateTime(), server_onupdate=func.now(), nullable=True
    )
    deleted_at: Mapped[datetime | None] = mapped_column(
        DateTime(), nullable=True
    )

    notes: Mapped[str] = mapped_column(Text(), nullable=True)

    structure_id: Mapped[int] = mapped_column(
        ForeignKey("structure.id"), nullable=False
    )

    entries: Mapped[list["AnimalEntry"]] = relationship(
        back_populates="animal"
    )
    adoptions: Mapped[list["Adoption"]] = relationship(back_populates="animal")
    logs: Mapped[list["AnimalLog"]] = relationship(back_populates="animal")


class AnimalEntry(Base):
    __tablename__ = "animal_entry"

    id: Mapped[int] = mapped_column(primary_key=True)
    animal: Mapped[Animal] = relationship(back_populates="entries")

    animal_id: Mapped[int] = mapped_column(ForeignKey("animal.id"))

    entry_type: Mapped[EntryType] = mapped_column(String(1))
    entry_date: Mapped[date] = mapped_column(Date(), nullable=True)

    origin_city_code: Mapped[str] = mapped_column(String(4))

    exit_date: Mapped[date] = mapped_column(Date(), nullable=True)
    exit_type: Mapped[ExitType] = mapped_column(String(1), nullable=True)

    entry_notes: Mapped[str] = mapped_column(Text, nullable=True)
    exit_notes: Mapped[str] = mapped_column(Text, nullable=True)

    without_chip: Mapped[bool] = mapped_column(
        server_default=expression.false(), default=False
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(), server_default=func.now()
    )
    updated_at: Mapped[datetime | None] = mapped_column(
        DateTime(), server_onupdate=func.now(), nullable=True
    )

    current: Mapped[bool] = mapped_column(server_default=expression.true())


class FurColor(Base):
    __tablename__ = "fur_color"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(100), unique=True)

    created_at: Mapped[datetime] = mapped_column(
        DateTime(), server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(), server_onupdate=func.now(), nullable=True
    )


class AnimalEventType(Base):
    __tablename__ = "animal_event_type"
    code: Mapped[str] = mapped_column(String(10), primary_key=True)
    description: Mapped[str] = mapped_column(String(255))
    category: Mapped[str] = mapped_column(String(50))


class AnimalLog(Base):
    __tablename__ = "animal_log"

    id: Mapped[int] = mapped_column(primary_key=True)
    animal: Mapped[Animal] = relationship(back_populates="logs")

    animal_id: Mapped[int] = mapped_column(ForeignKey("animal.id"))
    user_id: Mapped[int | None] = mapped_column(
        ForeignKey("users.id"), nullable=True
    )

    event: Mapped[str] = mapped_column(ForeignKey("animal_event_type.code"))
    event_type: Mapped[AnimalEventType] = relationship()

    data: Mapped[dict] = mapped_column(JSON, nullable=True)

    created_at: Mapped[datetime] = mapped_column(
        DateTime(), server_default=func.now()
    )


class Adoption(Base):
    __tablename__ = "adoption"
    id: Mapped[int] = mapped_column(primary_key=True)
    animal: Mapped[Animal] = relationship(back_populates="adoptions")

    animal_id: Mapped[int] = mapped_column(ForeignKey("animal.id"))
    animal_entry_id: Mapped[int] = mapped_column(ForeignKey("animal_entry.id"))

    adopter_id: Mapped[int] = mapped_column(ForeignKey("adopter.id"))

    location_address: Mapped[str] = mapped_column(String(100))
    location_city_code: Mapped[str] = mapped_column(String(4))

    created_at: Mapped[datetime] = mapped_column(
        DateTime(), server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(), server_onupdate=func.now(), nullable=True
    )
    completed_at: Mapped[datetime | None] = mapped_column(
        DateTime(), nullable=True
    )
    # adoptions can be returned, making the adoption null
    returned_at: Mapped[datetime | None] = mapped_column(
        DateTime(), nullable=True
    )
    # set when an exit is deleted by a superuser: the adoption is voided
    deleted_at: Mapped[datetime | None] = mapped_column(
        DateTime(), nullable=True
    )


# class Person(Base):
#     __tablename__ = "person"
#     id: Mapped[int] = mapped_column(primary_key=True)
#     name: Mapped[str] = mapped_column(String(100))
#     surname: Mapped[str] = mapped_column(String(100))
#     fiscal_code: Mapped[str] = mapped_column(String(16))
#     birth_city_code: Mapped[str] = mapped_column(String(4))
#     birth_date: Mapped[Date] = mapped_column(Date())
#     residence_city_code: Mapped[str] = mapped_column(String(4))
#     phone: Mapped[str] = mapped_column(String(15))

#     created_at: Mapped[datetime] = mapped_column(
#         DateTime(), server_default=func.now()
#     )
#     updated_at: Mapped[datetime] = mapped_column(
#         DateTime(), server_onupdate=func.now(), nullable=True
#     )


class Adopter(Base):
    __tablename__ = "adopter"
    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(100))
    surname: Mapped[str] = mapped_column(String(100))
    fiscal_code: Mapped[str] = mapped_column(String(16))
    birth_city_code: Mapped[str] = mapped_column(String(4))
    birth_date: Mapped[Date] = mapped_column(Date())
    residence_city_code: Mapped[str] = mapped_column(String(4))
    phone: Mapped[str] = mapped_column(String(15))
    document_type: Mapped[str] = mapped_column(String(3), nullable=True)
    document_number: Mapped[str] = mapped_column(String(20), nullable=True)
    document_release_date: Mapped[Date] = mapped_column(Date(), nullable=True)
    document_issuer: Mapped[str | None] = mapped_column(String(255))

    created_at: Mapped[datetime] = mapped_column(
        DateTime(), server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(), server_onupdate=func.now(), nullable=True
    )


class Vet(Base):
    __tablename__ = "vet"
    id: Mapped[int] = mapped_column(primary_key=True)

    business_name: Mapped[str] = mapped_column(String(100))
    fiscal_code: Mapped[str] = mapped_column(String(100))

    name: Mapped[str] = mapped_column(String(100), nullable=True)
    surname: Mapped[str] = mapped_column(String(100), nullable=True)

    phone: Mapped[str | None] = mapped_column(String(20), nullable=True)
    email: Mapped[str | None] = mapped_column(String(255), nullable=True)
    address: Mapped[str | None] = mapped_column(String(255), nullable=True)
    city_code: Mapped[str | None] = mapped_column(
        ForeignKey("comune.id"), nullable=True
    )
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)

    created_at: Mapped[datetime] = mapped_column(
        DateTime(), server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(), server_onupdate=func.now(), nullable=True
    )


class VetDocument(Base):
    """A document uploaded on a vet's profile (invoice or other)."""

    __tablename__ = "vet_document"
    id: Mapped[int] = mapped_column(primary_key=True)

    vet_id: Mapped[int] = mapped_column(ForeignKey("vet.id"))
    document_id: Mapped[int] = mapped_column(ForeignKey("document.id"))
    kind: Mapped[str] = mapped_column(String(1))
    document_date: Mapped[date] = mapped_column(Date())
    # Invoice only
    amount: Mapped[float | None] = mapped_column(DECIMAL(15, 2), nullable=True)
    causal: Mapped[str | None] = mapped_column(String(255), nullable=True)
    description: Mapped[str | None] = mapped_column(String(255), nullable=True)

    created_at: Mapped[datetime] = mapped_column(
        DateTime(), server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(), server_onupdate=func.now(), nullable=True
    )
    deleted_at: Mapped[datetime | None] = mapped_column(
        DateTime(), nullable=True
    )


class VetServiceRecord(Base):
    __tablename__ = "vet_service_record"
    id: Mapped[int] = mapped_column(primary_key=True)

    causal: Mapped[str] = mapped_column(String(100))

    price: Mapped[int] = mapped_column(DECIMAL(15, 2))

    vet_id: Mapped[int] = mapped_column(ForeignKey("vet.id"))

    animal_id: Mapped[int] = mapped_column(ForeignKey("animal.id"))

    performed_at: Mapped[datetime] = mapped_column(Date())

    created_at: Mapped[datetime] = mapped_column(
        DateTime(), server_default=func.now()
    )


class Race(Base):
    __tablename__ = "race"
    id: Mapped[str] = mapped_column(String(1), primary_key=True)
    name: Mapped[str] = mapped_column(String(100), unique=True)

    created_at: Mapped[datetime] = mapped_column(
        DateTime(), server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(), server_onupdate=func.now(), nullable=True
    )


class Breed(Base):
    __tablename__ = "breed"
    id: Mapped[int] = mapped_column(primary_key=True)

    name: Mapped[str] = mapped_column(String(100))
    race_id: Mapped[str] = mapped_column(ForeignKey("race.id"))

    created_at: Mapped[datetime] = mapped_column(
        DateTime(), server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(), server_onupdate=func.now(), nullable=True
    )

    __table_args__ = (
        UniqueConstraint("name", "race_id", name="unique_breed"),
    )


class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(primary_key=True)

    name: Mapped[str] = mapped_column(String(100), nullable=True)
    surname: Mapped[str] = mapped_column(String(100), nullable=True)

    email: Mapped[str] = mapped_column(String(100), unique=True)

    hashed_password: Mapped[str] = mapped_column(String(1024))

    is_active: Mapped[bool] = mapped_column(Boolean(), default=False)
    is_superuser: Mapped[bool] = mapped_column(Boolean(), default=False)

    role_id: Mapped[int] = mapped_column(
        ForeignKey("user_roles.id"), nullable=True
    )

    city_codes: Mapped[list[str] | None] = mapped_column(JSON, nullable=True)

    # bumped to invalidate every token issued before the change
    token_version: Mapped[int] = mapped_column(
        Integer, default=0, server_default="0"
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(), server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(), server_onupdate=func.now(), nullable=True
    )
    deleted_at: Mapped[datetime] = mapped_column(DateTime(), nullable=True)


class UserRole(Base):
    __tablename__ = "user_roles"

    id: Mapped[int] = mapped_column(primary_key=True)

    name: Mapped[str] = mapped_column(String(50))

    created_at: Mapped[datetime] = mapped_column(
        DateTime(), server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(), server_onupdate=func.now(), nullable=True
    )


class UserRolePermission(Base):
    __tablename__ = "user_role_permissions"

    id: Mapped[int] = mapped_column(primary_key=True)

    role_id: Mapped[int] = mapped_column(ForeignKey("user_roles.id"))
    permission_code: Mapped[str] = mapped_column(String(3))

    created_at: Mapped[datetime] = mapped_column(
        DateTime(), server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(), server_onupdate=func.now(), nullable=True
    )


class UserPermission(Base):
    """Per-user permission override on top of the role permissions.

    granted=True explicitly grants the permission, granted=False
    explicitly revokes it even if the user's role grants it.
    """

    __tablename__ = "user_permissions"

    id: Mapped[int] = mapped_column(primary_key=True)

    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    permission_code: Mapped[str] = mapped_column(
        String(3), ForeignKey("permissions.code")
    )
    granted: Mapped[bool] = mapped_column(Boolean())

    created_at: Mapped[datetime] = mapped_column(
        DateTime(), server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(), server_onupdate=func.now(), nullable=True
    )

    __table_args__ = (
        UniqueConstraint(
            "user_id", "permission_code", name="unique_user_permission"
        ),
    )


class Permission(Base):
    __tablename__ = "permissions"

    code: Mapped[str] = mapped_column(String(3), primary_key=True)
    description: Mapped[str] = mapped_column(String(255), nullable=True)

    created_at: Mapped[datetime] = mapped_column(
        DateTime(), server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(), server_onupdate=func.now(), nullable=True
    )


# class Procedure(Base):
#     __tablename__ = "procedure"
#     id: Mapped[int] = mapped_column(primary_key=True)

#     kind_id: Mapped[int] = mapped_column(ForeignKey("procedure_kind.id"))
#     status: Mapped[int] = mapped_column(server_default=text("0"))

#     created_at: Mapped[datetime] = mapped_column(
#         DateTime(), server_default=func.now()
#     )
#     updated_at: Mapped[datetime] = mapped_column(
#         DateTime(), server_onupdate=func.now(), nullable=True
#     )
#     closed_at: Mapped[datetime] = mapped_column(DateTime(), nullable=True)


# class ProcedureKind(Base):
#     __tablename__ = "procedure_kind"

#     id: Mapped[int] = mapped_column(primary_key=True)
#     name: Mapped[str] = mapped_column(String(50))

#     created_at: Mapped[datetime] = mapped_column(
#         DateTime(), server_default=func.now()
#     )
#     updated_at: Mapped[datetime] = mapped_column(
#         DateTime(), server_onupdate=func.now(), nullable=True
#     )


class Document(Base):
    """physical document attached to a procedure"""

    __tablename__ = "document"
    id: Mapped[int] = mapped_column(primary_key=True)
    storage_service: Mapped[str] = mapped_column(String(2))
    key: Mapped[str] = mapped_column(String(40))
    storage_service: Mapped[str] = mapped_column(String(2))
    filename: Mapped[str] = mapped_column(String(100))
    mimetype: Mapped[str] = mapped_column(String(50))

    # True when the document was manually uploaded by the user;
    # False when it was generated automatically (e.g. rendered from a template).
    # This is NOT a readiness/availability flag.
    is_uploaded: Mapped[str] = mapped_column(Boolean, nullable=False)

    created_at: Mapped[datetime] = mapped_column(
        DateTime(), server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(), server_onupdate=func.now(), nullable=True
    )


class DocumentKind(Base):
    __tablename__ = "document_kind"
    id: Mapped[int] = mapped_column(primary_key=True)
    code: Mapped[str] = mapped_column(String(3), unique=True)
    name: Mapped[str] = mapped_column(String(50), unique=True)

    uploadable: Mapped[bool] = mapped_column(
        Boolean(), server_default=true(), default=True
    )
    rendered: Mapped[bool] = mapped_column(
        Boolean(), server_default=true(), default=True
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(), server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(), server_onupdate=func.now(), nullable=True
    )


class DocumentPermission(Base):
    __tablename__ = "document_permissions"
    id: Mapped[int] = mapped_column(primary_key=True)

    role_id: Mapped[int] = mapped_column(
        ForeignKey("user_roles.id"), nullable=True
    )
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), nullable=True)
    document_kind_id: Mapped[int] = mapped_column(
        ForeignKey("document_kind.id")
    )
    document_id: Mapped[int] = mapped_column(
        ForeignKey("document.id"), nullable=True
    )
    can_view: Mapped[bool] = mapped_column(
        Boolean(), server_default=true(), default=True
    )
    can_upload: Mapped[bool] = mapped_column(
        Boolean(), server_default=true(), default=True
    )
    can_delete: Mapped[bool] = mapped_column(
        Boolean(), server_default=true(), default=True
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(), server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(), server_onupdate=func.now(), nullable=True
    )


class AnimalDocument(Base):
    __tablename__ = "animal_document"
    id: Mapped[int] = mapped_column(primary_key=True)

    title: Mapped[str] = mapped_column(String(100), nullable=True)
    animal_id: Mapped[int] = mapped_column(ForeignKey("animal.id"))
    document_id: Mapped[int] = mapped_column(ForeignKey("document.id"))
    document_kind_id = mapped_column(ForeignKey("document_kind.id"))
    # Set for documents tied to a specific entry/exit event (adoption,
    # variation, entry/exit comms, ...). Null for general animal documents.
    animal_entry_id: Mapped[int | None] = mapped_column(
        ForeignKey("animal_entry.id"), nullable=True
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(), server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(), server_onupdate=func.now(), nullable=True
    )
    deleted_at: Mapped[datetime | None] = mapped_column(
        DateTime(), nullable=True
    )
    # True when the data this (rendered) document embeds has since been
    # edited, so the document is stale and should be re-rendered.
    dirty: Mapped[bool] = mapped_column(
        Boolean, server_default=expression.false(), default=False
    )

    __table_args__ = (
        UniqueConstraint(
            "animal_id",
            "document_id",
            "document_kind_id",
            name="unique_animal_document",
        ),
    )


# class ProcedureDocument(Base):
#     __tablename__ = "procedure_document_checklist"
#     procedure_id: Mapped[int] = mapped_column(
#         ForeignKey("procedure.id"), primary_key=True
#     )
#     document_id: Mapped[int] = mapped_column(
#         ForeignKey("document.id"), primary_key=True
#     )

#     created_at: Mapped[datetime] = mapped_column(
#         DateTime(), server_default=func.now()
#     )
#     updated_at: Mapped[datetime] = mapped_column(
#         DateTime(), server_onupdate=func.now(), nullable=True
#     )


# class ProcedureDocumentChecklist(Base):
#     __tablename__ = "procedure_document"
#     procedure_kind_id: Mapped[int] = mapped_column(
#         ForeignKey("procedure_kind.id"), primary_key=True
#     )
#     document_kind_id: Mapped[int] = mapped_column(
#         ForeignKey("document_kind.id"), primary_key=True
#     )

#     created_at: Mapped[datetime] = mapped_column(
#         DateTime(), server_default=func.now()
#     )
#     updated_at: Mapped[datetime] = mapped_column(
#         DateTime(), server_onupdate=func.now(), nullable=True
#     )


class AnimalImage(Base):
    __tablename__ = "animal_image"

    id: Mapped[int] = mapped_column(primary_key=True)
    animal_id: Mapped[int] = mapped_column(ForeignKey("animal.id"))
    key: Mapped[str] = mapped_column(String(40))
    mimetype: Mapped[str] = mapped_column(String(50))
    filename: Mapped[str] = mapped_column(String(255))
    is_profile: Mapped[bool] = mapped_column(
        Boolean, server_default=expression.false(), default=False
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(), server_default=func.now()
    )


class MedicalActivity(Base):
    __tablename__ = "medical_activity"

    id: Mapped[int] = mapped_column(primary_key=True)

    animal_id: Mapped[int] = mapped_column(ForeignKey(Animal.id))

    vet_id: Mapped[int] = mapped_column(ForeignKey(Vet.id), nullable=True)

    name: Mapped[str] = mapped_column(String(100))

    notes: Mapped[str] = mapped_column(Text(), nullable=True)

    from_date: Mapped[date] = mapped_column(nullable=True)

    to_date: Mapped[date] = mapped_column(nullable=True)

    recurrence_type: Mapped[str] = mapped_column(String(10), nullable=True)
    recurrence_value: Mapped[int] = mapped_column(nullable=True)

    scheduled_date: Mapped[date] = mapped_column(nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(), server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(), server_onupdate=func.now(), nullable=True
    )


class MedicalActivityRecord(Base):
    # TODO: add user id which performed the recurrent medical_activity
    __tablename__ = "medical_activity_record"
    id: Mapped[int] = mapped_column(primary_key=True)

    medical_activity_id: Mapped[int] = mapped_column(
        ForeignKey(MedicalActivity.id)
    )

    notes: Mapped[str] = mapped_column(Text(), nullable=True)

    created_at: Mapped[datetime] = mapped_column(
        DateTime(), server_default=func.now()
    )


class Therapy(Base):
    __tablename__ = "therapy"

    vet_id: Mapped[int | None] = mapped_column(ForeignKey("vet.id"))
    vet: Mapped[Vet | None] = relationship(lazy="joined")

    id: Mapped[int] = mapped_column(primary_key=True)
    animal_id: Mapped[int] = mapped_column(ForeignKey("animal.id"))
    start_date: Mapped[date] = mapped_column(Date(), nullable=False)
    end_date: Mapped[date | None] = mapped_column(Date(), nullable=True)
    description: Mapped[str] = mapped_column(Text(), nullable=False)
    reminder_value: Mapped[int | None] = mapped_column(
        Integer(), nullable=True
    )
    reminder_unit: Mapped[ReminderUnit | None] = mapped_column(
        String(10), nullable=True
    )
    prescription_document_id: Mapped[int | None] = mapped_column(
        ForeignKey("document.id"), nullable=True
    )
    transport_document_id: Mapped[int | None] = mapped_column(
        ForeignKey("document.id"), nullable=True
    )
    animal_log_id: Mapped[int | None] = mapped_column(
        ForeignKey("animal_log.id"), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(), server_default=func.now()
    )
    updated_at: Mapped[datetime | None] = mapped_column(
        DateTime(), server_onupdate=func.now(), nullable=True
    )
    deleted_at: Mapped[datetime | None] = mapped_column(
        DateTime(), nullable=True
    )


class Provincia(Base):
    __tablename__ = "provincia"
    id: Mapped[str] = mapped_column(String(2), primary_key=True)
    name: Mapped[str] = mapped_column(String(50))


class Comune(Base):
    __tablename__ = "comune"
    id: Mapped[str] = mapped_column(String(4), primary_key=True)
    provincia: Mapped[str] = mapped_column(ForeignKey("provincia.id"))
    name: Mapped[str] = mapped_column(String(100))
    # Favourite comuni are listed first in every comune picker
    favourite: Mapped[bool] = mapped_column(
        server_default=expression.false(), default=False
    )


class AnimalHealthActivity(Base):
    __tablename__ = "animal_health_activity"

    id: Mapped[int] = mapped_column(primary_key=True)
    animal_id: Mapped[int] = mapped_column(ForeignKey("animal.id"), index=True)
    # HealthActivityCategory: vaccine, vet visit or other
    category: Mapped[str] = mapped_column(
        String(3), server_default="ALT", default="ALT"
    )
    activity_date: Mapped[date] = mapped_column(Date())
    # Vaccine name, visit reason/outcome or free description
    description: Mapped[str] = mapped_column(Text())
    # Vet who performed the vaccine or the visit
    vet_id: Mapped[int | None] = mapped_column(
        ForeignKey("vet.id"), nullable=True
    )
    # Vaccines only: batch (lotto) and booster (richiamo) date
    vaccine_batch: Mapped[str | None] = mapped_column(
        String(50), nullable=True
    )
    next_due_date: Mapped[date | None] = mapped_column(Date(), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(), server_default=func.now()
    )
    updated_at: Mapped[datetime | None] = mapped_column(
        DateTime(), onupdate=func.now(), nullable=True
    )
    deleted_at: Mapped[datetime | None] = mapped_column(
        DateTime(), nullable=True
    )


class AnimalHealthActivityDocument(Base):
    """A document (certificate, report, ...) attached to a health event."""

    __tablename__ = "animal_health_activity_document"

    id: Mapped[int] = mapped_column(primary_key=True)
    health_activity_id: Mapped[int] = mapped_column(
        ForeignKey("animal_health_activity.id"), index=True
    )
    document_id: Mapped[int] = mapped_column(ForeignKey("document.id"))
    created_at: Mapped[datetime] = mapped_column(
        DateTime(), server_default=func.now()
    )
