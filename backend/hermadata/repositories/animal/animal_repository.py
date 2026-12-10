import json
import logging
from datetime import date, datetime, timedelta, timezone

from pydantic import validate_call
from sqlalchemy import (
    and_,
    case,
    delete,
    func,
    insert,
    or_,
    select,
    text,
    update,
)
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import aliased

from hermadata.constants import (
    ENTRY_TIED_DOC_KIND_CODES,
    EXIT_DOC_KIND_CODES,
    HEALTHCARE_STAGE_ENTRY_TYPES,
    PRO_BONO_ENTRY_TYPES,
    RERENDERABLE_DOC_KIND_CODES,
    WITHOUT_CHIP_ENTRY_TYPES,
    AnimalEvent,
    EntryType,
    ExitType,
    is_exit_type_allowed_for_race,
)
from hermadata.database.models import (
    Adopter,
    Adoption,
    Animal,
    AnimalDocument,
    AnimalEntry,
    AnimalEventType,
    AnimalImage,
    AnimalLog,
    Breed,
    Comune,
    Document,
    DocumentKind,
    FurColor,
    MedicalActivity,
    MedicalActivityRecord,
    Race,
    Structure,
    VetServiceRecord,
)
from hermadata.errors import APIException
from hermadata.models import PaginationResult, UtilElement
from hermadata.reports.report_generator import (
    AdopterVariables,
    AnimalVariables,
    ReportAdoptionVariables,
    ReportVariationVariables,
    StructureVariables,
)
from hermadata.repositories import SQLBaseRepository
from hermadata.repositories.adopter_repository import AdopterModel
from hermadata.repositories.animal.models import (
    AddMedicalRecordModel,
    AdoptionModel,
    AnimalDaysItem,
    AnimalDaysQuery,
    AnimalDaysResult,
    AnimalDocumentModel,
    AnimalEntriesItem,
    AnimalEntriesQuery,
    AnimalEntryModel,
    AnimalExit,
    AnimalExitsItem,
    AnimalExitsQuery,
    AnimalFamily,
    AnimalGetQuery,
    AnimalImageModel,
    AnimalListReportItem,
    AnimalListReportItemQuery,
    AnimalLogModel,
    AnimalModel,
    AnimalOverviewQuery,
    AnimalOverviewResult,
    AnimalPresenceItem,
    AnimalQueryModel,
    AnimalReportResult,
    AnimalSearchModel,
    AnimalSearchResult,
    AnimalSearchResultQuery,
    AnimalStatsQuery,
    AnimalStatsResult,
    CompleteEntryModel,
    ExitCheckResult,
    FamilyAnimal,
    FurColorName,
    MedicalActivityModel,
    NewAdoption,
    NewAnimalDocument,
    NewAnimalLogModel,
    NewAnimalModel,
    NewEntryModel,
    UpdateAnimalEntryModel,
    UpdateAnimalFamily,
    UpdateAnimalModel,
)
from hermadata.time_utils import get_now, get_today

logger = logging.getLogger(__name__)

ADOPTER_EXIT_TYPES: list[ExitType] = [
    ExitType.adoption,
    ExitType.temporary_adoption,
    ExitType.custody,
    ExitType.return_,
]

EXIT_REQUIRED_DATA: dict[str, tuple] = {
    "C": [
        Animal.chip_code,
        Animal.fur,
        Animal.color,
        Animal.breed_id,
        Animal.sex,
        Animal.birth_date,
        # Animal.sterilized,
        Animal.size,
    ],
    "G": [
        Animal.fur,
        Animal.color,
        Animal.breed_id,
        Animal.sex,
        Animal.birth_date,
        # Animal.sterilized,
        Animal.size,
    ],
}


class EntryNotCompleteException(APIException):
    pass


class MoveBeforeEntryException(APIException):
    pass


class AnimalNotPresentException(APIException):
    pass


class NoRequiredExitDataException(APIException):
    pass


class ExitTypeNotAllowedForRaceException(APIException):
    pass


class AnimalWithoutChipCodeException(APIException):
    pass


class ExistingChipCodeException(Exception):
    def __init__(self, *args: object, animal_id: int) -> None:
        self.animal_id = animal_id
        super().__init__(*args)


class NotAShelterStructureException(APIException):
    pass


class ExitNotValidException(Exception):
    pass


class ExistingAdoptionException(Exception):
    pass


class DocumentEntryRequiredException(APIException):
    pass


class DocumentNotRerenderableException(APIException):
    pass


class InvalidAnimalFamily(ValueError):
    pass


class ParentSexConflictException(APIException):
    pass


