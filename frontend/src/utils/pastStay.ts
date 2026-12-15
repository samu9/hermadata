import { format } from "date-fns"
import { AnimalEntry } from "../models/animal.schema"

/** Normalize a form/API date to a "yyyy-MM-dd" key (null if missing). */
export const toDayKey = (
    value: Date | string | null | undefined,
): string | null => {
    if (!value) return null
    if (value instanceof Date) {
        return isNaN(value.getTime()) ? null : format(value, "yyyy-MM-dd")
    }
    return value.slice(0, 10)
}

export const formatDayKey = (key: string) =>
    format(new Date(key + "T00:00:00"), "dd/MM/yyyy")

export type LaterStays = {
    /** Entry date of the stay right after the given date. */
    next: string
    /** Entry date of the latest stay: it stays the current one. */
    latest: string
}

/**
 * Stays starting after `entryDate`. When there are any, the stay being
 * entered is a past one being back-filled: it will not become the
 * animal's current stay.
 */
export const findLaterStays = (
    entries: AnimalEntry[] | undefined,
    entryDate: Date | string | null | undefined,
): LaterStays | null => {
    const key = toDayKey(entryDate)
    if (!key || !entries) return null
    const later = entries
        .map((e) => toDayKey(e.entry_date))
        .filter((d): d is string => !!d && d > key)
        .sort()
    if (later.length === 0) return null
    return { next: later[0], latest: later[later.length - 1] }
}
