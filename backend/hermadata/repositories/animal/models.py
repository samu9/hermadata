from collections import namedtuple
from datetime import date, datetime
from enum import Enum
from typing import (
    Annotated,
    Any,
    Callable,
    Generic,
    Iterable,
    NamedTuple,
    Optional,
    TypeVar,
)

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    StringConstraints,
    field_validator,
    model_validator,
)
from sqlalchemy import and_, or_, select
from sqlalchemy.orm import InstrumentedAttribute, MappedColumn

from hermadata.constants import (
    OVERVIEW_EXCLUDED_ENTRY_TYPES,
    OVERVIEW_EXCLUDED_EXIT_TYPES,
    EntryType,
    ExitType,
    RecurrenceType,
)
from hermadata.database.models import Animal, AnimalEntry, Comune
from hermadata.models import PaginationQuery, Sex
from hermadata.time_utils import get_today


class NewAnimalLogModel(BaseModel):
    event: str
    data: dict[str, Any]
    user_id: int | None = None


class AnimalLogModel(BaseModel):
    id: int
    animal_id: int
    event: str
    event_description: str
    event_category: str
    data: dict[str, Any] | None
    user_id: int | None
    created_at: datetime
    model_config = ConfigDict(from_attributes=True)


rescue_city_code_PATTERN = r"[A-Z]\d{3}"

T = TypeVar("T")


FurColorName = Annotated[
    str,
    StringConstraints(
        strip_whitespace=True, to_upper=True, min_length=2, max_length=100
    ),
]


class WhereClauseMapItem(NamedTuple):
    """
    * attribute_builder: callable which returns the attribute
    or a in iterable of attributes to put in the whereclause
    * in_or: bool which determines if the attribute should be put in or
    * or_group: optional string to group multiple OR conditions together.
      Items with the same or_group value will be grouped in parentheses.
    """

    attribute_builder: Callable[[Any], InstrumentedAttribute]
    in_or: bool = False
    or_group: str | None = None


class NewAnimalModel(BaseModel):
    race_id: str
    rescue_city_code: str = Field(pattern=rescue_city_code_PATTERN)
    entry_type: str
    healthcare_stage: bool = False
    without_chip: bool = False
    structure_id: int


class CompleteEntryModel(BaseModel):
    entry_date: date


class NewEntryModel(BaseModel):
    rescue_city_code: str = Field(pattern=rescue_city_code_PATTERN)
    entry_type: str
    healthcare_stage: bool = False
    without_chip: bool = False


class AnimalSearchSortField(str, Enum):
    name = "name"
    entry_date = "entry_date"
    entry_city = "entry_city"
    created_at = "created_at"

    # TODO: this is bugged, rewrite


SORT_FIELD_MAP: dict[str, MappedColumn] = {
    AnimalSearchSortField.entry_date: AnimalEntry.entry_date,
    AnimalSearchSortField.created_at: Animal.created_at,
    AnimalSearchSortField.entry_city: AnimalEntry.origin_city_code,
}


