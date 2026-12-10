import { format } from "date-fns"
import { z } from "zod"
import {
    createPaginatedResponseSchema,
    paginationQuerySchema,
} from "./pagination.schema"
import { dateFromString } from "./validators"

/** A required string whose missing/null value reads as `message`. */
const requiredString = (message: string) =>
    z.string({ required_error: message, invalid_type_error: message }).trim()

export const newAdopterSchema = z.object({
    name: requiredString("Inserisci il nome").min(1, "Inserisci il nome"),
    surname: requiredString("Inserisci il cognome").min(
        1,
        "Inserisci il cognome",
    ),
    fiscal_code: requiredString("Inserisci il codice fiscale").length(
        16,
        "Il codice fiscale deve avere 16 caratteri",
    ),
    residence_city_code: requiredString(
        "Seleziona il comune di residenza",
    ).length(4, "Seleziona il comune di residenza"),
    phone: requiredString("Inserisci il telefono").min(
        9,
        "Il telefono deve avere almeno 9 cifre",
    ),
    document_type: requiredString("Seleziona il tipo di documento").length(
        2,
        "Seleziona il tipo di documento",
    ),
    document_number: requiredString("Inserisci il numero del documento"),
    document_release_date: dateFromString
        .transform((date) => (date ? format(date, "yyyy-MM-dd") : null))
        .optional(),
    document_issuer: z
        .string()
        .trim()
        .max(255)
        .nullish()
        .transform((issuer) => (issuer === "" ? null : issuer)),
})

export type NewAdopter = z.infer<typeof newAdopterSchema>

export const adopterSchema = newAdopterSchema.extend({
    id: z.number(),
    document_type: z.string().trim().length(2).nullish(),
    document_number: z.string().trim().nullish(),
    city: z.string().trim().nullish(),
})

export type Adopter = z.infer<typeof adopterSchema>

export const adopterSearchSchema = paginationQuerySchema.extend({
    q: z.string().trim().nullish(),
    with_active_adoptions: z.boolean().nullish(),
    name: z.string().trim().nullish(),
    surname: z.string().trim().nullish(),
    fiscal_code: z.string().trim().nullish(),
    phone: z.string().trim().nullish(),
    city: z.string().trim().nullish(),
    sort_field: z.string().nullish(),
    sort_order: z.number().nullish(),
})

export type AdopterSearch = z.infer<typeof adopterSearchSchema>

export const adopterSearchResultSchema = adopterSchema.extend({
    province: z.string().nullish(),
    adoptions_count: z.number().default(0),
    active_adoptions_count: z.number().default(0),
    created_at: z.string().nullish(),
})

export type AdopterSearchResult = z.infer<typeof adopterSearchResultSchema>

export const paginatedAdopterSearchResultSchema =
    createPaginatedResponseSchema(adopterSearchResultSchema)

export type PaginatedAdopterSearchResult = z.infer<
    typeof paginatedAdopterSearchResultSchema
>

/**
 * Adopter as shown in the profile page. Read-only: dates stay ISO strings
 * so that plain dates (birth, document release) are not shifted by the
 * browser timezone.
 */
export const adopterProfileSchema = z.object({
    id: z.number(),
    name: z.string(),
    surname: z.string(),
    fiscal_code: z.string(),
    phone: z.string(),
    birth_date: z.string().nullish(),
    birth_city_code: z.string().nullish(),
    birth_city_name: z.string().nullish(),
    birth_province: z.string().nullish(),
    residence_city_code: z.string(),
    residence_city_name: z.string().nullish(),
    residence_province: z.string().nullish(),
    document_type: z.string().nullish(),
    document_number: z.string().nullish(),
    document_release_date: z.string().nullish(),
    document_issuer: z.string().nullish(),
    created_at: z.string().nullish(),
    updated_at: z.string().nullish(),
    adoptions_count: z.number().default(0),
    active_adoptions_count: z.number().default(0),
})

export type AdopterProfile = z.infer<typeof adopterProfileSchema>

export const adoptionStatusSchema = z.enum(["active", "returned", "cancelled"])

export type AdoptionStatus = z.infer<typeof adoptionStatusSchema>

export const adopterAdoptionSchema = z.object({
    adoption_id: z.number(),
    animal_id: z.number(),
    animal_code: z.string(),
    animal_name: z.string().nullish(),
    race_id: z.string(),
    breed_name: z.string().nullish(),
    sex: z.number().nullish(),
    chip_code: z.string().nullish(),
    animal_deleted: z.boolean().default(false),
    animal_entry_id: z.number(),
    entry_date: z.string().nullish(),
    exit_date: z.string().nullish(),
    exit_type: z.string().nullish(),
    location_address: z.string().nullish(),
    location_city_name: z.string().nullish(),
    created_at: z.string(),
    completed_at: z.string().nullish(),
    returned_at: z.string().nullish(),
    deleted_at: z.string().nullish(),
    status: adoptionStatusSchema,
})

export type AdopterAdoption = z.infer<typeof adopterAdoptionSchema>

export const adopterDocumentSchema = z.object({
    document_id: z.number(),
    animal_id: z.number(),
    animal_code: z.string(),
    animal_name: z.string().nullish(),
    animal_entry_id: z.number().nullish(),
    document_kind_code: z.string(),
    document_kind_name: z.string().nullish(),
    title: z.string().nullish(),
    dirty: z.boolean().default(false),
    created_at: z.string(),
})

export type AdopterDocument = z.infer<typeof adopterDocumentSchema>

export const adopterActivitySchema = z.object({
    kind: z.enum(["adopter_created", "adopter_updated", "animal_event"]),
    created_at: z.string(),
    event_code: z.string().nullish(),
    description: z.string(),
    animal_id: z.number().nullish(),
    animal_code: z.string().nullish(),
    animal_name: z.string().nullish(),
    user_name: z.string().nullish(),
    data: z.record(z.any()).nullish(),
})

export type AdopterActivity = z.infer<typeof adopterActivitySchema>
