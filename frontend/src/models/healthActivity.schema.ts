import { z } from "zod"

export const HEALTH_CATEGORIES = ["VAC", "VIS", "ALT"] as const
export type HealthCategory = (typeof HEALTH_CATEGORIES)[number]

export const HEALTH_CATEGORY_META: Record<
    HealthCategory,
    { label: string; plural: string; icon: string; descriptionLabel: string }
> = {
    VAC: {
        label: "Vaccinazione",
        plural: "Vaccinazioni",
        icon: "pi pi-shield",
        descriptionLabel: "Vaccino",
    },
    VIS: {
        label: "Visita veterinaria",
        plural: "Visite veterinarie",
        icon: "pi pi-user",
        descriptionLabel: "Motivo ed esito",
    },
    ALT: {
        label: "Altro",
        plural: "Altro",
        icon: "pi pi-bookmark",
        descriptionLabel: "Descrizione",
    },
}

/** Categories whose events are performed by a vet. */
export const VET_CATEGORIES: HealthCategory[] = ["VAC", "VIS"]

const isoDate = z
    .string()
    .regex(/^\d{4}-\d{2}-\d{2}$/, "Data obbligatoria")
    .refine((value) => {
        const date = new Date(`${value}T00:00:00Z`)
        return !isNaN(date.getTime()) && date.toISOString().slice(0, 10) === value
    }, "Data non valida")

export const healthActivityWriteSchema = z
    .object({
        category: z.enum(HEALTH_CATEGORIES),
        activity_date: isoDate,
        description: z.string().trim().min(1, "Descrizione obbligatoria"),
        vet_id: z.number().nullish(),
        vaccine_batch: z.string().trim().max(50, "Lotto troppo lungo").nullish(),
        // Empty inputs mean "not set"
        next_due_date: z.preprocess((value) => value || null, isoDate.nullable()),
    })
    .superRefine((data, ctx) => {
        if (
            data.category === "VAC" &&
            data.next_due_date &&
            data.next_due_date < data.activity_date
        ) {
            ctx.addIssue({
                code: z.ZodIssueCode.custom,
                path: ["next_due_date"],
                message: "Il richiamo non può precedere la vaccinazione",
            })
        }
    })
    // Send only the fields the category uses
    .transform((data) => ({
        ...data,
        vet_id: VET_CATEGORIES.includes(data.category) ? data.vet_id ?? null : null,
        vaccine_batch:
            data.category === "VAC" ? data.vaccine_batch || null : null,
        next_due_date:
            data.category === "VAC" ? data.next_due_date || null : null,
    }))

export const healthActivityDocumentSchema = z.object({
    id: z.number(),
    document_id: z.number(),
    filename: z.string(),
    mimetype: z.string(),
})

export const healthActivitySchema = z.object({
    id: z.number(),
    animal_id: z.number(),
    category: z.enum(HEALTH_CATEGORIES),
    activity_date: z.string(),
    description: z.string(),
    vet_id: z.number().nullish(),
    vet_name: z.string().nullish(),
    vaccine_batch: z.string().nullish(),
    next_due_date: z.string().nullish(),
    documents: z.array(healthActivityDocumentSchema),
})

/** A health event as listed on the profile of the vet who did it. */
export const vetHealthActivitySchema = healthActivitySchema.extend({
    animal_code: z.string(),
    animal_name: z.string().nullish(),
})

export const healthVetOptionSchema = z.object({
    id: z.number(),
    label: z.string(),
})

export type HealthActivity = z.infer<typeof healthActivitySchema>
export type HealthActivityDocument = z.infer<typeof healthActivityDocumentSchema>
/** State of the event form, before validation. */
export type HealthActivityForm = {
    category: HealthCategory
    activity_date: string
    description: string
    vet_id?: number | null
    vaccine_batch?: string | null
    next_due_date?: string | null
}
export type HealthActivityWrite = z.output<typeof healthActivityWriteSchema>
export type VetHealthActivity = z.infer<typeof vetHealthActivitySchema>
export type HealthVetOption = z.infer<typeof healthVetOptionSchema>
export type HealthActivityFilters = {
    description?: string
    from_date?: string
    to_date?: string
    category?: HealthCategory[]
}