class AnimalSearchModel(PaginationQuery):
    race_id: Optional[str] = None
    code: Optional[str] = None
    from_entry_date: date | None = None
    to_entry_date: date | None = None
    name: Optional[str] = None
    from_created_at: datetime | None = None
    to_created_at: datetime | None = None
    rescue_city_code: str | None = Field(
        pattern=rescue_city_code_PATTERN, default=None
    )
    rescue_province: str | None = Field(default=None, pattern=r"^[A-Z]{2}$")
    entry_type: Optional[str] = None
    exit_type: Optional[str] = None
    present: bool = True
    not_present: bool = False
    chip_code: Optional[str] = None
    cats: bool | None = None
    dogs: bool | None = None
    deleted: bool | None = False
    structure_ids: list[int] | None = None

    _where_clause_map: dict[str, WhereClauseMapItem] = {
        "name": WhereClauseMapItem(lambda v: Animal.name.like(f"{v}%")),
        "chip_code": WhereClauseMapItem(
            lambda v: Animal.chip_code.like(f"%{v}%")
        ),
        "rescue_city_code": WhereClauseMapItem(
            lambda v: AnimalEntry.origin_city_code == v
        ),
        "rescue_province": WhereClauseMapItem(
            lambda v: AnimalEntry.origin_city_code.in_(
                select(Comune.id).where(Comune.provincia == v)
            )
        ),
        "entry_type": WhereClauseMapItem(
            lambda v: AnimalEntry.entry_type == v
        ),
        "exit_type": WhereClauseMapItem(lambda v: AnimalEntry.exit_type == v),
        "race_id": WhereClauseMapItem(lambda v: Animal.race_id == v),
        "from_entry_date": WhereClauseMapItem(
            lambda v: AnimalEntry.entry_date >= v
        ),
        "to_entry_date": WhereClauseMapItem(
            lambda v: AnimalEntry.entry_date <= v
        ),
        "from_created_at": WhereClauseMapItem(
            lambda v: Animal.created_at >= v
        ),
        "to_created_at": WhereClauseMapItem(lambda v: Animal.created_at <= v),
        "present": WhereClauseMapItem(
            lambda v: (
                or_(
                    AnimalEntry.exit_date.is_(None),
                    AnimalEntry.exit_date > get_today(),
                )
                if v
                else None
            ),
            in_or=True,
            or_group="presence",
        ),
        "not_present": WhereClauseMapItem(
            lambda v: (
                and_(
                    AnimalEntry.exit_date.is_not(None),
                    AnimalEntry.exit_date <= get_today(),
                )
                if v
                else None
            ),
            in_or=True,
            or_group="presence",
        ),
        "cats": WhereClauseMapItem(
            lambda v: Animal.race_id == "G" if v else None,
            in_or=True,
            or_group="race",
        ),
        "dogs": WhereClauseMapItem(
            lambda v: Animal.race_id == "C" if v else None,
            in_or=True,
            or_group="race",
        ),
        "deleted": WhereClauseMapItem(
            lambda v: (
                Animal.deleted_at.is_not(None)
                if v
                else Animal.deleted_at.is_(None)
            )
        ),
        "structure_ids": WhereClauseMapItem(
            lambda v: Animal.structure_id.in_(v) if v else None
        ),
    }

    def as_order_by_clause(self) -> MappedColumn | None:
        if (
            not (self.sort_field and self.sort_order)
            and self.sort_field not in SORT_FIELD_MAP
        ):
            return Animal.created_at.desc()
        column: MappedColumn = SORT_FIELD_MAP[self.sort_field]
        if self.sort_order == 1:
            return column.asc()
        if self.sort_order == -1:
            return column.desc()

    def as_where_clause(self) -> list:
        or_groups: dict[str, list] = {}
        or_elems = []  # Backward compatibility: in_or=True, no or_group
        where = []

        for field in self._where_clause_map.keys():
            value = getattr(self, field)
            if value is None:
                continue
            builder, in_or, or_group = self._where_clause_map[field]
            attribute = builder(value)

            # Skip None attributes
            if attribute is None:
                continue

            if in_or:
                if or_group:
                    # Add to specific OR group
                    if or_group not in or_groups:
                        or_groups[or_group] = []
                    self._add_to_list(or_groups[or_group], attribute)
                else:
                    # Backward compatibility
                    self._add_to_list(or_elems, attribute)
            else:
                # Add to WHERE (AND conditions)
                self._add_to_list(where, attribute)

        # Add grouped OR conditions to WHERE
        for group_conditions in or_groups.values():
            if group_conditions:
                where.append(or_(*group_conditions))

        # Add general OR conditions (backward compatibility)
        if or_elems:
            where.append(or_(*or_elems))

        return where

    def _add_to_list(self, target_list: list, attribute):
        """Helper to add attribute(s) to a list."""
        if isinstance(attribute, Iterable):
            target_list.extend(attribute)
        else:
            target_list.append(attribute)


class AnimalModel(BaseModel):
    code: str
    race_id: str
    rescue_city_code: str = Field(pattern=rescue_city_code_PATTERN)
    breed_id: int | None = None
    chip_code: str | None = None
    chip_code_set: bool
    name: str | None = None
    birth_date: date | None = None
    entry_date: date | None = None
    entry_type: EntryType | None = None
    sex: int | None = None
    sterilized: bool | None = None
    notes: str | None = None
    profile_image_id: int | None = None
    fur: int | None = None
    color: int | None = None
    size: int | None = None
    exit_date: date | None = None
    exit_type: ExitType | None = None
    in_shelter_from: datetime | None = None
    healthcare_stage: bool = False
    without_chip: bool = False
    structure_id: int | None = None
    deleted_at: datetime | None = None

    model_config = ConfigDict(extra="ignore")


