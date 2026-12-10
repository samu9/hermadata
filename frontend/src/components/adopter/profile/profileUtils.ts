import { format } from "date-fns"
import { useOutletContext } from "react-router-dom"
import { ID_DOCUMENT_TYPE_OPTIONS } from "../../../constants"
import { AdopterAdoption, AdopterProfile } from "../../../models/adopter.schema"

/** Parses an ISO date or datetime; plain dates are read as local dates. */
export const parseDate = (value: string) =>
    /^\d{4}-\d{2}-\d{2}$/.test(value)
        ? new Date(value + "T00:00:00")
        : new Date(value)

export const formatDate = (value?: string | null) =>
    value ? format(parseDate(value), "dd/MM/yyyy") : null

export const formatDateTime = (value?: string | null) =>
    value ? format(parseDate(value), "dd/MM/yyyy HH:mm") : null

export const idDocumentTypeLabel = (code?: string | null) =>
    ID_DOCUMENT_TYPE_OPTIONS.find((o) => o.id === code)?.name ?? code ?? null

export const sexLabel = (sex?: number | null) =>
    sex === 0 ? "Maschio" : sex === 1 ? "Femmina" : null

export const animalLabel = (a: Pick<AdopterAdoption, "animal_name">) =>
    a.animal_name || "Senza nome"

export type AdopterProfileContext = { profile: AdopterProfile }

export const useAdopterProfileContext = () =>
    useOutletContext<AdopterProfileContext>()
