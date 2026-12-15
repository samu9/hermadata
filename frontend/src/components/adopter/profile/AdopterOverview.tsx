import { differenceInYears } from "date-fns"
import { ReactNode } from "react"
import { Link } from "react-router-dom"
import { useExitTypesMap } from "../../../hooks/useMaps"
import { useAdopterAdoptionsQuery } from "../../../queries"
import {
    AdoptionStatusTag,
    EmptyState,
    RaceIcon,
    SectionCard,
} from "./shared"
import {
    animalLabel,
    formatDate,
    formatDateTime,
    idDocumentTypeLabel,
    parseDate,
    useAdopterProfileContext,
} from "./profileUtils"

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
                    : "text-sm text-surface-900"
            }
        >
            {children || <span className="text-surface-400">-</span>}
        </dd>
    </div>
)

const cityWithProvince = (name?: string | null, province?: string | null) =>
    name ? `${name}${province ? ` (${province})` : ""}` : null

const AdopterOverview = () => {
    const { profile } = useAdopterProfileContext()
    const adoptionsQuery = useAdopterAdoptionsQuery(profile.id)
    const exitTypesMap = useExitTypesMap()

    const activeAdoptions = (adoptionsQuery.data ?? []).filter(
        (a) => a.status === "active",
    )
    const age = profile.birth_date
        ? differenceInYears(new Date(), parseDate(profile.birth_date))
        : null

    return (
        <div className="grid grid-cols-1 xl:grid-cols-3 gap-4">
            <div className="xl:col-span-2 grid grid-cols-1 md:grid-cols-2 gap-4 content-start">
                <SectionCard title="Dati anagrafici">
                    <dl className="grid grid-cols-2 gap-4">
                        <Field label="Cognome">{profile.surname}</Field>
                        <Field label="Nome">{profile.name}</Field>
                        <Field label="Data di nascita">
                            {profile.birth_date &&
                                `${formatDate(profile.birth_date)}${
                                    age !== null ? ` (${age} anni)` : ""
                                }`}
                        </Field>
                        <Field label="Luogo di nascita">
                            {cityWithProvince(
                                profile.birth_city_name,
                                profile.birth_province,
                            )}
                        </Field>
                        <div className="col-span-2">
                            <Field label="Codice fiscale" mono>
                                {profile.fiscal_code}
                            </Field>
                        </div>
                    </dl>
                </SectionCard>

                <SectionCard title="Residenza e contatti">
                    <dl className="grid grid-cols-1 gap-4">
                        <Field label="Comune di residenza">
                            {cityWithProvince(
                                profile.residence_city_name,
                                profile.residence_province,
                            )}
                        </Field>
                        <Field label="Telefono">
                            <a
                                href={`tel:${profile.phone.replace(/\s/g, "")}`}
                                className="text-primary-700 hover:underline"
                            >
                                {profile.phone}
                            </a>
                        </Field>
                    </dl>
                </SectionCard>

                <SectionCard title="Documento d'identità">
                    <dl className="grid grid-cols-2 gap-4">
                        <Field label="Tipo">
                            {idDocumentTypeLabel(profile.document_type)}
                        </Field>
                        <Field label="Numero" mono>
                            {profile.document_number}
                        </Field>
                        <Field label="Data di rilascio">
                            {formatDate(profile.document_release_date)}
                        </Field>
                        <Field label="Rilasciato da">
                            {profile.document_issuer}
                        </Field>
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
            </div>

            <SectionCard
                title="Animali in adozione"
                action={
                    profile.adoptions_count > 0 && (
                        <Link
                            to="animals"
                            className="text-sm font-medium text-primary-700 hover:underline"
                        >
                            Storico completo
                        </Link>
                    )
                }
            >
                {activeAdoptions.length === 0 ? (
                    <EmptyState
                        icon="pi-heart"
                        message={
                            adoptionsQuery.isLoading
                                ? "Caricamento..."
                                : "Nessuna adozione in corso"
                        }
                    />
                ) : (
                    <ul className="flex flex-col gap-2">
                        {activeAdoptions.map((a) => (
                            <li key={a.adoption_id}>
                                <Link
                                    to={`/animal/${a.animal_id}/overview`}
                                    className="flex items-center gap-3 p-2 -mx-2 rounded-lg hover:bg-surface-50"
                                >
                                    <RaceIcon raceId={a.race_id} />
                                    <div className="flex-1 min-w-0">
                                        <div className="font-medium text-surface-900 truncate">
                                            {animalLabel(a)}
                                        </div>
                                        <div className="text-xs text-surface-500">
                                            {exitTypesMap?.[a.exit_type ?? ""] ??
                                                a.exit_type}
                                            {a.exit_date &&
                                                ` dal ${formatDate(a.exit_date)}`}
                                        </div>
                                    </div>
                                    <AdoptionStatusTag status={a.status} />
                                </Link>
                            </li>
                        ))}
                    </ul>
                )}
            </SectionCard>
        </div>
    )
}

export default AdopterOverview
