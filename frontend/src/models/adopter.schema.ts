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
    name: z.string().trim().nullish(),
    surname: z.string().trim().nullish(),
    fiscal_code: z.string().trim().nullish(),
    phone: z.string().trim().nullish(),
    city: z.string().trim().nullish(),
    sort_field: z.string().nullish(),
    sort_order: z.number().nullish(),
})

export type AdopterSearch = z.infer<typeof adopterSearchSchema>

export const paginatedAdopterSearchResultSchema =
    createPaginatedResponseSchema(adopterSchema)

export type PaginatedAdopterSearchResult = z.infer<
    typeof paginatedAdopterSearchResultSchema
>
