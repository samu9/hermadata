from enum import Enum, IntEnum, auto


class Permission(str, Enum):
    """Permission codes for role-based access control."""

    CREATE_ANIMAL = "CA"
    MAKE_ADOPTION = "MA"
    UPLOAD_DOCUMENT = "UD"
    EDIT_ADOPTER = "EAD"
    EDIT_ANIMAL = "EAN"
    BROWSE_PRESENT_ANIMALS = "BPA"
    BROWSE_NOT_PRESENT_ANIMALS = "BNA"
    BROWSE_ADOPTERS = "BAD"
    BROWSE_VETS = "BAV"
    EDIT_VET = "EV"
    UPLOAD_VET_DOCUMENT = "UVD"
    DOWNLOAD_DOCUMENT = "DD"
    DOWNLOAD_SUMMARY = "DS"
    DOWNLOAD_DAYS_REPORT = "DDR"
    DOWNLOAD_ENTRIES_REPORT = "DER"
    DOWNLOAD_EXITS_REPORT = "DXR"
    SET_DOCUMENT_PERMISSION = "SDP"
    MANAGE_USERS = "MU"
    BROWSE_DELETED_ANIMALS = "BDA"
    ADD_ANIMAL_EVENT = "AAE"
    BROWSE_ANIMAL_EVENTS = "BAE"
    UPLOAD_ANIMAL_IMAGE = "UAI"
    BROWSE_HEALTH_ACTIVITY = "BHA"
    CREATE_HEALTH_ACTIVITY = "CHA"
    EDIT_HEALTH_ACTIVITY = "EHA"
    DELETE_HEALTH_ACTIVITY = "DHA"


class HealthActivityCategory(str, Enum):
    """Category of an event in an animal's health register."""

    vaccine = "VAC"
    vet_visit = "VIS"
    other = "ALT"


HEALTH_ACTIVITY_CATEGORY_LABELS = {
    HealthActivityCategory.vaccine: "Vaccinazione",
    HealthActivityCategory.vet_visit: "Visita veterinaria",
    HealthActivityCategory.other: "Altro",
}


class VetDocumentKind(str, Enum):
    invoice = "F"
    other = "A"


class StorageType(Enum):
    disk = "dd"
    aws_s3 = "s3"


class EntryType(str, Enum):
    rescue = "R"
    confiscation = "C"
    private_surrender = "P"
    quitclaim = "Q"
    temporary_owner_surrender = "T"
    other_structure_surrender = "O"
    rientro = "N"
    left_at_clinic = "L"
    born_in_structure = "B"
    liv = "V"
    left_at_gate = "G"


ENTRY_TYPE_LABELS = {
    EntryType.rescue: "Recupero",
    EntryType.confiscation: "Sequestro",
    EntryType.private_surrender: "Conferimento da privato",
    EntryType.quitclaim: "Rinuncia di proprietà",
    EntryType.temporary_owner_surrender: "Conferimento temporaneo del padrone",
    EntryType.other_structure_surrender: "Cessione da altra struttura",
    EntryType.rientro: "Rientro",
    EntryType.left_at_clinic: "Lasciato in clinica",
    EntryType.born_in_structure: "Nato in struttura",
    EntryType.liv: "LIV",
    EntryType.left_at_gate: "Lasciato al cancello",
}

# Pro bono entry types: not accounted to any municipality, so they are
# excluded from the "giorni cane" (animal days) report
PRO_BONO_ENTRY_TYPES = {
    EntryType.liv,
}

# Entry types that should set in_shelter_from date
HEALTHCARE_STAGE_ENTRY_TYPES = {
    EntryType.rescue,
    EntryType.confiscation,
    EntryType.private_surrender,
    EntryType.quitclaim,
    EntryType.left_at_clinic,
    EntryType.liv,
    EntryType.left_at_gate,
    EntryType.born_in_structure,
}

# Entry types whose animals always arrive without a chip
WITHOUT_CHIP_ENTRY_TYPES = {
    EntryType.born_in_structure,
}


class ExitType(str, Enum):
    adoption = "A"
    temporary_adoption = "T"
    death = "D"
    return_ = "R"
    disappeared = "I"
    custody = "C"
    territory_release = "L"


EXIT_TYPE_LABELS = {
    ExitType.adoption: "Adozione",
    ExitType.temporary_adoption: "Adozione Temporanea",
    ExitType.death: "Morte",
    ExitType.return_: "Restituzione",
    ExitType.disappeared: "Scomparsa",
    ExitType.territory_release: "Reimmesso sul territorio",
}

# Exit types restricted to specific animal races (race ids, see races.csv:
# C=dog, G=cat). Exit types not listed here are allowed for every race.
EXIT_TYPE_RACES: dict[ExitType, frozenset[str]] = {
    ExitType.territory_release: frozenset({"G"}),
}

# Types never counted in the overview report (report riepilogativo), as
# in the shelter's own sheet. Mirrored in frontend/src/constants.ts.
OVERVIEW_EXCLUDED_ENTRY_TYPES: frozenset[EntryType] = frozenset(
    {EntryType.left_at_clinic, EntryType.liv}
)
OVERVIEW_EXCLUDED_EXIT_TYPES: frozenset[ExitType] = frozenset(
    {ExitType.custody}
)


def is_exit_type_allowed_for_race(exit_type: ExitType, race_id: str) -> bool:
    races = EXIT_TYPE_RACES.get(ExitType(exit_type))
    return races is None or race_id in races


