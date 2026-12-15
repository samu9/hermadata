import { describe, expect, it } from "vitest"
import { AnimalEntry } from "../../models/animal.schema"
import { findLaterStays, formatDayKey, toDayKey } from "../../utils/pastStay"

const entry = (id: number, entry_date: string | null): AnimalEntry =>
    ({
        id,
        entry_date: entry_date && `${entry_date}T00:00:00.000`,
        entry_type: "R",
    }) as AnimalEntry

const entries = [
    entry(1, "2026-11-11"),
    entry(2, "2024-11-12"),
    entry(3, null),
]

describe("toDayKey", () => {
    it("normalizes dates and strings", () => {
        expect(toDayKey(new Date(2024, 6, 30))).toBe("2024-07-30")
        expect(toDayKey("2024-07-30T00:00:00.000")).toBe("2024-07-30")
        expect(toDayKey(null)).toBeNull()
        expect(toDayKey(new Date("invalid"))).toBeNull()
    })
})

describe("findLaterStays", () => {
    it("returns null when the date is after every stay", () => {
        expect(findLaterStays(entries, new Date(2026, 11, 1))).toBeNull()
    })

    it("returns null without a date or entries", () => {
        expect(findLaterStays(entries, null)).toBeNull()
        expect(findLaterStays(undefined, "2024-01-01")).toBeNull()
    })

    it("finds the next and the latest stay of a past date", () => {
        expect(findLaterStays(entries, new Date(2024, 6, 30))).toEqual({
            next: "2024-11-12",
            latest: "2026-11-11",
        })
    })

    it("ignores the stay with the same date", () => {
        expect(findLaterStays(entries, "2026-11-11")).toBeNull()
    })
})

describe("formatDayKey", () => {
    it("formats as dd/MM/yyyy", () => {
        expect(formatDayKey("2024-07-30")).toBe("30/07/2024")
    })
})
