import { ReactNode } from "react"
import { Link } from "react-router-dom"
import { vetDocumentKindLabel } from "../../../models/vet.schema"
import { useVetDocumentsQuery } from "../../../queries"
import {
    formatDate,
    formatDateTime,
} from "../../adopter/profile/profileUtils"
import { EmptyState, SectionCard } from "../../adopter/profile/shared"
import { formatEuro, useVetProfileContext } from "./vetUtils"

const Field = ({
    label,
    children,
    mono,
}: {
    label: string
    children: ReactNode
    mono?: boolean
}) => (
    <div className="flex flex-col gap-0.5">
        <dt className="text-xs font-medium text-surface-500">{label}</dt>
        <dd
            className={
                mono
                    ? "font-mono text-sm text-surface-900"
                    : "text-sm text-surface-900 whitespace-pre-line"
            }
        >
            {children || <span className="text-surface-400">-</span>}
        </dd>
    </div>
)

const RECENT_DOCUMENTS = 5

const VetOverview = () => {
    const { profile } = useVetProfileContext()
    const documentsQuery = useVetDocumentsQuery(profile.id)
    const recent = (documentsQuery.data ?? []).slice(0, RECENT_DOCUMENTS)
    const city = profile.city_name
        ? `${profile.city_name}${profile.province ? ` (${profile.province})` : ""}`
        : null

    return (
        <div className="grid grid-cols-1 xl:grid-cols-3 gap-4">
            <div className="xl:col-span-2 grid grid-cols-1 md:grid-cols-2 gap-4 content-start">
                <SectionCard title="Dati fiscali">
                    <dl className="grid grid-cols-1 gap-4">
                        <Field label="Ragione sociale">
                            {profile.business_name}
                        </Field>
                        <Field label="Partita IVA / Codice fiscale" mono>
                            {profile.fiscal_code}
                        </Field>
                    </dl>
                </SectionCard>

                <SectionCard title="Referente">
                    <dl className="grid grid-cols-2 gap-4">
                        <Field label="Cognome">{profile.surname}</Field>
                        <Field label="Nome">{profile.name}</Field>
                    </dl>
                </SectionCard>

                <SectionCard title="Contatti e sede">
                    <dl className="grid grid-cols-1 gap-4">
                        <Field label="Telefono">
                            {profile.phone && (
                                <a
                                    href={`tel:${profile.phone.replace(/\s/g, "")}`}
                                    className="text-primary-700 hover:underline"
                                >
                                    {profile.phone}
                                </a>
                            )}
                        </Field>
                        <Field label="Email">
                            {profile.email && (
                                <a
                                    href={`mailto:${profile.email}`}
                                    className="text-primary-700 hover:underline"
                                >
                                    {profile.email}
                                </a>
                            )}
                        </Field>
                        <Field label="Indirizzo">{profile.address}</Field>
                        <Field label="Comune">{city}</Field>
                    </dl>
                </SectionCard>

                <SectionCard title="Registrazione">
                    <dl className="grid grid-cols-1 gap-4">
                        <Field label="Registrato il">
                            {formatDateTime(profile.created_at)}
                        </Field>
                        <Field label="Ultima modifica">
                            {formatDateTime(profile.updated_at)}
                        </Field>
                    </dl>
                </SectionCard>

                <div className="md:col-span-2">
                    <SectionCard title="Note">
                        <dl>
                            <Field label="">{profile.notes}</Field>
                        </dl>
                    </SectionCard>
                </div>
            </div>

            <SectionCard
                title="Ultimi documenti"
                action={
                    profile.documents_count > 0 && (
                        <Link
                            to="docs"
                            className="text-sm font-medium text-primary-700 hover:underline"
                        >
                            Tutti i documenti
                        </Link>
                    )
                }
            >
                {recent.length === 0 ? (
                    <EmptyState
                        icon="pi-file"
                        message={
                            documentsQuery.isLoading
                                ? "Caricamento..."
                                : "Nessun documento"
                        }
                    />
                ) : (
                    <ul className="flex flex-col divide-y divide-surface-100">
                        {recent.map((doc) => (
                            <li
                                key={doc.id}
                                className="flex items-center justify-between gap-3 py-2"
                            >
                                <div className="min-w-0">
                                    <div className="font-medium text-surface-900 truncate">
                                        {doc.causal ||
                                            doc.description ||
                                            vetDocumentKindLabel(doc.kind)}
                                    </div>
                                    <div className="text-xs text-surface-500">
                                        {vetDocumentKindLabel(doc.kind)} del{" "}
                                        {formatDate(doc.document_date)}
                                    </div>
                                </div>
                                {doc.kind === "F" && (
                                    <span className="text-sm font-semibold text-surface-900 whitespace-nowrap">
                                        {formatEuro(doc.amount)}
                                    </span>
                                )}
                            </li>
                        ))}
                    </ul>
                )}
            </SectionCard>
        </div>
    )
}

export default VetOverview
