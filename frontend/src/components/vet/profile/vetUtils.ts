import { useOutletContext } from "react-router-dom"
import { Vet, VetProfile } from "../../../models/vet.schema"

/** Up to two initials of the business name, ignoring short words. */
export const vetInitials = (businessName: string) =>
    businessName
        .split(/\s+/)
        .filter((w) => w.length > 2)
        .slice(0, 2)
        .map((w) => w.charAt(0).toUpperCase())
        .join("") || businessName.charAt(0).toUpperCase()

/** "Cognome Nome" of the contact person, when known. */
export const contactName = (vet: Pick<Vet, "name" | "surname">) =>
    [vet.surname, vet.name].filter(Boolean).join(" ") || null

const euro = new Intl.NumberFormat("it-IT", {
    style: "currency",
    currency: "EUR",
})

export const formatEuro = (value?: number | null) =>
    value === null || value === undefined ? null : euro.format(value)

export type VetProfileContext = { profile: VetProfile }

export const useVetProfileContext = () =>
    useOutletContext<VetProfileContext>()
