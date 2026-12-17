import { format } from "date-fns"
import { z } from "zod"
import {
    createPaginatedResponseSchema,
    paginationQuerySchema,
} from "./pagination.schema"

/** Partita IVA (11 digits) or codice fiscale (16 characters). */
const FISCAL_CODE = z
    .string()
    .trim()
    .toUpperCase()
    .regex(
        /^(\d{11}|[A-Z0-9]{16})$/,
        "Inserisci una partita IVA (11 cifre) o un codice fiscale",
    )

const optionalText = z.string().trim().max(255).nullish()

export const newVetSchema = z.object({
    business_name: z
        .string({ required_error: "Ragione sociale obbligatoria" })
        .trim()
        .min(1, "Ragione sociale obbligatoria")
        .max(100),
    fiscal_code: FISCAL_CODE,
    name: optionalText,
    surname: optionalText,
    phone: z
        .string()
        .trim()
        .regex(/^[\d+. ]*$/, "Numero di telefono non valido")
        .nullish(),
    email: z
        .string()
        .trim()
        .email("Email non valida")
        .or(z.literal(""))
        .nullish(),
    address: optionalText,
    city_code: z.string().nullish(),
    notes: z.string().trim().nullish(),
})

export type NewVet = z.infer<typeof newVetSchema>

/**
 * Vet as returned by the API. Loose on purpose: legacy rows may not meet
 * the form rules above.
 */
export const vetSchema = z.object({
    id: z.number(),
    business_name: z.string(),
    fiscal_code: z.string(),
    name: z.string().nullish(),
    surname: z.string().nullish(),
    phone: z.string().nullish(),
    email: z.string().nullish(),
    address: z.string().nullish(),
    city_code: z.string().nullish(),
    notes: z.string().nullish(),
})

export type Vet = z.infer<typeof vetSchema>

export const vetSearchResultSchema = vetSchema.extend({
    city: z.string().nullish(),
    province: z.string().nullish(),
    documents_count: z.number(),
    created_at: z.string().nullish(),
})

export type VetSearchResult = z.infer<typeof vetSearchResultSchema>

export const vetSearchSchema = paginationQuerySchema.extend({
    q: z.string().trim().nullish(),
    sort_field: z.string().nullish(),
    sort_order: z.number().nullish(),
})

export type VetSearch = z.infer<typeof vetSearchSchema>

export const paginatedVetSearchResultSchema = createPaginatedResponseSchema(
    vetSearchResultSchema,
)

export type PaginatedVetSearchResult = z.infer<
    typeof paginatedVetSearchResultSchema
>

/** Decimals are serialized as strings by the backend. */
const money = z.coerce.number()

export const vetProfileSchema = vetSchema.extend({
    city_name: z.string().nullish(),
    province: z.string().nullish(),
    documents_count: z.number(),
    invoices_count: z.number(),
    invoices_total: money,
    created_at: z.string().nullish(),
    updated_at: z.string().nullish(),
})

export type VetProfile = z.infer<typeof vetProfileSchema>

export const VET_DOCUMENT_KINDS = ["F", "A"] as const
export type VetDocumentKind = (typeof VET_DOCUMENT_KINDS)[number]

export const VET_DOCUMENT_KIND_OPTIONS: {
    id: VetDocumentKind
    name: string
}[] = [
    { id: "F", name: "Fattura" },
    { id: "A", name: "Altro" },
]

export const vetDocumentKindLabel = (kind: string) =>
    VET_DOCUMENT_KIND_OPTIONS.find((o) => o.id === kind)?.name ?? kind

export const vetDocumentSchema = z.object({
    id: z.number(),
    vet_id: z.number(),
    document_id: z.number(),
    kind: z.enum(VET_DOCUMENT_KINDS),
    document_date: z.string(),
    amount: money.nullish(),
    causal: z.string().nullish(),
    description: z.string().nullish(),
    filename: z.string(),
    mimetype: z.string(),
    created_at: z.string(),
})

export type VetDocument = z.infer<typeof vetDocumentSchema>

/**
 * Upload form: an invoice (F) needs amount and causale, any other
 * document only the date. The payload drops the fields the kind
 * does not use.
 */
export const newVetDocumentSchema = z
    .object({
        // Checked in superRefine so that every missing field is reported
        // at once, not only after a file is uploaded
        document_id: z.number().nullish(),
        kind: z.enum(VET_DOCUMENT_KINDS, {
            required_error: "Seleziona il tipo",
        }),
        document_date: z.date({
            required_error: "Data obbligatoria",
            invalid_type_error: "Data obbligatoria",
        }),
        amount: z.number().nonnegative().nullish(),
        causal: z.string().trim().max(255).nullish(),
        description: z.string().trim().max(255).nullish(),
    })
    .superRefine((data, ctx) => {
        if (!data.document_id) {
            ctx.addIssue({
                code: z.ZodIssueCode.custom,
                path: ["document_id"],
                message: "Carica un file",
            })
        }
        if (data.kind !== "F") return
        if (data.amount === null || data.amount === undefined) {
            ctx.addIssue({
                code: z.ZodIssueCode.custom,
                path: ["amount"],
                message: "Importo obbligatorio",
            })
        }
        if (!data.causal) {
            ctx.addIssue({
                code: z.ZodIssueCode.custom,
                path: ["causal"],
                message: "Causale obbligatoria",
            })
        }
    })
    .transform((data) => ({
        document_id: data.document_id as number,
        kind: data.kind,
        document_date: format(data.document_date, "yyyy-MM-dd"),
        amount: data.kind === "F" ? data.amount : null,
        causal: data.kind === "F" ? data.causal : null,
        description: data.description || null,
    }))

export type NewVetDocumentForm = z.input<typeof newVetDocumentSchema>
export type NewVetDocument = z.output<typeof newVetDocumentSchema>
