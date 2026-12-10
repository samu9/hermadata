import { z } from "zod"
import { ENTRY_TIED_DOC_KIND_CODES } from "../constants"
import {
    createPaginatedResponseSchema,
    paginationQuerySchema,
} from "./pagination.schema"
import {
    animalCodeValidator,
    animalRaceValidator,
    breedNameValidator,
    chipCodeValidator,
    cityCodeValidator,
    dateFromString,
    dateOnly,
} from "./validators"

export const newAnimalEntrySchema = z.object({
    race_id: z.string().length(1).nullish(),
    rescue_city_code: cityCodeValidator,

    entry_type: z.string(),
    healthcare_stage: z.boolean().optional(),
    without_chip: z.boolean().optional(),
    structure_id: z.number(),
})

export type NewAnimalEntry = z.infer<typeof newAnimalEntrySchema>

export const animalEntrySchema = z.object({
    id: z.number(),
    entry_date: dateOnly,
    exit_date: dateOnly.nullish(),
    entry_type: z.string(),
    exit_type: z.string().nullish(),
    entry_notes: z.string().trim().nullish(),
    exit_notes: z.string().trim().nullish(),
    without_chip: z.boolean().optional(),
})

export type AnimalEntry = z.infer<typeof animalEntrySchema>

export const animalSchema = z.object({
    code: animalCodeValidator,
    name: z.string().trim().nullable().optional(),
    race_id: animalRaceValidator,
    breed_id: z.number().nullish(),
    sterilized: z.boolean().nullish(),

    entry_date: dateOnly,
    entry_type: z.string(),

    exit_date: dateOnly.nullish(),
    exit_type: z.string().nullish(),

    birth_date: dateOnly.nullish(),

    stage: z.string().nullish(),
    adoptability_index: z.number().optional(),
    chip_code: z.string().trim().nullish(),
    chip_code_set: z.boolean(),
    profile_image_id: z.number().nullable(),
    sex: z.number().nullable(),
    notes: z.string().trim().nullish(),
    fur: z.number().nullish(),
    size: z.number().nullish(),
    color: z.number().nullish(),
    in_shelter_from: dateFromString.nullish(),
    healthcare_stage: z.boolean().optional(),
    without_chip: z.boolean().optional(),
    structure_id: z.number().nullish(),
    deleted_at: dateFromString.nullish(),
    entries: z.array(animalEntrySchema).optional(),
})

export type Animal = z.infer<typeof animalSchema>

export const animalEditSchema = z.object({
    name: z.string().trim().nullable().optional(),
    chip_code: z.preprocess(
        (arg) =>
            typeof arg === "string" && arg.trim() === "" ? null : arg,
        chipCodeValidator.nullish(),
    ),
    chip_code_set: z.boolean(),

    birth_date: dateOnly.nullish(),
    fur: z.number().nullish(),
    color: z.number().nullish(),
    size: z.number().nullish(),
    sterilized: z.boolean().nullish(),
    sex: z.number().nullable(),
    breed_id: z.number().nullish(),
    notes: z.string().trim().nullish(),
})

export type AnimalEdit = z.infer<typeof animalEditSchema>

// Extended schema for super users with additional administrative fields
export const animalEditSuperUserSchema = animalEditSchema.extend({
    stage: z.string().nullish(),
    adoptable: z.boolean().nullish(),
    adoptability_index: z.number().min(0).max(3).optional().nullable(),
    rescue_city_code: cityCodeValidator.nullish(),
    in_shelter_from: dateFromString.nullish(),
    entries: z.array(animalEntrySchema).optional(),
})

export type AnimalEditSuperUser = z.infer<typeof animalEditSuperUserSchema>

export const animalCompleteEntrySchema = z.object({
    entry_date: dateOnly,
})
export type AnimalCompleteEntry = z.infer<typeof animalCompleteEntrySchema>

export const updateAnimalEntrySchema = z.object({
    entry_date: dateOnly.optional(),
    entry_type: z.string().optional(),
    exit_date: dateOnly.nullish(),
    exit_type: z.string().nullish(),
    entry_notes: z.string().trim().nullish(),
    exit_notes: z.string().trim().nullish(),
    without_chip: z.boolean().optional(),
})
export type UpdateAnimalEntry = z.infer<typeof updateAnimalEntrySchema>

