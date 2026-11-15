export enum ApiErrorCode {
    existingChipCode = "ECC",
}

export enum Permission {
    CREATE_ANIMAL = "CA",
    MAKE_ADOPTION = "MA",
    UPLOAD_DOCUMENT = "UD",
    EDIT_ADOPTER = "EAD",
    EDIT_ANIMAL = "EAN",
    BROWSE_PRESENT_ANIMALS = "BPA",
    BROWSE_NOT_PRESENT_ANIMALS = "BNA",
    BROWSE_ADOPTERS = "BAD",
    BROWSE_VETS = "BAV",
    EDIT_VET = "EV",
    UPLOAD_VET_DOCUMENT = "UVD",
    DOWNLOAD_DOCUMENT = "DD",
    DOWNLOAD_SUMMARY = "DS",
    DOWNLOAD_DAYS_REPORT = "DDR",
    DOWNLOAD_ENTRIES_REPORT = "DER",
    DOWNLOAD_EXITS_REPORT = "DXR",
    SET_DOCUMENT_PERMISSION = "SDP",
    MANAGE_USERS = "MU",
    BROWSE_DELETED_ANIMALS = "BDA",
    ADD_ANIMAL_EVENT = "AAE",
    BROWSE_ANIMAL_EVENTS = "BAE",
    UPLOAD_ANIMAL_IMAGE = "UAI",
    BROWSE_HEALTH_ACTIVITY = "BHA",
    CREATE_HEALTH_ACTIVITY = "CHA",
    EDIT_HEALTH_ACTIVITY = "EHA",
    DELETE_HEALTH_ACTIVITY = "DHA",
}

// Each report of the "Estrazioni" page has its own permission
export const REPORT_PERMISSIONS = [
    Permission.DOWNLOAD_SUMMARY,
    Permission.DOWNLOAD_DAYS_REPORT,
    Permission.DOWNLOAD_ENTRIES_REPORT,
    Permission.DOWNLOAD_EXITS_REPORT,
]

export type SeverityType =
    | "success"
    | "secondary"
    | "info"
    | "warning"
    | "danger"
    | "help"
    | undefined

// Entry/exit types never counted in the overview report (report
// riepilogativo). Mirrors OVERVIEW_EXCLUDED_*_TYPES in the backend
// constants: left at clinic, LIV; custody.
export const OVERVIEW_EXCLUDED_ENTRY_TYPES = ["L", "V"]
export const OVERVIEW_EXCLUDED_EXIT_TYPES = ["C"]

// Document kinds strictly tied to a specific animal entry/exit event.
// Mirrors ENTRY_TIED_DOC_KIND_CODES in the backend constants.
export const ENTRY_TIED_DOC_KIND_CODES = [
    "CI",
    "U",
    "UF",
    "AD",
    "ADF",
    "AF",
    "AFF",
    "VA",
    "VAF",
    "RP",
]

export const REQUIRED_EXIT_FIELDS_LABELS: Record<string, string> = {
    chip_code: "Microchip",
    fur: "Pelo",
    color: "Colore",
    breed_id: "Razza",
    sex: "Sesso",
    birth_date: "Data di nascita",
    size: "Taglia",
    entry_date: "Data ingresso",
}

// Adopter identity document types. Mirrors IDDocumentType in the backend.
export const ID_DOCUMENT_TYPE_OPTIONS = [
    { name: "Carta di identità", id: "id" },
    { name: "Patente di guida", id: "dl" },
    { name: "Passaporto", id: "pa" },
    { name: "Permesso di soggiorno", id: "ps" },
]