class AnimalStage(Enum):
    shelter = "S"
    hospital = "H"


class AnimalSize(IntEnum):
    mini = 0
    small = 1
    medium = 2
    big = 3


SIZE_LABELS = {
    AnimalSize.mini: "Mini",
    AnimalSize.small: "Piccolo",
    AnimalSize.medium: "Medio",
    AnimalSize.big: "Grande",
}


class AnimalFur(IntEnum):
    very_short = auto()
    short = auto()
    curly_long = auto()
    straight_long = auto()
    curly = auto()
    semilong = auto()
    long = auto()
    hard = auto()
    frangiato = auto()
    cordato = auto()
    medio = auto()


FUR_LABELS = {
    AnimalFur.very_short: "Raso",
    AnimalFur.short: "Corto",
    AnimalFur.curly: "Riccio",
    AnimalFur.semilong: "Semilungo",
    AnimalFur.long: "Lungo",
    AnimalFur.hard: "Duro",
    AnimalFur.frangiato: "Frangiato",
    AnimalFur.cordato: "Cordato",
    AnimalFur.curly_long: "Lungo riccio",
    AnimalFur.straight_long: "Lungo liscio",
    AnimalFur.medio: "Medio",
}

ANIMAL_STAGE_LABELS = {
    AnimalStage.hospital: "Sanitario",
    AnimalStage.shelter: "Rifugio",
}


class EntryResult(Enum):
    completed = "C"
    failed = "F"
    returned = "R"


ENTRY_RESULT_LABELS = {
    EntryResult.completed: "Completato",
    EntryResult.failed: "Fallito",
    EntryResult.returned: "Restituito",
}


class IDDocumentType(Enum):
    identity_card = "id"
    driving_licence = "dl"
    passport = "pa"
    residence_permit = "ps"


ID_DOCUMENT_TYPE_LABELS = {
    IDDocumentType.identity_card: "Carta di identità",
    IDDocumentType.driving_licence: "Patente di guida",
    IDDocumentType.passport: "Passaporto",
    IDDocumentType.residence_permit: "Permesso di soggiorno",
}


class StructureType(str, Enum):
    sanitary = "S"
    shelter = "R"


class AnimalEvent(Enum):
    """Event types for animal activity logging"""

    # Automatic events
    create = "CR"  # Animal creation
    exit_ = "EX"  # Animal exit (adoption, death, etc.)
    exit_deleted = "ED"  # Animal exit deleted (reverted by superuser)
    new_entry = "NE"  # New animal entry (re-entry)
    entry_complete = "EC"  # Entry completion with entry date
    data_update = "DU"  # Animal data update
    chip_assigned = "CA"  # Chip code assignment
    moved_to_shelter = "MS"  # Moved from hospital to shelter
    temp_adoption_confirmed = "TC"  # Temporary adoption confirmed as final
    temp_adoption_undone = "TU"  # Temporary adoption undone (animal returned)
    move_structure = "MV"  # Animal moved to another structure
    therapy = "TH"  # Therapy created
    therapy_deleted = "THD"  # Therapy soft-deleted
    document_rerendered = "DR"  # Rendered document regenerated


class ReminderUnit(str, Enum):
    day = "day"
    week = "week"
    month = "month"
    year = "year"


class ApiErrorCode(Enum):
    existing_chip_code = "ECC"


class DocKindCode(Enum):
    comunicazione_ingresso = "CI"
    documento_ingresso = "IN"
    iscrizione_anagrafie_canina = "IA"
    spostamento_sanitario_rifugio = "SS"
    uscita = "U"
    documento_identita = "ID"
    varie = "V"
    attribuzione_chip = "C"
    affido = "AF"
    adozione = "AD"
    variazione = "VA"


# Document kinds strictly tied to a specific animal_entry. A document of one of
# these kinds must reference the entry (entry/exit event) it belongs to.
# Includes both the auto-generated kinds and their signed-upload counterparts.
ENTRY_TIED_DOC_KIND_CODES: frozenset[str] = frozenset(
    {"CI", "U", "UF", "AD", "ADF", "AF", "AFF", "VA", "VAF", "RP"}
)

# Subset of ENTRY_TIED_DOC_KIND_CODES generated/produced by an exit (adoption,
# affido, return, variation, exit comms). These are soft-deleted together with
# the exit when a superuser deletes it. The entry-arrival doc (CI) is excluded.
EXIT_DOC_KIND_CODES: frozenset[str] = frozenset(
    {"U", "UF", "AD", "ADF", "AF", "AFF", "VA", "VAF", "RP"}
)

# Rendered document kinds that have an active generator and can therefore be
# re-rendered (and flagged "dirty" when their embedded data changes).
RERENDERABLE_DOC_KIND_CODES: frozenset[str] = frozenset({"CI", "AD", "VA"})


class RecurrenceType(str, Enum):
    DAILY = "day"
    WEEKLY = "week"
    MONTHLY = "month"
    YEARLY = "year"


RECURRENCE_LABELS: dict[RecurrenceType, str] = {
    RecurrenceType.DAILY: "giornaliera",
    RecurrenceType.WEEKLY: "settimanale",
    RecurrenceType.MONTHLY: "mensile",
    RecurrenceType.YEARLY: "annuale",
}


EXCEL_MEDIA_TYPE = "application/vnd.openxmlformats-officedocument."
"spreadsheetml.sheet,application/vnd.ms-excel"