class UpdateAnimalModel(BaseModel):
    name: str | None = None
    breed_id: int | None = None
    chip_code: str | None = Field(
        pattern=r"\d{3}\.\d{3}\.\d{3}\.\d{3}\.\d{3}", default=None
    )
    chip_code_set: bool | None = False

    sex: int | None = None
    sterilized: bool | None = None
    notes: str | None = None
    birth_date: date | None = None
    fur: int | None = None
    color: int | None = None
    size: int | None = None
    in_shelter_from: datetime | None = None


class AnimalQueryModel(BaseModel):
    id: int = None
    code: str = None
    race_id: str = None
    rescue_city_code: str = Field(
        pattern=rescue_city_code_PATTERN, default=None
    )
    rescue_date: date = None


class AnimalSearchResult(BaseModel):
    id: int
    code: str
    name: str | None = None
    chip_code: str | None = None
    race_id: str
    entry_date: date | None = None
    rescue_city_code: str
    rescue_city: str
    rescue_province: str
    entry_type: str
    exit_date: date | None = None
    exit_type: str | None = None
    in_shelter_from: datetime | None = None
    healthcare_stage: bool = False
    without_chip: bool = False
    structure_id: int
    deleted_at: datetime | None = None
    profile_image_id: int | None = None


AnimalSearchResultQuery = namedtuple(
    "AnimalSearchResultQuery", AnimalSearchResult.model_fields.keys()
)

AnimalGetQuery = namedtuple("AnimalGetQuery", AnimalModel.model_fields.keys())


class AnimalListReportItem(BaseModel):
    name: str | None = None
    chip_code: str | None = None
    origin_city: str
    sex: str | None = None
    birth_date: date | None = None
    sterilized: bool | None = None


class AnimalListReportExtraField(str, Enum):
    AGE = "age"
    STERILIZED = "sterilized"


AnimalListReportItemQuery = namedtuple(
    "AnimalListReportItemQuery", AnimalListReportItem.model_fields.keys()
)


class NewAnimalDocument(BaseModel):
    document_id: int
    document_kind_code: str
    title: Annotated[str, StringConstraints(max_length=100)]
    animal_entry_id: int | None = None


class AnimalDocumentModel(BaseModel):
    animal_id: int
    document_id: int
    document_kind_code: str
    document_kind_name: str | None = None
    title: str | None = None
    animal_entry_id: int | None = None
    dirty: bool = False
    rerenderable: bool = False
    created_at: datetime


class AnimalExit(BaseModel):
    exit_date: date
    exit_type: ExitType
    exit_data: dict | None = None
    adopter_id: int | None = None  # TODO: add validation based on exit_type
    location_address: str | None = None
    location_city_code: str | None = None
    notes: str | None = None


class ExitCheckResult(BaseModel):
    can_exit: bool
    missing_fields: list[str] = []


class ExtractionQuery(BaseModel):
    race_ids: list[Annotated[str, Field(min_length=1)]] = Field(min_length=1)
    from_date: date
    to_date: date
    city_code: str


class AnimalDaysQuery(ExtractionQuery):
    pass


class AnimalEntriesQuery(ExtractionQuery):
    # Empty means every entry type
    entry_types: list[EntryType] = []


class AnimalExitsQuery(ExtractionQuery):
    # Empty means every exit type
    exit_types: list[ExitType] = []


class AnimalOverviewQuery(BaseModel):
    """Filters of the overview report: animals counted day by day per
    race (and optionally comune) and entry/exit type. A section (entries
    or exits) is included only when at least one of its types is
    selected."""

    race_ids: list[Annotated[str, Field(min_length=1)]] = Field(min_length=1)
    from_date: date | None = None
    to_date: date | None = None
    # Empty means every comune
    city_codes: list[Annotated[str, Field(min_length=1)]] = []
    entry_types: list[EntryType] = []
    exit_types: list[ExitType] = []
    # One daily sheet per comune and race instead of one per race
    split_by_city: bool = False

    @field_validator("entry_types")
    @classmethod
    def drop_excluded_entry_types(cls, value: list[EntryType]):
        return [t for t in value if t not in OVERVIEW_EXCLUDED_ENTRY_TYPES]

    @field_validator("exit_types")
    @classmethod
    def drop_excluded_exit_types(cls, value: list[ExitType]):
        return [t for t in value if t not in OVERVIEW_EXCLUDED_EXIT_TYPES]

    @model_validator(mode="after")
    def check_filters(self):
        if self.from_date is None and self.to_date is None:
            raise ValueError("at least one of from_date, to_date is required")
        if (
            self.from_date is not None
            and self.to_date is not None
            and self.from_date > self.to_date
        ):
            raise ValueError("from_date must not be after to_date")
        if not self.entry_types and not self.exit_types:
            raise ValueError(
                "at least one entry type or exit type is required"
            )
        return self