class SQLAnimalRepository(SQLBaseRepository):
    animal_birth_date_to_age = func.TIMESTAMPDIFF(
        text("year"), Animal.birth_date, func.current_date()
    )

    def add_log(
        self, animal_id: int, data: NewAnimalLogModel
    ) -> AnimalLogModel:
        """Add a manual log entry for an animal"""
        log = AnimalLog(
            animal_id=animal_id,
            event=data.event,
            data=data.data,
            user_id=data.user_id,
        )
        self.session.add(log)
        self.session.flush()

        event_type = self.session.execute(
            select(
                AnimalEventType.description, AnimalEventType.category
            ).where(AnimalEventType.code == log.event)
        ).one_or_none()

        return AnimalLogModel(
            id=log.id,
            animal_id=log.animal_id,
            event=log.event,
            event_description=event_type.description
            if event_type
            else log.event,
            event_category=event_type.category if event_type else "manual",
            data=log.data,
            user_id=log.user_id,
            created_at=log.created_at,
        )

    def get_logs(self, animal_id: int) -> list[AnimalLogModel]:
        """Get all logs for an animal"""
        results = self.session.execute(
            select(
                AnimalLog,
                AnimalEventType.description,
                AnimalEventType.category,
            )
            .join(AnimalEventType, AnimalLog.event == AnimalEventType.code)
            .where(AnimalLog.animal_id == animal_id)
            .order_by(AnimalLog.created_at.desc())
        ).all()

        return [
            AnimalLogModel(
                id=log.id,
                animal_id=log.animal_id,
                event=log.event,
                event_description=description,
                event_category=category,
                data=log.data,
                user_id=log.user_id,
                created_at=log.created_at,
            )
            for log, description, category in results
        ]

    def save(self, model: AnimalModel):
        result = self.session.execute(
            insert(Animal).values(
                code=model.code,
                race_id=model.race_id,
            )
        )
        self.session.flush()
        return result

    def new_animal(
        self, data: NewAnimalModel, user_id: int | None = None
    ) -> str:
        code = self.generate_code(
            race_id=data.race_id,
            rescue_city_code=data.rescue_city_code,
            rescue_date=get_today(),
        )

        # Determine if in_shelter_from should be set
        # If healthcare_stage is True, don't set in_shelter_from
        in_shelter_from = None
        if not data.healthcare_stage and (
            data.race_id == "G"
            or data.entry_type not in HEALTHCARE_STAGE_ENTRY_TYPES
        ):
            in_shelter_from = get_now()

        animal = Animal(
            code=code,
            race_id=data.race_id,
            in_shelter_from=in_shelter_from,
            structure_id=data.structure_id,
        )
        animal_entry = AnimalEntry(
            animal=animal,
            entry_type=data.entry_type,
            origin_city_code=data.rescue_city_code,
            without_chip=data.without_chip
            or data.entry_type in WITHOUT_CHIP_ENTRY_TYPES,
        )
        event_log = AnimalLog(
            animal=animal,
            event=AnimalEvent.create.value,
            data=data.model_dump(),
            user_id=user_id,
        )
        self.session.add(animal)
        self.session.add(animal_entry)
        self.session.add(event_log)
        self.session.flush()
        return code

    def add_entry(
        self, animal_id: int, data: NewEntryModel, user_id: int | None = None
    ) -> int:
        animal = self.session.execute(
            select(Animal).where(
                Animal.id == animal_id, Animal.deleted_at.is_(None)
            )
        ).scalar_one()

        last_entry_id, exit_date = self.session.execute(
            select(AnimalEntry.id, AnimalEntry.exit_date).where(
                AnimalEntry.animal_id == animal_id,
                AnimalEntry.current.is_(True),
            )
        ).first()

        if not exit_date:
            raise Exception(
                f"animal id {animal_id} has already an active entry"
            )

        adoptions_update = self.session.execute(
            update(Adoption)
            .where(
                Adoption.animal_id == animal_id,
                Adoption.animal_entry_id == last_entry_id,
                Adoption.returned_at.is_(None),
                Adoption.deleted_at.is_(None),
            )
            .values(returned_at=get_today())
        )
        if adoptions_update.rowcount == 1:
            logger.info(
                "adoption closed by new entry for animal %s", animal_id
            )
        self.session.execute(
            update(AnimalEntry)
            .where(
                AnimalEntry.animal_id == animal_id,
                AnimalEntry.current.is_(True),
            )
            .values(current=False)
        )

        # Update in_shelter_from if applicable
        # If healthcare_stage is True, don't set in_shelter_from
        if not data.healthcare_stage and (
            animal.race_id == "G"
            or data.entry_type not in HEALTHCARE_STAGE_ENTRY_TYPES
        ):
            animal.in_shelter_from = get_now()

        new_entry = AnimalEntry(
            animal_id=animal_id,
            entry_type=data.entry_type,
            origin_city_code=data.rescue_city_code,
            without_chip=data.without_chip
            or data.entry_type in WITHOUT_CHIP_ENTRY_TYPES,
        )

        self.session.add(new_entry)
        new_entry_id = new_entry.id
        event_log = AnimalLog(
            animal_id=animal_id,
            event=AnimalEvent.new_entry.value,
            data=data.model_dump(),
            user_id=user_id,
        )
        self.session.add(event_log)
        self.session.flush()

        return new_entry_id

    def get_current_entry_id(self, animal_id: int) -> int:
        """Return the id of the animal's current entry."""
        return self.session.execute(
            select(AnimalEntry.id).where(
                AnimalEntry.animal_id == animal_id,
                AnimalEntry.current.is_(True),
            )
        ).scalar_one()

    def check_complete_entry_needed(self, animal_id: int) -> bool:
        check = self.session.execute(
            select(AnimalEntry.id).where(
                AnimalEntry.animal_id == animal_id,
                AnimalEntry.current.is_(True),
                AnimalEntry.entry_date.is_(None),
            )
        )

        return check is not None

    def _family_animals(self, city_codes: list[str] | None):
        query = select(Animal.id, Animal.code, Animal.name, Animal.sex).where(
            Animal.deleted_at.is_(None)
        )
        if city_codes:
            query = query.where(
                select(AnimalEntry.id)
                .where(
                    AnimalEntry.animal_id == Animal.id,
                    AnimalEntry.current.is_(True),
                    AnimalEntry.origin_city_code.in_(city_codes),
                )
                .correlate(Animal)
                .exists()
            )
        return query

    def _hidden_parent_ids(
        self, parent_ids: set[int], city_codes: list[str] | None
    ) -> set[int]:
        """Existing parents the caller cannot see because of city scope."""
        if not parent_ids or not city_codes:
            return set()
        existing = set(
            self.session.execute(
                select(Animal.id).where(
                    Animal.id.in_(parent_ids), Animal.deleted_at.is_(None)
                )
            ).scalars()
        )
        visible = set(
            self.session.execute(
                self._family_animals(city_codes)
                .with_only_columns(Animal.id)
                .where(Animal.id.in_(existing))
            ).scalars()
        )
        return existing - visible

    def get_family(
        self, animal_id: int, city_codes: list[str] | None
    ) -> AnimalFamily:
        mother_id, father_id = self.session.execute(
            select(Animal.mother_id, Animal.father_id).where(
                Animal.id == animal_id
            )
        ).one()
        query = self._family_animals(city_codes).order_by(
            Animal.name, Animal.code
        )

        def summaries(statement):
            return [
                FamilyAnimal.model_validate(row)
                for row in self.session.execute(statement).mappings()
            ]

        stored_parent_ids = {
            parent for parent in (mother_id, father_id) if parent
        }
        parents = {
            parent.id: parent
            for parent in summaries(
                query.where(Animal.id.in_(stored_parent_ids))
            )
        }
        hidden = self._hidden_parent_ids(stored_parent_ids, city_codes)
        # Siblings only through parents the caller can see, so a hidden
        # parent does not leak through its other offspring.
        parent_ids = set(parents)
        children = summaries(
            query.where(
                or_(
                    Animal.mother_id == animal_id,
                    Animal.father_id == animal_id,
                )
            )
        )
        siblings = (
            summaries(
                query.where(
                    Animal.id != animal_id,
                    or_(
                        Animal.mother_id.in_(parent_ids),
                        Animal.father_id.in_(parent_ids),
                    ),
                )
            )
            if parent_ids
            else []
        )
        return AnimalFamily(
            mother=parents.get(mother_id) if mother_id else None,
            father=parents.get(father_id) if father_id else None,
            mother_hidden=mother_id in hidden,
            father_hidden=father_id in hidden,
            children=children,
            siblings=siblings,
        )

    def search_family_candidates(
        self,
        animal_id: int,
        race_id: str,
        term: str,
        city_codes: list[str] | None,
        *,
        present: bool,
        not_present: bool,
    ) -> list[FamilyAnimal]:
        query = (
            self._family_animals(city_codes)
            .where(
                Animal.id != animal_id,
                Animal.race_id == race_id,
                or_(
                    Animal.name.contains(term, autoescape=True),
                    Animal.code.contains(term, autoescape=True),
                ),
            )
            .join(
                AnimalEntry,
                and_(
                    AnimalEntry.animal_id == Animal.id,
                    AnimalEntry.current.is_(True),
                ),
            )
        )
        presence = []
        if present:
            presence.append(
                or_(
                    AnimalEntry.exit_date.is_(None),
                    AnimalEntry.exit_date > get_today(),
                )
            )
        if not_present:
            presence.append(AnimalEntry.exit_date <= get_today())
        if not presence:
            return []
        rows = self.session.execute(
            query.where(or_(*presence))
            .order_by(Animal.name, Animal.code)
            .limit(20)
        ).mappings()
        return [FamilyAnimal.model_validate(row) for row in rows]

    def _ensure_parents_replaceable(
        self, animal: Animal, changes: dict, city_codes: list[str] | None
    ) -> None:
        """Refuse to overwrite a stored parent the caller cannot see."""
        current_ids = {
            getattr(animal, field)
            for field in changes
            if getattr(animal, field) is not None
        }
        if self._hidden_parent_ids(current_ids, city_codes):
            raise InvalidAnimalFamily(
                "Il genitore registrato non è visibile: "
                "non puoi sostituirlo o rimuoverlo"
            )

    def update_family(
        self,
        animal_id: int,
        race_id: str,
        data: UpdateAnimalFamily,
        city_codes: list[str] | None,
    ) -> None:
        # Serialize family writes for this species so concurrent assignments
        # cannot introduce a cycle after both requests pass validation.
        self.session.execute(
            select(Race.id).where(Race.id == race_id).with_for_update()
        ).scalar_one()
        animal = self.session.execute(
            select(Animal)
            .where(Animal.id == animal_id, Animal.deleted_at.is_(None))
            .with_for_update()
        ).scalar_one()
        changes = data.model_dump(exclude_unset=True)
        self._ensure_parents_replaceable(animal, changes, city_codes)
        mother_id = changes.get("mother_id", animal.mother_id)
        father_id = changes.get("father_id", animal.father_id)
        if mother_id is not None and mother_id == father_id:
            raise InvalidAnimalFamily("Madre e padre devono essere diversi")

        new_parent_ids = {
            value for value in changes.values() if value is not None
        }
        if animal_id in new_parent_ids:
            raise InvalidAnimalFamily(
                "Un animale non può essere genitore di sé stesso"
            )
        if new_parent_ids:
            # Locking reads see the current pedigree even if the request has
            # already opened a MySQL repeatable-read snapshot.
            parent_sexes = {
                row.id: row.sex
                for row in self.session.execute(
                    self._family_animals(city_codes)
                    .where(
                        Animal.id.in_(new_parent_ids),
                        Animal.race_id == race_id,
                    )
                    .with_for_update()
                )
            }
            if parent_sexes.keys() != new_parent_ids:
                raise InvalidAnimalFamily(
                    "Seleziona un animale disponibile della stessa specie"
                )
            if parent_sexes.get(changes.get("mother_id")) == 0:
                raise InvalidAnimalFamily(
                    "Un maschio non può essere registrato come madre"
                )
            if parent_sexes.get(changes.get("father_id")) == 1:
                raise InvalidAnimalFamily(
                    "Una femmina non può essere registrata come padre"
                )

        pending = list(new_parent_ids)
        visited: set[int] = set()
        while pending:
            parent_id = pending.pop()
            if parent_id == animal_id:
                raise InvalidAnimalFamily(
                    "Questo legame creerebbe un ciclo di parentela"
                )
            if parent_id in visited:
                continue
            visited.add(parent_id)
            parents = self.session.execute(
                select(Animal.mother_id, Animal.father_id)
                .where(Animal.id == parent_id)
                .with_for_update()
            ).one()
            pending.extend(parent for parent in parents if parent is not None)

        for field in ("mother_id", "father_id"):
            if field in changes:
                setattr(animal, field, changes[field])
        self.session.flush()

    def get(
        self,
        query: AnimalQueryModel,
        allowed_city_codes: list[str] | None = None,
        include_deleted: bool = False,
    ) -> AnimalModel:
        where = []
        if query.id is not None:
            where.append(Animal.id == query.id)
        if query.code is not None:
            where.append(Animal.code == query.code)
        if query.rescue_date is not None:
            where.append(Animal.rescue_date == query.rescue_date)

        if query.rescue_city_code is not None:
            where.append(Animal.rescue_city_code == query.rescue_city_code)

        if not include_deleted:
            where.append(Animal.deleted_at.is_(None))

        if allowed_city_codes:
            where.append(AnimalEntry.origin_city_code.in_(allowed_city_codes))

        result = self.session.execute(
            select(
                Animal.code,
                Animal.race_id,
                AnimalEntry.origin_city_code.label("rescue_city_code"),
                Animal.breed_id,
                Animal.chip_code,
                Animal.chip_code_set,
                Animal.name,
                Animal.birth_date,
                AnimalEntry.entry_date,
                AnimalEntry.entry_type,
                Animal.sex,
                Animal.sterilized,
                Animal.notes,
                AnimalImage.id.label("profile_image_id"),
                Animal.fur,
                Animal.color,
                Animal.size,
                AnimalEntry.exit_date,
                AnimalEntry.exit_type,
                Animal.in_shelter_from,
                case(
                    (Structure.structure_type == "S", True),
                    else_=False,
                ).label("healthcare_stage"),
                AnimalEntry.without_chip,
                Animal.structure_id,
                Animal.deleted_at,
            )
            .where(*where)
            .join(
                AnimalEntry,
                and_(
                    Animal.id == AnimalEntry.animal_id,
                    AnimalEntry.current.is_(True),
                ),
            )
            .join(Structure, Structure.id == Animal.structure_id)
            .join(
                AnimalImage,
                and_(
                    AnimalImage.animal_id == Animal.id,
                    AnimalImage.is_profile.is_(True),
                ),
                isouter=True,
            )
        ).one()

        data = AnimalModel.model_validate(
            AnimalGetQuery(*result)._asdict(),
            from_attributes=True,
        )
        return data

    def get_adoption(self, animal_id: int):
        result = self.session.execute(
            select()
            .select_from(Adoption)
            .join(Adopter, Adopter.id == Adoption.adopter_id)
            .join(Animal, Animal.id == Adoption.animal_id)
            .where(
                Adoption.animal_id == animal_id,
                Animal.deleted_at.is_(None),
            )
        ).first()

        if not result:
            return None

    def get_animal_adopter(self, animal_id: int) -> AdopterModel | None:
        """Return the adopter of the animal's active adoption, if any.

        Considers the current, non-returned, non-voided adoption. Returns
        ``None`` when the animal has never been adopted or has been returned.
        """
        adopter = self.session.execute(
            select(Adopter)
            .join(Adoption, Adoption.adopter_id == Adopter.id)
            .join(Animal, Animal.id == Adoption.animal_id)
            .where(
                Adoption.animal_id == animal_id,
                Adoption.returned_at.is_(None),
                Adoption.deleted_at.is_(None),
                Animal.deleted_at.is_(None),
            )
        ).scalar_one_or_none()

        if adopter is None:
            return None

        return AdopterModel.model_validate(adopter, from_attributes=True)

    def search(
        self,
        query: AnimalSearchModel,
        allowed_city_codes: list[str] | None = None,
    ) -> PaginationResult[AnimalSearchResult]:
        """
        Return the minimum data set of a list of
        animals which match the search query.
        """

        where = query.as_where_clause()

        if allowed_city_codes:
            where.append(AnimalEntry.origin_city_code.in_(allowed_city_codes))

        total = self.session.execute(
            select(func.count("*"))
            .select_from(Animal)
            .join(
                AnimalEntry,
                and_(
                    Animal.id == AnimalEntry.animal_id,
                    AnimalEntry.current.is_(True),
                ),
            )
            .where(*where)
        ).scalar_one()
        stmt = (
            select(
                Animal.id,
                Animal.code,
                Animal.name,
                Animal.chip_code,
                Animal.race_id,
                AnimalEntry.entry_date,
                AnimalEntry.origin_city_code,
                Comune.name,
                Comune.provincia,
                AnimalEntry.entry_type,
                AnimalEntry.exit_date,
                AnimalEntry.exit_type,
                Animal.in_shelter_from,
                case(
                    (Structure.structure_type == "S", True),
                    else_=False,
                ).label("healthcare_stage"),
                AnimalEntry.without_chip,
                Animal.structure_id,
                Animal.deleted_at,
            )
            .select_from(Animal)
            .join(
                Adoption,
                and_(
                    Adoption.animal_id == Animal.id,
                    Adoption.returned_at.is_(None),
                    Adoption.deleted_at.is_(None),
                ),
                isouter=True,
            )
            .join(
                AnimalEntry,
                and_(
                    Animal.id == AnimalEntry.animal_id,
                    AnimalEntry.current.is_(True),
                ),
            )
            .join(Comune, Comune.id == AnimalEntry.origin_city_code)
            .join(Structure, Structure.id == Animal.structure_id)
            .where(*where)
            .order_by(
                *[c for c in [query.as_order_by_clause()] if c is not None],
                Animal.id.desc(),  # deterministic order on ties
            )
        )
        if query.from_index is not None:
            stmt = stmt.offset(query.from_index)
        if query.to_index is not None:
            stmt = stmt.limit(query.to_index - query.from_index or 0)

        result = self.session.execute(stmt).all()

        response = [
            AnimalSearchResult.model_validate(
                AnimalSearchResultQuery(*r)._asdict(),
                from_attributes=True,
            )
            for r in result
        ]

        return PaginationResult(items=response, total=total)

    def search_for_list_report(
        self,
        query: AnimalSearchModel,
        allowed_city_codes: list[str] | None = None,
    ) -> list[AnimalListReportItem]:
        where = query.as_where_clause()

        if allowed_city_codes:
            where.append(AnimalEntry.origin_city_code.in_(allowed_city_codes))

        stmt = (
            select(
                Animal.name,
                Animal.chip_code,
                Comune.name,
                case(
                    (Animal.sex == 0, "M"),
                    (Animal.sex == 1, "F"),
                    else_=None,
                ).label("sex"),
                Animal.birth_date,
                Animal.sterilized,
            )
            .select_from(Animal)
            .join(
                Adoption,
                and_(
                    Adoption.animal_id == Animal.id,
                    Adoption.returned_at.is_(None),
                    Adoption.deleted_at.is_(None),
                ),
                isouter=True,
            )
            .join(
                AnimalEntry,
                and_(
                    Animal.id == AnimalEntry.animal_id,
                    AnimalEntry.current.is_(True),
                ),
            )
            .join(Comune, Comune.id == AnimalEntry.origin_city_code)
            .where(*where)
            .order_by(query.as_order_by_clause())
        )

        result = self.session.execute(stmt).all()

        return [
            AnimalListReportItem.model_validate(
                AnimalListReportItemQuery(*r)._asdict(),
                from_attributes=True,
            )
            for r in result
        ]

    def generate_code(
        self, race_id: str, rescue_city_code: str, rescue_date: date = None
    ):
        rescue_date = rescue_date or get_today()
        current_animals = self.session.execute(
            select(func.count("*"))
            .select_from(Animal)
            .join(
                AnimalEntry,
                Animal.id == AnimalEntry.animal_id,
                isouter=True,
            )
            .where(
                Animal.race_id == race_id,
                AnimalEntry.origin_city_code == rescue_city_code,
                AnimalEntry.created_at.between(
                    rescue_date, rescue_date + timedelta(1)
                ),
            )
        ).scalar_one()

        code = (
            race_id
            + rescue_city_code
            + rescue_date.strftime("%y%m%d")
            + str(current_animals).zfill(2)
        )

        return code

    def complete_entry(
        self,
        animal_id: str,
        data: CompleteEntryModel,
        user_id: int | None = None,
    ) -> int:
        entry_id = self.session.execute(
            select(AnimalEntry.id)
            .join(Animal, Animal.id == AnimalEntry.animal_id)
            .where(
                AnimalEntry.animal_id == animal_id,
                AnimalEntry.entry_date.is_(None),
                Animal.deleted_at.is_(None),
            )
        ).scalar()

        if entry_id is None:
            raise Exception(
                "complete entry: no entries to "
                f"complete for animal {animal_id}"
            )
        self.session.execute(
            update(AnimalEntry)
            .where(AnimalEntry.id == entry_id)
            .values(entry_date=data.entry_date)
        )
        event_log = AnimalLog(
            animal_id=animal_id,
            event=AnimalEvent.entry_complete.value,
            data=json.loads(data.model_dump_json()),
            user_id=user_id,
        )
        self.session.add(event_log)
        self.session.flush()

        return entry_id

    def soft_delete_animal(self, animal_id: int):
        self.session.execute(
            update(Animal)
            .where(Animal.id == animal_id)
            .values(deleted_at=get_now())
        )
        self.session.flush()

    def restore_animal(self, animal_id: int) -> int:
        result = self.session.execute(
            update(Animal)
            .where(Animal.id == animal_id, Animal.deleted_at.is_not(None))
            .values(deleted_at=None)
        )
        self.session.flush()
        return result.rowcount

    def move_to_structure(
        self,
        animal_id: int,
        structure_id: int,
        user_id: int | None = None,
    ) -> None:
        animal = self.session.execute(
            select(Animal).where(
                Animal.id == animal_id, Animal.deleted_at.is_(None)
            )
        ).scalar_one()

        old_structure_id = animal.structure_id
        animal.structure_id = structure_id

        event_log = AnimalLog(
            animal_id=animal_id,
            event=AnimalEvent.move_structure.value,
            data={
                "from_structure_id": old_structure_id,
                "to_structure_id": structure_id,
            },
            user_id=user_id,
        )
        self.session.add(event_log)
        self.session.flush()

    def get_animal_entry(self, entry_id: int) -> AnimalEntryModel:
        (
            animal_entry,
            animal_name,
            animal_race_id,
            animal_race,
            origin_city_name,
        ) = self.session.execute(
            select(
                AnimalEntry,
                Animal.name,
                Animal.race_id,
                Race.name,
                Comune.name,
            )
            .select_from(AnimalEntry)
            .join(Animal, AnimalEntry.animal_id == Animal.id)
            .join(Race, Animal.race_id == Race.id)
            .join(Comune, Comune.id == AnimalEntry.origin_city_code)
            .where(
                AnimalEntry.id == entry_id,
                Animal.deleted_at.is_(None),
            )
        ).one()
        animal_entry: AnimalEntry
        result = AnimalEntryModel(
            id=animal_entry.id,
            animal_id=animal_entry.animal_id,
            animal_name=animal_name,
            entry_date=animal_entry.entry_date,
            exit_date=animal_entry.exit_date,
            entry_type=animal_entry.entry_type,
            exit_type=animal_entry.exit_type,
            origin_city_code=animal_entry.origin_city_code,
            origin_city_name=origin_city_name,
            animal_race=animal_race,
            animal_race_id=animal_race_id,
            entry_notes=animal_entry.entry_notes,
            exit_notes=animal_entry.exit_notes,
            without_chip=animal_entry.without_chip,
        )

        return result

    def get_animal_entries(
        self, animal_id: int, include_deleted: bool = False
    ) -> list[AnimalEntryModel]:
        entries_data = self.session.execute(
            select(
                AnimalEntry,
                Animal.name,
                Animal.race_id,
                Race.name,
                Comune.name,
            )
            .select_from(AnimalEntry)
            .join(Animal, AnimalEntry.animal_id == Animal.id)
            .join(Race, Animal.race_id == Race.id)
            .join(Comune, Comune.id == AnimalEntry.origin_city_code)
            .where(
                AnimalEntry.animal_id == animal_id,
                *([] if include_deleted else [Animal.deleted_at.is_(None)]),
            )
            .order_by(AnimalEntry.entry_date.desc())
        ).all()

        results = []
        for (
            animal_entry,
            animal_name,
            animal_race_id,
            animal_race,
            origin_city_name,
        ) in entries_data:
            animal_entry: AnimalEntry
            result = AnimalEntryModel(
                id=animal_entry.id,
                animal_id=animal_entry.animal_id,
                animal_name=animal_name,
                entry_date=animal_entry.entry_date,
                exit_date=animal_entry.exit_date,
                entry_type=animal_entry.entry_type,
                exit_type=animal_entry.exit_type,
                origin_city_code=animal_entry.origin_city_code,
                origin_city_name=origin_city_name,
                animal_race=animal_race,
                animal_race_id=animal_race_id,
                entry_notes=animal_entry.entry_notes,
                exit_notes=animal_entry.exit_notes,
                without_chip=animal_entry.without_chip,
            )
            results.append(result)

        return results

    def update_animal_entry(
        self, entry_id: int, updates: UpdateAnimalEntryModel
    ) -> int:
        """Update an animal entry and return the number of updated rows"""
        values = updates.model_dump(exclude_none=True)

        if not values:
            return 0

        if updates.exit_type is not None:
            race_id = self.session.execute(
                select(Animal.race_id)
                .join(AnimalEntry, AnimalEntry.animal_id == Animal.id)
                .where(AnimalEntry.id == entry_id)
            ).scalar_one_or_none()
            if race_id is not None and not is_exit_type_allowed_for_race(
                updates.exit_type, race_id
            ):
                raise ExitTypeNotAllowedForRaceException

        result = self.session.execute(
            update(AnimalEntry)
            .where(AnimalEntry.id == entry_id)
            .values(**values)
        )

        # Add event log for tracking changes
        event_log = AnimalLog(
            animal_id=self.session.execute(
                select(AnimalEntry.animal_id).where(AnimalEntry.id == entry_id)
            ).scalar_one(),
            event=AnimalEvent.data_update.value,
            data=json.loads(updates.model_dump_json()),
        )
        self.session.add(event_log)
        self.session.flush()

        # Entry/exit data is embedded in this entry's rendered documents; flag
        # them stale so they can be re-rendered.
        if result.rowcount:
            self.mark_entry_documents_dirty(entry_id)

        return result.rowcount

    def _check_sex_matches_parent_role(self, animal_id, sex: int) -> None:
        """Reject a sex change that contradicts the animal's parent role."""
        if sex == 0:
            role_column = Animal.mother_id
        elif sex == 1:
            role_column = Animal.father_id
        else:
            return
        has_conflict = self.session.execute(
            select(
                select(Animal.id)
                .where(role_column == animal_id, Animal.deleted_at.is_(None))
                .exists()
            )
        ).scalar()
        if has_conflict:
            raise ParentSexConflictException

    def update(
        self,
        id: str,
        updates: UpdateAnimalModel,
        user_id: int | None = None,
        allow_chip_override: bool = False,
    ) -> int:
        """Return updated rowcound.

        ``allow_chip_override`` lets privileged callers (superusers) change a
        chip code that was already set. Without it, an already-set chip code is
        left untouched.
        """
        values = updates.model_dump(exclude_none=True)
        if updates.sex is not None:
            self._check_sex_matches_parent_role(id, updates.sex)
        if updates.chip_code:
            current_chip, is_set = self.session.execute(
                select(Animal.chip_code, Animal.chip_code_set).where(
                    Animal.id == id, Animal.deleted_at.is_(None)
                )
            ).one()

            if is_set and not allow_chip_override:
                logger.info("chip code already set for animal id %s", id)
                updates.chip_code = None
                values.pop("chip_code", None)
            else:
                values["chip_code_set"] = True

                # Log chip assignment / change as an audit event
                if not is_set:
                    chip_log = AnimalLog(
                        animal_id=id,
                        event=AnimalEvent.chip_assigned.value,
                        data={"chip_code": updates.chip_code},
                        user_id=user_id,
                    )
                    self.session.add(chip_log)
                elif current_chip != updates.chip_code:
                    chip_log = AnimalLog(
                        animal_id=id,
                        event=AnimalEvent.chip_assigned.value,
                        data={
                            "chip_code": updates.chip_code,
                            "previous_chip_code": current_chip,
                        },
                        user_id=user_id,
                    )
                    self.session.add(chip_log)

        try:
            result = self.session.execute(
                update(Animal)
                .where(Animal.id == id, Animal.deleted_at.is_(None))
                .values(**values)
            )
        except IntegrityError as e:
            if updates.chip_code and "chip_code" in e.orig.args[1]:
                other_animal_id = self.session.execute(
                    select(Animal.id).where(
                        Animal.chip_code == updates.chip_code,
                        Animal.deleted_at.is_(None),
                    )
                ).scalar_one_or_none()
                if other_animal_id:
                    raise ExistingChipCodeException(
                        animal_id=other_animal_id
                    ) from e
            self.session.rollback()
            raise e
        event_log = AnimalLog(
            animal_id=id,
            event=AnimalEvent.data_update.value,
            data=json.loads(updates.model_dump_json()),
            user_id=user_id,
        )
        self.session.add(event_log)
        self.session.flush()

        # Animal data appears in the current entry's rendered documents; flag
        # them stale so they can be re-rendered.
        if result.rowcount:
            self.mark_entry_documents_dirty(self.get_current_entry_id(id))

        return result.rowcount

    def move_to_shelter(
        self,
        animal_id: int,
        date: datetime,
        structure_id: int,
        user_id: int | None = None,
    ) -> int:
        current_entry = self.session.execute(
            select(AnimalEntry)
            .join(Animal, AnimalEntry.animal_id == Animal.id)
            .where(
                AnimalEntry.animal_id == animal_id,
                AnimalEntry.current.is_(True),
                Animal.deleted_at.is_(None),
            )
        ).scalar_one_or_none()

        if not current_entry or not current_entry.entry_date:
            raise EntryNotCompleteException

        if date.date() < current_entry.entry_date:
            raise MoveBeforeEntryException

        animal = self.session.execute(
            select(Animal).where(
                Animal.id == animal_id, Animal.deleted_at.is_(None)
            )
        ).scalar_one()

        structure = self.session.execute(
            select(Structure).where(Structure.id == structure_id)
        ).scalar_one_or_none()

        if not structure or structure.structure_type != "R":
            raise NotAShelterStructureException

        animal.in_shelter_from = date
        animal.structure_id = structure_id

        self.session.add(
            AnimalLog(
                animal_id=animal_id,
                event=AnimalEvent.moved_to_shelter.value,
                data={"date": date.isoformat(), "structure_id": structure_id},
                user_id=user_id,
            )
        )

        self.session.flush()
        return 1

    def new_document(self, animal_id: int, data: NewAnimalDocument):
        # Verify animal exists and is not deleted
        self.session.execute(
            select(Animal.id).where(
                Animal.id == animal_id, Animal.deleted_at.is_(None)
            )
        ).scalar_one()

        # Documents of certain kinds are strictly tied to a specific entry.
        if data.document_kind_code in ENTRY_TIED_DOC_KIND_CODES:
            if data.animal_entry_id is None:
                raise DocumentEntryRequiredException(
                    f"document kind {data.document_kind_code} requires an "
                    "animal_entry_id"
                )
            entry_belongs = self.session.execute(
                select(AnimalEntry.id).where(
                    AnimalEntry.id == data.animal_entry_id,
                    AnimalEntry.animal_id == animal_id,
                )
            ).scalar_one_or_none()
            if entry_belongs is None:
                raise DocumentEntryRequiredException(
                    f"entry {data.animal_entry_id} does not belong to "
                    f"animal {animal_id}"
                )

        document_kind_id, document_kind_name = self.session.execute(
            select(DocumentKind.id, DocumentKind.name).where(
                DocumentKind.code == data.document_kind_code
            )
        ).one()
        animal_document = AnimalDocument(
            animal_id=animal_id,
            document_id=data.document_id,
            document_kind_id=document_kind_id,
            title=data.title,
            animal_entry_id=data.animal_entry_id,
        )
        self.session.add(animal_document)
        self.session.flush()

        result = AnimalDocumentModel(
            animal_id=animal_id,
            document_id=data.document_id,
            document_kind_code=data.document_kind_code,
            document_kind_name=document_kind_name,
            title=data.title,
            animal_entry_id=data.animal_entry_id,
            dirty=False,
            rerenderable=(
                data.document_kind_code in RERENDERABLE_DOC_KIND_CODES
                and data.animal_entry_id is not None
            ),
            created_at=animal_document.created_at,
        )

        return result

    def get_documents(self, animal_id: int, include_deleted: bool = False):
        result = self.session.execute(
            select(
                AnimalDocument.document_id,
                DocumentKind.code,
                DocumentKind.name,
                AnimalDocument.title,
                AnimalDocument.animal_entry_id,
                AnimalDocument.dirty,
                AnimalDocument.created_at,
            )
            .join(
                DocumentKind,
                DocumentKind.id == AnimalDocument.document_kind_id,
            )
            .join(Animal, Animal.id == AnimalDocument.animal_id)
            .where(
                AnimalDocument.animal_id == animal_id,
                AnimalDocument.deleted_at.is_(None),
                *([] if include_deleted else [Animal.deleted_at.is_(None)]),
            )
            .order_by(AnimalDocument.created_at.desc())
        ).all()

        docs = [
            AnimalDocumentModel(
                animal_id=animal_id,
                document_id=document_id,
                document_kind_code=document_kind_code,
                document_kind_name=document_kind_name,
                title=title,
                animal_entry_id=animal_entry_id,
                dirty=dirty,
                rerenderable=(
                    document_kind_code in RERENDERABLE_DOC_KIND_CODES
                    and animal_entry_id is not None
                ),
                created_at=created_at,
            )
            for (
                document_id,
                document_kind_code,
                document_kind_name,
                title,
                animal_entry_id,
                dirty,
                created_at,
            ) in result
        ]

        return docs

    def get_animal_document(
        self, animal_id: int, document_id: int
    ) -> AnimalDocument:
        """Fetch the (non soft-deleted) animal_document link row.

        Raises NoResultFound if it does not exist or is already soft-deleted.
        """
        return self.session.execute(
            select(AnimalDocument).where(
                AnimalDocument.animal_id == animal_id,
                AnimalDocument.document_id == document_id,
                AnimalDocument.deleted_at.is_(None),
            )
        ).scalar_one()

    def get_document_rerender_info(
        self, animal_id: int, document_id: int
    ) -> tuple[str, int | None, str | None] | None:
        """Return (document_kind_code, animal_entry_id, entry_exit_type) for a
        non-deleted animal document, or None if it does not exist.

        ``entry_exit_type`` is the exit_type of the tied entry (used to pick
        the adoption variant when re-rendering); None for non entry-tied docs.
        """
        row = self.session.execute(
            select(
                DocumentKind.code,
                AnimalDocument.animal_entry_id,
                AnimalEntry.exit_type,
            )
            .join(
                DocumentKind,
                DocumentKind.id == AnimalDocument.document_kind_id,
            )
            .join(
                AnimalEntry,
                AnimalEntry.id == AnimalDocument.animal_entry_id,
                isouter=True,
            )
            .where(
                AnimalDocument.animal_id == animal_id,
                AnimalDocument.document_id == document_id,
                AnimalDocument.deleted_at.is_(None),
            )
        ).one_or_none()
        if row is None:
            return None
        return (row[0], row[1], row[2])

    def soft_delete_document(self, animal_id: int, document_id: int) -> None:
        """Soft-delete the link between an animal and a document."""
        self.session.execute(
            update(AnimalDocument)
            .where(
                AnimalDocument.animal_id == animal_id,
                AnimalDocument.document_id == document_id,
                AnimalDocument.deleted_at.is_(None),
            )
            .values(deleted_at=get_now())
        )
        self.session.flush()

    def mark_entry_documents_dirty(self, animal_entry_id: int) -> None:
        """Flag the entry's re-renderable documents as stale (dirty).

        Called after the data those documents embed is edited. Only kinds with
        a generator (CI/AD/VA) are marked, since only those can be re-rendered.
        """
        rerenderable_kind_ids = (
            select(DocumentKind.id)
            .where(DocumentKind.code.in_(RERENDERABLE_DOC_KIND_CODES))
            .scalar_subquery()
        )
        self.session.execute(
            update(AnimalDocument)
            .where(
                AnimalDocument.animal_entry_id == animal_entry_id,
                AnimalDocument.deleted_at.is_(None),
                AnimalDocument.dirty.is_(False),
                AnimalDocument.document_kind_id.in_(rerenderable_kind_ids),
            )
            .values(dirty=True)
        )
        self.session.flush()

    def hard_delete_document(
        self, animal_id: int, document_id: int
    ) -> tuple[str, str]:
        """Permanently delete a document and its animal link.

        Returns the (storage_key, storage_service) of the underlying physical
        document so the caller can remove it from the storage backend.
        """
        key, storage_service = self.session.execute(
            select(Document.key, Document.storage_service).where(
                Document.id == document_id
            )
        ).one()

        self.session.execute(
            delete(AnimalDocument).where(
                AnimalDocument.animal_id == animal_id,
                AnimalDocument.document_id == document_id,
            )
        )
        self.session.execute(
            delete(Document).where(Document.id == document_id)
        )
        self.session.flush()

        return key, storage_service

    @validate_call
    def check_exit_requirements(self, animal_id: int) -> ExitCheckResult:
        check = self.session.execute(
            select(
                Animal.race_id,
                AnimalEntry.entry_date,
            )
            .join(Animal, Animal.id == AnimalEntry.animal_id)
            .where(
                AnimalEntry.animal_id == animal_id,
                AnimalEntry.current.is_(True),
                Animal.deleted_at.is_(None),
            )
        ).first()

        if not check:
            raise AnimalNotPresentException

        race_code, entry_date = check
        missing_fields = []

        if not entry_date:
            missing_fields.append("entry_date")

        if race_code in EXIT_REQUIRED_DATA:
            required_cols = EXIT_REQUIRED_DATA[race_code]
            required_data = self.session.execute(
                select(*required_cols).where(
                    Animal.id == animal_id,
                )
            ).one()

            for col, val in zip(required_cols, required_data, strict=False):
                if val is None:
                    missing_fields.append(col.key)

        return ExitCheckResult(
            can_exit=len(missing_fields) == 0,
            missing_fields=missing_fields,
        )

    def exit(
        self, animal_id: int, data: AnimalExit, user_id: int | None = None
    ):
        check = self.session.execute(
            select(
                Animal.race_id,
                AnimalEntry.entry_date,
                AnimalEntry.exit_date,
            )
            .join(Animal, Animal.id == AnimalEntry.animal_id)
            .join(Race, Race.id == Animal.race_id)
            .where(
                AnimalEntry.animal_id == animal_id,
                AnimalEntry.current.is_(True),
                Animal.deleted_at.is_(None),
            )
        ).first()
        if not check:
            raise AnimalNotPresentException

        race_code, entry_date, exit_date = check
        if not entry_date:
            raise EntryNotCompleteException
        if exit_date:
            raise Exception(f"animal {animal_id} already is exit!")

        required_data = self.session.execute(
            select(*EXIT_REQUIRED_DATA[race_code]).where(
                Animal.id == animal_id,
            )
        ).one()
        if not all(r is not None for r in required_data):
            raise NoRequiredExitDataException

        if data.exit_date < entry_date:
            raise ExitNotValidException()

        if not is_exit_type_allowed_for_race(data.exit_type, race_code):
            raise ExitTypeNotAllowedForRaceException

        if data.exit_type in ADOPTER_EXIT_TYPES:
            adoption_data = NewAdoption(
                animal_id=animal_id,
                adopter_id=data.adopter_id,
                location_address=data.location_address,
                location_city_code=data.location_city_code,
            )
            self.new_adoption(adoption_data)

        animal_log = AnimalLog(
            animal_id=animal_id,
            data=json.loads(data.model_dump_json()),
            event=AnimalEvent.exit_.value,
            user_id=user_id,
        )
        self.session.add(animal_log)
        self.session.execute(
            update(AnimalEntry)
            .where(
                AnimalEntry.animal_id == animal_id,
                AnimalEntry.current.is_(True),
            )
            .values(
                exit_date=data.exit_date,
                exit_type=data.exit_type,
                exit_notes=data.notes,
            )
        )
        self.session.flush()

    def delete_exit(self, animal_id: int, user_id: int | None = None) -> None:
        """Delete the exit on an animal's current entry (superuser action).

        Clears the exit columns of the current ``animal_entry``, soft-deletes
        any adoption tied to that entry and the exit-generated documents,
        reverting the animal to "present".
        """
        current_entry = self.session.execute(
            select(AnimalEntry)
            .join(Animal, Animal.id == AnimalEntry.animal_id)
            .where(
                AnimalEntry.animal_id == animal_id,
                AnimalEntry.current.is_(True),
                Animal.deleted_at.is_(None),
            )
        ).scalar_one_or_none()

        if current_entry is None:
            raise AnimalNotPresentException

        if not current_entry.exit_date:
            raise ExitNotValidException("animal has no exit to delete")

        now = get_now()

        # Soft-delete any active adoption linked to this entry
        self.session.execute(
            update(Adoption)
            .where(
                Adoption.animal_entry_id == current_entry.id,
                Adoption.deleted_at.is_(None),
            )
            .values(deleted_at=now)
        )

        # Soft-delete the exit-generated documents (adoption, variation,
        # exit comms, ...) tied to this entry. The arrival document (CI)
        # stays, since the entry itself is not removed.
        exit_doc_kind_ids = (
            select(DocumentKind.id)
            .where(DocumentKind.code.in_(EXIT_DOC_KIND_CODES))
            .scalar_subquery()
        )
        self.session.execute(
            update(AnimalDocument)
            .where(
                AnimalDocument.animal_entry_id == current_entry.id,
                AnimalDocument.deleted_at.is_(None),
                AnimalDocument.document_kind_id.in_(exit_doc_kind_ids),
            )
            .values(deleted_at=now)
        )

        event_log = AnimalLog(
            animal_id=animal_id,
            event=AnimalEvent.exit_deleted.value,
            data={
                "exit_date": current_entry.exit_date.isoformat(),
                "exit_type": current_entry.exit_type,
                "exit_notes": current_entry.exit_notes,
            },
            user_id=user_id,
        )
        self.session.add(event_log)

        current_entry.exit_date = None
        current_entry.exit_type = None
        current_entry.exit_notes = None

        self.session.flush()

    def new_adoption(self, data: NewAdoption) -> AdoptionModel:
        existing_adoption = self.session.execute(
            select(Adoption.id).where(
                Adoption.animal_id == data.animal_id,
                Adoption.returned_at.is_(None),
                Adoption.deleted_at.is_(None),
            )
        ).first()

        if existing_adoption:
            raise ExistingAdoptionException

        current_entry_id = self.session.execute(
            select(AnimalEntry.id)
            .join(Animal, Animal.id == AnimalEntry.animal_id)
            .where(
                AnimalEntry.animal_id == data.animal_id,
                AnimalEntry.current.is_(True),
                AnimalEntry.exit_date.is_(None),
                Animal.deleted_at.is_(None),
            )
        ).scalar()

        if not current_entry_id:
            raise Exception(
                f"animal {data.animal_id} has no current"
                " entry with null exit date"
            )

        adoption = Adoption(
            animal_id=data.animal_id,
            adopter_id=data.adopter_id,
            animal_entry_id=current_entry_id,
            completed_at=datetime.now(tz=timezone.utc),
            location_address=data.location_address,
            location_city_code=data.location_city_code,
        )
        self.session.add(adoption)
        self.session.flush()
        result = AdoptionModel.model_validate(adoption, from_attributes=True)

        return result

    def get_stats(
        self,
        query: AnimalStatsQuery,
        allowed_city_codes: list[str] | None = None,
    ) -> AnimalStatsResult:
        """
        Dashboard counters.

        - total: animals present at least one day in the period (already
          in shelter at its start, or entered during it)
        - present: animals present today, regardless of the period (same
          definition as the "present" filter of the animal list)
        - adopted / entered: adoptions and entries within the period

        The city filters apply to the origin city of the counted entry.
        """
        base_where = [Animal.deleted_at.is_(None)]
        if query.structure_ids:
            base_where.append(Animal.structure_id.in_(query.structure_ids))
        if query.city_code:
            base_where.append(AnimalEntry.origin_city_code == query.city_code)
        if query.province:
            base_where.append(
                AnimalEntry.origin_city_code.in_(
                    select(Comune.id).where(Comune.provincia == query.province)
                )
            )
        if allowed_city_codes:
            base_where.append(
                AnimalEntry.origin_city_code.in_(allowed_city_codes)
            )

        total = self.session.execute(
            select(func.count(func.distinct(Animal.id)))
            .select_from(Animal)
            .join(AnimalEntry, Animal.id == AnimalEntry.animal_id)
            .where(
                *base_where,
                AnimalEntry.entry_date <= query.to_date,
                or_(
                    AnimalEntry.exit_date.is_(None),
                    AnimalEntry.exit_date >= query.from_date,
                ),
            )
        ).scalar_one()

        today = get_today()
        present = self.session.execute(
            select(func.count(Animal.id))
            .select_from(Animal)
            .join(
                AnimalEntry,
                and_(
                    Animal.id == AnimalEntry.animal_id,
                    AnimalEntry.current.is_(True),
                ),
            )
            .where(
                *base_where,
                or_(
                    AnimalEntry.exit_date.is_(None),
                    AnimalEntry.exit_date > today,
                ),
            )
        ).scalar_one()

        adopted = self.session.execute(
            select(func.count(func.distinct(Animal.id)))
            .select_from(Animal)
            .join(AnimalEntry, Animal.id == AnimalEntry.animal_id)
            .where(
                *base_where,
                AnimalEntry.exit_date >= query.from_date,
                AnimalEntry.exit_date <= query.to_date,
                AnimalEntry.exit_type == ExitType.adoption,
            )
        ).scalar_one()

        entered = self.session.execute(
            select(func.count(func.distinct(Animal.id)))
            .select_from(Animal)
            .join(AnimalEntry, Animal.id == AnimalEntry.animal_id)
            .where(
                *base_where,
                AnimalEntry.entry_date >= query.from_date,
                AnimalEntry.entry_date <= query.to_date,
            )
        ).scalar_one()

        return AnimalStatsResult(
            total_animals=total,
            present_animals=present,
            adopted_animals=adopted,
            entered_animals=entered,
        )

    def count_animal_days(self, query: AnimalDaysQuery) -> AnimalDaysResult:
        entries = self.session.execute(
            select(
                Animal.id,
                Animal.name,
                Animal.chip_code,
                AnimalEntry.entry_date,
                AnimalEntry.exit_date,
            )
            .where(
                AnimalEntry.entry_date.is_not(None),
                AnimalEntry.entry_date <= query.to_date,
                or_(
                    AnimalEntry.exit_date.is_(None),
                    AnimalEntry.exit_date > query.from_date,
                ),
                AnimalEntry.origin_city_code == query.city_code,
                AnimalEntry.entry_type.not_in(PRO_BONO_ENTRY_TYPES),
                Animal.deleted_at.is_(None),
                Animal.race_id.in_(query.race_ids),
            )
            .join(Animal, Animal.id == AnimalEntry.animal_id)
        ).all()

        result_map: dict[int, AnimalDaysItem] = {}

        for (
            animal_id,
            animal_name,
            animal_chip_code,
            animal_entry_date,
            animal_exit_date,
        ) in entries:
            result_map.setdefault(
                animal_id,
                AnimalDaysItem(
                    animal_name=animal_name,
                    animal_chip_code=animal_chip_code,
                    animal_days=0,
                ),
            )

            # we start from the next day after the entry
            entry = max(animal_entry_date + timedelta(days=1), query.from_date)

            exit = (
                animal_exit_date
                and min(animal_exit_date, query.to_date)
                or query.to_date
            ) + timedelta(days=1)

            delta: timedelta = exit - entry

            result_map[animal_id].animal_days += delta.days

        city_name = self.session.scalar(
            select(Comune.name).where(Comune.id == query.city_code)
        )
        return AnimalDaysResult(
            total_days=sum(r.animal_days for r in result_map.values()),
            items=list(result_map.values()),
            city_name=city_name,
        )

    def count_animal_entries(
        self, query: AnimalEntriesQuery
    ) -> AnimalReportResult[AnimalEntriesItem]:
        stmt = (
            select(
                Animal.id,
                Race.name,
                Animal.name,
                Animal.birth_date,
                Animal.sex,
                Animal.chip_code,
                AnimalEntry.entry_date,
                AnimalEntry.entry_type,
                Comune.name,
            )
            .where(
                AnimalEntry.entry_date.is_not(None),
                AnimalEntry.entry_date <= query.to_date,
                AnimalEntry.entry_date >= query.from_date,
                Animal.deleted_at.is_(None),
                Animal.race_id.in_(query.race_ids),
            )
            .join(Animal, Animal.id == AnimalEntry.animal_id)
            .join(Race, Race.id == Animal.race_id)
            .join(Comune, AnimalEntry.origin_city_code == Comune.id)
        )
        if query.city_code:
            stmt = stmt.where(AnimalEntry.origin_city_code == query.city_code)

        if query.entry_type:
            stmt = stmt.where(AnimalEntry.entry_type == query.entry_type)

        entries = self.session.execute(stmt).all()

        result = AnimalReportResult[AnimalEntriesItem](
            items=[
                AnimalEntriesItem(
                    animal_race=animal_race,
                    animal_chip_code=animal_chip_code,
                    animal_name=animal_name,
                    animal_sex=animal_sex,
                    animal_birth_date=animal_birth_date,
                    entry_date=animal_entry_date,
                    entry_type=entry_type,
                    entry_city=entry_city,
                )
                for (
                    animal_id,
                    animal_race,
                    animal_name,
                    animal_birth_date,
                    animal_sex,
                    animal_chip_code,
                    animal_entry_date,
                    entry_type,
                    entry_city,
                ) in entries
            ],
            total=len(entries),
        )
        return result

    def count_animal_exits(
        self, query: AnimalExitsQuery
    ) -> AnimalReportResult[AnimalExitsItem]:
        stmt = (
            select(
                Animal.id,
                Race.name,
                Animal.name,
                Animal.birth_date,
                Animal.sex,
                Animal.chip_code,
                AnimalEntry.exit_date,
                AnimalEntry.exit_type,
            )
            .where(
                AnimalEntry.exit_date.is_not(None),
                AnimalEntry.exit_date <= query.to_date,
                AnimalEntry.exit_date >= query.from_date,
                Animal.deleted_at.is_(None),
                Animal.race_id.in_(query.race_ids),
            )
            .join(Animal, Animal.id == AnimalEntry.animal_id)
            .join(Race, Race.id == Animal.race_id)
        )
        if query.city_code:
            stmt = stmt.where(AnimalEntry.origin_city_code == query.city_code)

        if query.exit_type:
            stmt = stmt.where(AnimalEntry.exit_type == query.exit_type)

        exits = self.session.execute(stmt).all()

        result = AnimalReportResult[AnimalExitsItem](
            items=[
                AnimalExitsItem(
                    animal_race=animal_race,
                    animal_chip_code=animal_chip_code,
                    animal_name=animal_name,
                    animal_sex=animal_sex,
                    animal_birth_date=animal_birth_date,
                    exit_date=animal_exit_date,
                    exit_type=exit_type,
                )
                for (
                    animal_id,
                    animal_race,
                    animal_name,
                    animal_birth_date,
                    animal_sex,
                    animal_chip_code,
                    animal_exit_date,
                    exit_type,
                ) in exits
            ],
            total=len(exits),
        )
        return result

    def get_animal_overview(
        self, query: AnimalOverviewQuery
    ) -> AnimalOverviewResult:
        """Animal movements per day, comune of origin, race and
        entry/exit type (one item per animal and day). Entries are matched
        on the entry date, exits on the exit date; only the sections with
        at least one type are computed."""

        def presences(date_col, type_col, types) -> list[AnimalPresenceItem]:
            stmt = (
                select(
                    Animal.id,
                    AnimalEntry.origin_city_code,
                    Animal.race_id,
                    type_col,
                    date_col,
                )
                .distinct()
                .join(Animal, Animal.id == AnimalEntry.animal_id)
                .where(
                    date_col.is_not(None),
                    type_col.in_(types),
                    AnimalEntry.origin_city_code.is_not(None),
                    Animal.race_id.in_(query.race_ids),
                    Animal.deleted_at.is_(None),
                )
            )
            if query.from_date is not None:
                stmt = stmt.where(date_col >= query.from_date)
            if query.to_date is not None:
                stmt = stmt.where(date_col <= query.to_date)
            if query.city_codes:
                stmt = stmt.where(
                    AnimalEntry.origin_city_code.in_(query.city_codes)
                )

            return [
                AnimalPresenceItem(
                    animal_id=animal_id,
                    city_code=city_code,
                    race_id=race_id,
                    type=type_,
                    day=day,
                )
                for animal_id, city_code, race_id, type_, day in (
                    self.session.execute(stmt).all()
                )
            ]

        entries = None
        if query.entry_types:
            entries = presences(
                AnimalEntry.entry_date,
                AnimalEntry.entry_type,
                query.entry_types,
            )
        exits = None
        if query.exit_types:
            exits = presences(
                AnimalEntry.exit_date,
                AnimalEntry.exit_type,
                query.exit_types,
            )

        city_codes = set(query.city_codes)
        if not city_codes:
            city_codes = {i.city_code for i in (entries or []) + (exits or [])}
        cities = dict(
            self.session.execute(
                select(Comune.id, Comune.name).where(Comune.id.in_(city_codes))
            ).all()
        )
        races = dict(
            self.session.execute(
                select(Race.id, Race.name).where(Race.id.in_(query.race_ids))
            ).all()
        )

        return AnimalOverviewResult(
            entries=entries, exits=exits, cities=cities, races=races
        )

    def add_vet_service_record(self, animal_id, data: AddMedicalRecordModel):
        # Verify animal exists and is not deleted
        self.session.execute(
            select(Animal.id).where(
                Animal.id == animal_id, Animal.deleted_at.is_(None)
            )
        ).scalar_one()

        medical_record = VetServiceRecord(
            animal_id=animal_id, **data.model_dump()
        )
        result = self.session.add(medical_record)

        self.session.flush()

        return result

    def new_medical_activity(self, animal_id, data: MedicalActivityModel):
        # Verify animal exists and is not deleted
        self.session.execute(
            select(Animal.id).where(
                Animal.id == animal_id, Animal.deleted_at.is_(None)
            )
        ).scalar_one()

        return self.add_entity(
            MedicalActivity,
            animal_id=animal_id,
            **data.model_dump(),
        )

    def add_medical_activity_record(self, medical_activity_id: int):
        return self.add_entity(
            MedicalActivityRecord, medical_activity_id=medical_activity_id
        )

    def get_pending_medical_activities(self, animal_id: int | None = None):
        last_record = (
            select(
                MedicalActivityRecord.medical_activity_id,
                func.max(MedicalActivityRecord.created_at).label(
                    "last_record"
                ),
            )
            .join(
                MedicalActivity,
                MedicalActivity.id
                == MedicalActivityRecord.medical_activity_id,
            )
            .group_by(
                MedicalActivity.animal_id,
                MedicalActivityRecord.medical_activity_id,
            )
        ).subquery()

        stmt = (
            select(
                MedicalActivity.id,
                MedicalActivity.animal_id,
                last_record.c.last_record,
            )
            .join(
                last_record,
                last_record.c.medical_activity_id == MedicalActivity.id,
                isouter=True,
            )
            .join(Animal, Animal.id == MedicalActivity.animal_id)
            .where(
                or_(
                    and_(
                        MedicalActivity.to_date.is_not(None),
                        MedicalActivity.to_date >= get_today(),
                    ),
                    MedicalActivity.to_date.is_(None),
                ),
                or_(
                    and_(
                        MedicalActivity.from_date.is_not(None),
                        MedicalActivity.from_date < get_today(),
                    ),
                    MedicalActivity.from_date.is_(None),
                ),
                or_(
                    last_record.c.medical_activity_id.is_(None),
                    last_record.c.last_record
                    >= func.now()
                    - func.Interval(
                        MedicalActivity.recurrence_type,
                        MedicalActivity.recurrence_value,
                    ),
                ),
                Animal.deleted_at.is_(None),
            )
        )

        result = self.session.execute(stmt).all()

        return result

    def _get_structure_report_variables(
        self, animal_id: int
    ) -> StructureVariables | None:
        structure_comune = aliased(Comune)
        data = self.session.execute(
            select(
                Structure.name,
                Structure.address,
                structure_comune.name.label("city"),
            )
            .select_from(Animal)
            .join(Structure, Animal.structure_id == Structure.id)
            .join(
                structure_comune,
                Structure.city_id == structure_comune.id,
                isouter=True,
            )
            .where(Animal.id == animal_id)
        ).one_or_none()

        if data is None:
            return None

        return StructureVariables(
            name=data.name,
            address=data.address,
            city=data.city,
        )

    def _get_animal_data_report_variables(
        self, animal_id: int, animal_entry_id: int | None = None
    ) -> AnimalVariables:
        entry_condition = (
            AnimalEntry.id == animal_entry_id
            if animal_entry_id is not None
            else AnimalEntry.current.is_(True)
        )
        data = self.session.execute(
            select(
                Animal.name,
                Animal.chip_code,
                Race.name.label("race"),
                Breed.name.label("breed"),
                Animal.sex,
                self.animal_birth_date_to_age.label("age"),
                Animal.fur.label("fur_type"),
                FurColor.name.label("fur_color"),
                Comune.name.label("origin_city"),
                AnimalEntry.entry_date,
                Animal.birth_date,
                Animal.size,
            )
            .select_from(Animal)
            .join(
                AnimalEntry,
                and_(
                    AnimalEntry.animal_id == Animal.id,
                    entry_condition,
                ),
            )
            .join(Comune, AnimalEntry.origin_city_code == Comune.id)
            .join(Breed, Breed.id == Animal.breed_id, isouter=True)
            .join(Race, Race.id == Animal.race_id)
            .join(FurColor, FurColor.id == Animal.color, isouter=True)
            .where(
                Animal.id == animal_id,
                Animal.deleted_at.is_(None),
            )
        ).one()

        animal_variables = AnimalVariables.model_validate(
            dict(zip(data._fields, data, strict=False))
        )
        return animal_variables

    def _get_adopter_data_report_variables(
        self, adopter_id: int
    ) -> AdopterVariables:
        comune_residence = aliased(Comune)
        comune_birth = aliased(Comune)

        data = self.session.execute(
            select(
                Adopter.name,
                Adopter.surname,
                Adopter.fiscal_code,
                Adopter.birth_date,
                comune_residence.name.label("residence_city"),
                comune_birth.name.label("birth_city"),
                Adopter.phone,
                Adopter.document_type,
                Adopter.document_number,
                Adopter.document_release_date,
                Adopter.document_issuer,
            )
            .join(
                comune_residence,
                Adopter.residence_city_code == comune_residence.id,
                isouter=True,
            )
            .join(
                comune_birth,
                Adopter.birth_city_code == comune_birth.id,
                isouter=True,
            )
            .where(Adopter.id == adopter_id)
        ).one()
        adopter_variables = AdopterVariables.model_validate(
            dict(zip(data._fields, data, strict=False))
        )

        return adopter_variables

    def get_adoption_report_variables(
        self, animal_id: int, animal_entry_id: int | None = None
    ):
        entry_condition = (
            AnimalEntry.id == animal_entry_id
            if animal_entry_id is not None
            else AnimalEntry.current.is_(True)
        )
        (
            adoption_date,
            exit_type,
            notes,
            adopter_id,
            location_address,
            location_city,
            location_province,
        ) = self.session.execute(
            select(
                AnimalEntry.exit_date,
                AnimalEntry.exit_type,
                AnimalEntry.exit_notes,
                Adoption.adopter_id,
                Adoption.location_address,
                Comune.name,
                Comune.provincia,
            )
            .select_from(AnimalEntry)
            .join(
                Adoption,
                and_(
                    Adoption.animal_entry_id == AnimalEntry.id,
                    Adoption.deleted_at.is_(None),
                ),
            )
            .join(Comune, Adoption.location_city_code == Comune.id)
            .where(
                AnimalEntry.animal_id == animal_id,
                entry_condition,
            )
        ).one()

        if exit_type not in ADOPTER_EXIT_TYPES:
            raise Exception("last exit is not an adoption")

        adopter = self._get_adopter_data_report_variables(adopter_id)
        animal_variables = self._get_animal_data_report_variables(
            animal_id, animal_entry_id
        )
        structure_variables = self._get_structure_report_variables(animal_id)

        variables = ReportAdoptionVariables(
            animal=animal_variables,
            exit_date=adoption_date,
            adopter=adopter,
            notes=notes,
            location_address=location_address,
            location_city=location_city,
            location_province=location_province,
            structure=structure_variables,
        )

        return variables

    def get_variation_report_variables(
        self, animal_id: int, animal_entry_id: int | None = None
    ):
        entry_condition = (
            AnimalEntry.id == animal_entry_id
            if animal_entry_id is not None
            else AnimalEntry.current.is_(True)
        )
        (
            variation_date,
            variation_type,
            notes,
            adopter_id,
            location_address,
            location_city,
            location_province,
        ) = self.session.execute(
            select(
                AnimalEntry.exit_date,
                AnimalEntry.exit_type,
                AnimalEntry.exit_notes,
                Adoption.adopter_id,
                Adoption.location_address,
                Comune.name.label("location_city"),
                Comune.provincia.label("location_province"),
            )
            .select_from(AnimalEntry)
            .join(
                Adoption,
                and_(
                    Adoption.animal_entry_id == AnimalEntry.id,
                    Adoption.deleted_at.is_(None),
                ),
                isouter=True,
            )
            .join(
                Comune, Adoption.location_city_code == Comune.id, isouter=True
            )
            .where(
                AnimalEntry.animal_id == animal_id,
                entry_condition,
            )
        ).one()

        adopter = (
            variation_type in ADOPTER_EXIT_TYPES
            and self._get_adopter_data_report_variables(adopter_id)
            or None
        )

        animal_variables = self._get_animal_data_report_variables(
            animal_id, animal_entry_id
        )
        structure_variables = self._get_structure_report_variables(animal_id)

        variables = ReportVariationVariables(
            variation_type=variation_type,
            animal=animal_variables,
            variation_date=variation_date,
            adopter=adopter,
            notes=notes,
            location_address=location_address,
            location_city=location_city,
            location_province=location_province,
            structure=structure_variables,
        )

        return variables

    def confirm_temporary_adoption(
        self,
        animal_id: int,
        confirmation_date: date,
        user_id: int | None = None,
    ) -> ReportAdoptionVariables:
        """Confirm a temporary adoption as final.
        Updates exit_type to 'A' and exit_date."""
        # Verify animal has a temporary adoption exit
        current_entry = self.session.execute(
            select(AnimalEntry)
            .join(Animal, Animal.id == AnimalEntry.animal_id)
            .where(
                AnimalEntry.animal_id == animal_id,
                AnimalEntry.current.is_(True),
                AnimalEntry.exit_type == ExitType.temporary_adoption,
                Animal.deleted_at.is_(None),
            )
        ).scalar_one_or_none()

        if not current_entry:
            raise Exception(
                f"Animal {animal_id} does not have a temporary adoption exit"
            )

        # Update exit_type to adoption and update exit_date
        self.session.execute(
            update(AnimalEntry)
            .where(
                AnimalEntry.animal_id == animal_id,
                AnimalEntry.current.is_(True),
            )
            .values(
                exit_type=ExitType.adoption,
                exit_date=confirmation_date,
            )
        )

        # Also update the adoption completed_at to confirmation_date
        self.session.execute(
            update(Adoption)
            .where(
                Adoption.animal_id == animal_id,
                Adoption.animal_entry_id == current_entry.id,
                Adoption.returned_at.is_(None),
                Adoption.deleted_at.is_(None),
            )
            .values(
                completed_at=datetime.combine(
                    confirmation_date, datetime.min.time()
                )
            )
        )

        event_log = AnimalLog(
            animal_id=animal_id,
            event=AnimalEvent.temp_adoption_confirmed.value,
            data={"confirmation_date": confirmation_date.isoformat()},
            user_id=user_id,
        )
        self.session.add(event_log)
        self.session.flush()

        return self.get_adoption_report_variables(animal_id)

    def undo_temporary_adoption(
        self, animal_id: int, user_id: int | None = None
    ) -> int:
        """Undo a temporary adoption by adding a new entry (rientro) for the animal."""
        # Get origin_city from the current (temporary adoption) entry
        current_entry = self.session.execute(
            select(AnimalEntry)
            .join(Animal, Animal.id == AnimalEntry.animal_id)
            .where(
                AnimalEntry.animal_id == animal_id,
                AnimalEntry.current.is_(True),
                AnimalEntry.exit_type == ExitType.temporary_adoption,
                Animal.deleted_at.is_(None),
            )
        ).scalar_one_or_none()

        if not current_entry:
            raise Exception(
                f"Animal {animal_id} does not have a temporary adoption exit"
            )

        origin_city_code = current_entry.origin_city_code

        event_log = AnimalLog(
            animal_id=animal_id,
            event=AnimalEvent.temp_adoption_undone.value,
            data={"origin_city_code": origin_city_code},
            user_id=user_id,
        )
        self.session.add(event_log)
        self.session.flush()

        # Add a new entry (rientro) - this also closes the existing adoption
        new_entry_id = self.add_entry(
            animal_id,
            NewEntryModel(
                rescue_city_code=origin_city_code,
                entry_type=EntryType.rientro,
            ),
            user_id=user_id,
        )

        # Set entry_date to today so the rientro is immediately dated
        self.complete_entry(
            animal_id,
            CompleteEntryModel(entry_date=get_today()),
            user_id=user_id,
        )

        return new_entry_id

    def get_fur_colors(self) -> list[UtilElement]:
        data = self.session.execute(
            select(FurColor.id, FurColor.name.label("label"))
        ).all()

        result = [
            UtilElement.model_validate(dict(zip(d._fields, d, strict=False)))
            for d in data
        ]

        return result

    def add_image(
        self, animal_id: int, key: str, filename: str, mimetype: str
    ) -> AnimalImageModel:
        self.session.execute(
            select(Animal.id).where(
                Animal.id == animal_id, Animal.deleted_at.is_(None)
            )
        ).scalar_one()

        image = AnimalImage(
            animal_id=animal_id,
            key=key,
            filename=filename,
            mimetype=mimetype,
            is_profile=False,
        )
        self.session.add(image)
        self.session.flush()
        return AnimalImageModel.model_validate(image, from_attributes=True)

    def get_images(self, animal_id: int) -> list[AnimalImageModel]:
        results = (
            self.session.execute(
                select(AnimalImage)
                .where(AnimalImage.animal_id == animal_id)
                .order_by(AnimalImage.created_at.asc())
            )
            .scalars()
            .all()
        )
        return [
            AnimalImageModel.model_validate(r, from_attributes=True)
            for r in results
        ]

    def get_image(self, animal_id: int, image_id: int) -> AnimalImage:
        return self.session.execute(
            select(AnimalImage).where(
                AnimalImage.id == image_id,
                AnimalImage.animal_id == animal_id,
            )
        ).scalar_one()

    def set_profile_image(self, animal_id: int, image_id: int) -> None:
        self.session.execute(
            update(AnimalImage)
            .where(AnimalImage.animal_id == animal_id)
            .values(is_profile=False)
        )
        self.session.execute(
            update(AnimalImage)
            .where(
                AnimalImage.id == image_id,
                AnimalImage.animal_id == animal_id,
            )
            .values(is_profile=True)
        )
        self.session.flush()

    def delete_image(self, animal_id: int, image_id: int) -> AnimalImage:
        image = self.get_image(animal_id, image_id)
        self.session.delete(image)
        self.session.flush()
        return image

    @validate_call
    def add_fur_color(self, name: FurColorName) -> UtilElement:
        try:
            result = self.session.execute(
                insert(FurColor).values({FurColor.name: name})
            )
            color_id = result.lastrowid
        except IntegrityError:
            result = self.session.execute(
                select(FurColor).where(FurColor.name == name)
            ).scalar_one()
            color_id = result.id

        new_color = UtilElement(id=color_id, label=name)
        return new_color
