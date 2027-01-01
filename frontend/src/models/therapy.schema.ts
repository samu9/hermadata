import { z } from "zod"

export const reminderUnitSchema = z.enum(["day", "week", "month", "year"])
export type ReminderUnit = z.infer<typeof reminderUnitSchema>

export const reminderUnitLabels: Record<ReminderUnit, string> = {
    day: "giorni",
    week: "settimane",
    month: "mesi",
    year: "anni",
}

export const therapySchema = z.object({
    id: z.number(),
    animal_id: z.number(),
    vet: z.object({
        id: z.number(),
        business_name: z.string(),
        name: z.string().nullish(),
        surname: z.string().nullish(),
    }).nullable(),
    start_date: z.string(),
    end_date: z.string().nullable(),
    description: z.string(),
    reminder_value: z.number().nullable(),
    reminder_unit: reminderUnitSchema.nullable(),
    animal_log_id: z.number().nullable(),
    prescription_document_id: z.number().nullable(),
    transport_document_id: z.number().nullable(),
})

export type Therapy = z.infer<typeof therapySchema>

export const therapyReminderSchema = z.object({
    therapy_id: z.number(),
    animal_id: z.number(),
    animal_code: z.string(),
    animal_name: z.string().nullable(),
    description: z.string(),
    next_due_date: z.string(),
    reminder_value: z.number(),
    reminder_unit: reminderUnitSchema,
})

export type TherapyReminder = z.infer<typeof therapyReminderSchema>

const therapyFields = z.object({
    vet_id: z.number().int().positive().nullable().optional(),
    start_date: z.string().min(1, "Data inizio obbligatoria"),
    end_date: z.string().nullable().optional(),
    description: z
        .string()
        .trim()
        .min(5, "La descrizione deve contenere almeno 5 caratteri"),
    reminder_value: z.number().int().positive().nullable().optional(),
    reminder_unit: reminderUnitSchema.nullable().optional(),
})

export const editTherapySchema = therapyFields.superRefine((data, ctx) => {
    if (data.end_date && data.end_date < data.start_date) {
        ctx.addIssue({
            code: z.ZodIssueCode.custom,
            path: ["end_date"],
            message: "La data di fine precede la data di inizio",
        })
    }
    if ((data.reminder_value == null) !== (data.reminder_unit == null)) {
        ctx.addIssue({
            code: z.ZodIssueCode.custom,
            path: ["reminder_value"],
            message: "Specificare valore e unità oppure cancellare entrambi",
        })
    }
})

export const newTherapySchema = therapyFields.superRefine((data, ctx) => {
    if (data.end_date) {
        const today = new Date()
        today.setHours(0, 0, 0, 0)
        if (new Date(data.end_date) < today) {
            ctx.addIssue({
                code: z.ZodIssueCode.custom,
                path: ["end_date"],
                message: "La data di fine deve essere nel futuro",
            })
        }
    }
})

export type NewTherapy = z.infer<typeof newTherapySchema>

export type TherapyUpdate = NewTherapy &
    Partial<Pick<Therapy, "prescription_document_id" | "transport_document_id">>