class AnimalStatsQuery(BaseModel):
    from_date: date
    to_date: date
    structure_ids: list[int] | None = None
    # Filters on the origin (rescue) city of the counted entries
    province: str | None = Field(default=None, pattern=r"^[A-Z]{2}$")
    city_code: str | None = Field(
        default=None, pattern=rescue_city_code_PATTERN
    )


class AnimalStatsResult(BaseModel):
    total_animals: int
    present_animals: int
    adopted_animals: int
    entered_animals: int


class AnimalDaysItem(BaseModel):
    animal_name: str | None = None
    animal_chip_code: str | None = None
    animal_days: int


class AnimalDaysResult(BaseModel):
    items: list[AnimalDaysItem]
    total_days: int
    city_name: str | None = None


class AnimalReportBaseItem(BaseModel):
    animal_race: str
    animal_name: str | None = None
    animal_chip_code: str | None = None
    animal_birth_date: date | None = None
    animal_sex: Sex | None = None


class AnimalReportMovement(BaseModel):
    """One stay (AnimalEntry) of an animal in the entries/exits reports."""

    entry_date: date | None = None
    entry_type: EntryType | None = None
    exit_date: date | None = None
    exit_type: ExitType | None = None
    # Comune of origin of the entry
    city: str | None = None


class AnimalMovementsItem(AnimalReportBaseItem):
    """One animal in the entries/exits reports, with the stays matching
    the report filters, sorted by entry date."""

    movements: list[AnimalReportMovement]


class AnimalReportResult(BaseModel, Generic[T]):
    items: list[T]
    total: int


class AnimalPresenceItem(BaseModel):
    """One animal movement counted in an overview section: the entry (or
    exit) date and type, under the comune of origin of the entry."""

    animal_id: int
    city_code: str
    race_id: str
    type: str
    day: date


class AnimalOverviewResult(BaseModel):
    # None when the section was not requested
    entries: list[AnimalPresenceItem] | None = None
    exits: list[AnimalPresenceItem] | None = None
    # code -> name, for the requested comuni (or the ones found when no
    # comune filter is given) and the requested races
    cities: dict[str, str]
    races: dict[str, str]


class AddMedicalRecordModel(BaseModel):
    causal: str
    price: int
    vet_id: int
    performed_at: date


class AnimalEntryModel(BaseModel):
    id: int
    animal_id: int
    animal_name: str | None = None
    entry_date: date | None = None
    exit_date: date | None = None
    entry_type: EntryType
    exit_type: ExitType | None = None
    origin_city_code: str
    origin_city_name: str
    animal_race: str
    animal_race_id: str
    entry_notes: str | None = None
    exit_notes: str | None = None
    without_chip: bool


class UpdateAnimalEntryModel(BaseModel):
    entry_date: date | None = None
    entry_type: EntryType | None = None
    exit_date: date | None = None
    exit_type: ExitType | None = None
    entry_notes: str | None = None
    exit_notes: str | None = None
    without_chip: bool | None = None


class NewAdoption(BaseModel):
    animal_id: int
    adopter_id: int
    location_address: (
        Annotated[str, StringConstraints(to_upper=True)] | None
    ) = None
    location_city_code: str | None = None


class AdoptionModel(BaseModel):
    id: int
    adopter_id: int
    animal_id: int


class MedicalActivityModel(BaseModel):
    recurrence_type: RecurrenceType | None
    recurrence_value: int | None
    name: str
    vet_id: int | None = None
    from_date: date | None = None
    to_date: date | None = None
    notes: str | None = None


class MoveToShelterRequest(BaseModel):
    date: datetime
    structure_id: int


class AnimalImageModel(BaseModel):
    id: int
    animal_id: int
    filename: str
    mimetype: str
    is_profile: bool
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)