export const animalSearchResultSchema = z.object({
    id: z.number(),
    code: z.string(), //animalCodeValidator,
    name: z.string().nullable(),
    race_id: animalRaceValidator,
    chip_code: z.string().nullish(),
    rescue_city_code: cityCodeValidator,
    rescue_city: z.string(),
    rescue_province: z.string().length(2),
    entry_date: z
        .string()
        .nullable()
        .transform((str) => (str && new Date(str)) || null),
    entry_type: z.string(),
    exit_date: z
        .string()
        .nullish()
        .transform((str) => (str && new Date(str)) || null),
    exit_type: z.string().nullish(),
    in_shelter_from: z
        .string()
        .nullish()
        .transform((str) => (str && new Date(str)) || null),
    healthcare_stage: z.boolean().optional(),
    without_chip: z.boolean().optional(),
    structure_id: z.number(),
    deleted_at: dateFromString.nullish(),
})

export type AnimalSearchResult = z.infer<typeof animalSearchResultSchema>

export const paginatedAnimalSearchResultSchema = createPaginatedResponseSchema(
    animalSearchResultSchema,
)

export type PaginatedAnimalSearchResult = z.infer<
    typeof paginatedAnimalSearchResultSchema
>

export const animalDocUploadSchema = z
    .object({
        title: z.string().trim().min(1),
        document_kind_code: z.string().trim().min(1),
        document_id: z.number(),
        animal_entry_id: z.number().nullish(),
    })
    .superRefine((data, ctx) => {
        if (
            ENTRY_TIED_DOC_KIND_CODES.includes(data.document_kind_code) &&
            !data.animal_entry_id
        ) {
            ctx.addIssue({
                code: z.ZodIssueCode.custom,
                path: ["animal_entry_id"],
                message: "Seleziona l'ingresso a cui associare il documento",
            })
        }
    })

export type AnimalDocUpload = z.infer<typeof animalDocUploadSchema>

export const animalDocumentSchema = z.object({
    animal_id: z.number(),
    document_id: z.number(),
    document_kind_code: z.string(),
    document_kind_name: z.string().nullish(),
    title: z.string().nullish(),
    animal_entry_id: z.number().nullish(),
    dirty: z.boolean().default(false),
    rerenderable: z.boolean().default(false),
    created_at: dateFromString,
})

export type AnimalDocument = z.infer<typeof animalDocumentSchema>

export const animalSearchQuerySchema = paginationQuerySchema.extend({
    rescue_city_code: z.string().trim().nullish(),
    rescue_province: z.string().trim().nullish(),
    entry_type: z.string().nullish(),
    exit_type: z.string().nullish(),
    present: z.boolean().nullish(),
    not_present: z.boolean().nullish(),
    name: z.string().trim().nullish(),
    chip_code: z.string().trim().nullish(),
    race_id: z.string().nullish(),
    sort_field: z.string().nullish(),
    sort_order: z.number().nullish(),
    cats: z.boolean().nullish(),
    dogs: z.boolean().nullish(),
    deleted: z.boolean().nullish(),
    structure_ids: z.array(z.number()).nullish(),
})

export type AnimalSearchQuery = z.infer<typeof animalSearchQuerySchema>

export type AnimalListReportExtraField = "age" | "sterilized"

export const newAnimalAdoptionSchema = z.object({
    animal_id: z.number(),
    adopter_id: z.number(),
    completed: z.boolean().nullish(),
})

export type NewAnimalAdoption = z.infer<typeof newAnimalAdoptionSchema>

export const animalExitSchema = z
    .object({
        animal_id: z.number(),
        exit_type: z.string(),
        exit_date: dateOnly.refine((val): val is string => val !== null, {
            message: "La data di uscita è obbligatoria",
        }),
        exit_data: z.record(z.string(), z.any()).nullish(),
        adopter_id: z.number().nullish(),
        location_address: z.string().trim().nullish(),
        location_city_code: z.string().trim().nullish(),
        notes: z.string().trim().nullish(),
    })
    .refine((data) => {
        if (["A", "T", "R"].includes(data.exit_type)) {
            return (
                data.adopter_id &&
                data.location_address &&
                data.location_city_code
            )
        }
        return true
    })

export type AnimalExit = z.infer<typeof animalExitSchema>

export const animalDaysRequestSchema = z.object({
    race_ids: z.array(z.string()).min(1),
    from_date: dateOnly,
    to_date: dateOnly,
    city_code: z.string(),
})

export type AnimalDaysRequestSchema = z.infer<typeof animalDaysRequestSchema>

export const animalEntriesReportSchema = animalDaysRequestSchema.extend({
    entry_type: z.string(),
})

export type AnimalEntriesReportSchema = z.infer<
    typeof animalEntriesReportSchema
>

export const animalExitsReportSchema = animalDaysRequestSchema.extend({
    exit_type: z.string(),
})

export type AnimalExitsReportSchema = z.infer<typeof animalExitsReportSchema>

export const animalOverviewReportSchema = z
    .object({
        race_ids: z.array(z.string()).min(1),
        from_date: dateOnly.nullish(),
        to_date: dateOnly.nullish(),
        // empty = every comune (for restricted users: their comuni)
        city_codes: z.array(z.string()),
        entry_types: z.array(z.string()),
        exit_types: z.array(z.string()),
        // one daily sheet per comune instead of the comuni summed
        split_by_city: z.boolean().default(false),
    })
    .refine((d) => d.from_date || d.to_date, {
        message: "Indicare almeno una data",
        path: ["from_date"],
    })
    .refine((d) => !d.from_date || !d.to_date || d.from_date <= d.to_date, {
        message: "La data di inizio deve precedere la data di fine",
        path: ["to_date"],
    })
    .refine((d) => d.entry_types.length > 0 || d.exit_types.length > 0, {
        message: "Selezionare almeno un tipo di ingresso o di uscita",
        path: ["entry_types"],
    })

export type AnimalOverviewReportSchema = z.infer<
    typeof animalOverviewReportSchema
>

export const addFurColorSchema = z.object({
    name: breedNameValidator,
})
export type NewFurColor = z.infer<typeof addFurColorSchema>

export const exitCheckResultSchema = z.object({
    can_exit: z.boolean(),
    missing_fields: z.array(z.string()),
})
export type ExitCheckResult = z.infer<typeof exitCheckResultSchema>

export const animalLogSchema = z.object({
    id: z.number(),
    animal_id: z.number(),
    event: z.string(),
    event_description: z.string(),
    event_category: z.string(),
    data: z.record(z.any()).nullable(),
    user_id: z.number().nullable(),
    created_at: z.string(), // DateTime string
})

export type AnimalLog = z.infer<typeof animalLogSchema>

export const newAnimalLogSchema = z.object({
    event: z.string(),
    data: z.record(z.any()),
    user_id: z.number().nullish(),
})

export type NewAnimalLog = z.infer<typeof newAnimalLogSchema>

export const animalImageSchema = z.object({
    id: z.number(),
    animal_id: z.number(),
    filename: z.string(),
    mimetype: z.string(),
    is_profile: z.boolean(),
    created_at: z.string(),
})

export type AnimalImage = z.infer<typeof animalImageSchema>

export const familyAnimalSchema = z.object({
    id: z.number(),
    code: z.string(),
    name: z.string().nullable(),
    sex: z.number().nullable(),
})

export const animalFamilySchema = z.object({
    mother: familyAnimalSchema.nullable(),
    father: familyAnimalSchema.nullable(),
    mother_hidden: z.boolean().default(false),
    father_hidden: z.boolean().default(false),
    children: familyAnimalSchema.array(),
    siblings: familyAnimalSchema.array(),
})

export type FamilyAnimal = z.infer<typeof familyAnimalSchema>
export type AnimalFamily = z.infer<typeof animalFamilySchema>
export type UpdateAnimalFamily = {
    mother_id?: number | null
    father_id?: number | null
}
