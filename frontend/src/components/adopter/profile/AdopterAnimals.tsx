import { faArrowRight } from "@fortawesome/free-solid-svg-icons"
import { FontAwesomeIcon } from "@fortawesome/react-fontawesome"
import { ProgressSpinner } from "primereact/progressspinner"
import { SelectButton } from "primereact/selectbutton"
import { Tag } from "primereact/tag"
import { classNames } from "primereact/utils"
import { useState } from "react"
import { Link } from "react-router-dom"
import { useExitTypesMap } from "../../../hooks/useMaps"
import { AdopterAdoption } from "../../../models/adopter.schema"
import { useAdopterAdoptionsQuery } from "../../../queries"
import {
    AdoptionStatusTag,
    EmptyState,
    RaceIcon,
} from "./shared"
import {
    animalLabel,
    formatDate,
    sexLabel,
    useAdopterProfileContext,
} from "./profileUtils"

type Filter = "all" | "active" | "past"

const FILTER_OPTIONS: { label: string; value: Filter }[] = [
    { label: "Tutti", value: "all" },
    { label: "In corso", value: "active" },
    { label: "Conclusi", value: "past" },
]

const TEMPORARY_ADOPTION = "T"

const Detail = ({ label, value }: { label: string; value?: string | null }) =>
    value ? (
        <div className="flex flex-col">
            <span className="text-xs text-surface-500">{label}</span>
            <span className="text-sm text-surface-800">{value}</span>
        </div>
    ) : null

const AdoptionCard = ({ adoption }: { adoption: AdopterAdoption }) => {
    const exitTypesMap = useExitTypesMap()
    const exitTypeLabel =
        exitTypesMap?.[adoption.exit_type ?? ""] ?? adoption.exit_type
    const location = [adoption.location_address, adoption.location_city_name]
        .filter(Boolean)
        .join(", ")
    const subtitle = [adoption.breed_name, sexLabel(adoption.sex)]
        .filter(Boolean)
        .join(" · ")

    return (
        <article
            className={classNames(
                "bg-white rounded-xl shadow-sm border p-4 flex flex-col gap-3",
                adoption.status === "active"
                    ? "border-primary-200"
                    : "border-surface-200",
                { "opacity-70": adoption.status === "cancelled" },
            )}
        >
            <div className="flex items-start gap-3">
                <RaceIcon raceId={adoption.race_id} className="w-12 h-12" />
                <div className="flex-1 min-w-0">
                    <div className="flex flex-wrap items-center gap-2">
                        <h3 className="font-semibold text-surface-900 truncate">
                            {animalLabel(adoption)}
                        </h3>
                        {adoption.animal_deleted && (
                            <Tag severity="danger" value="Eliminato" />
                        )}
                    </div>
                    <div className="font-mono text-xs text-surface-500">
                        {adoption.animal_code}
                        {adoption.chip_code && ` · chip ${adoption.chip_code}`}
                    </div>
                    {subtitle && (
                        <div className="text-xs text-surface-500 mt-0.5">
                            {subtitle}
                        </div>
                    )}
                </div>
                <div className="flex flex-col items-end gap-1">
                    <AdoptionStatusTag status={adoption.status} />
                    {adoption.status === "active" &&
                        adoption.exit_type === TEMPORARY_ADOPTION && (
                            <Tag severity="info" value="Temporanea" />
                        )}
                </div>
            </div>

            <div className="grid grid-cols-2 gap-3">
                <Detail label="Tipo di uscita" value={exitTypeLabel} />
                <Detail
                    label="Data di uscita"
                    value={formatDate(adoption.exit_date)}
                />
                {adoption.status === "returned" && (
                    <Detail
                        label="Rientrato il"
                        value={formatDate(adoption.returned_at)}
                    />
                )}
                {adoption.status === "cancelled" && (
                    <Detail
                        label="Annullata il"
                        value={formatDate(adoption.deleted_at)}
                    />
                )}
                <Detail
                    label="Ingresso in struttura"
                    value={formatDate(adoption.entry_date)}
                />
                <div className="col-span-2">
                    <Detail label="Luogo di detenzione" value={location} />
                </div>
            </div>

            <Link
                to={`/animal/${adoption.animal_id}/overview`}
                className="self-end inline-flex items-center gap-1.5 text-sm font-medium text-primary-700 hover:underline"
            >
                Scheda animale
                <FontAwesomeIcon icon={faArrowRight} className="text-xs" />
            </Link>
        </article>
    )
}

const AdopterAnimals = () => {
    const { profile } = useAdopterProfileContext()
    const adoptionsQuery = useAdopterAdoptionsQuery(profile.id)
    const [filter, setFilter] = useState<Filter>("all")

    if (adoptionsQuery.isLoading) {
        return (
            <div className="flex justify-center py-12">
                <ProgressSpinner />
            </div>
        )
    }

    const adoptions = adoptionsQuery.data ?? []
    if (adoptions.length === 0) {
        return (
            <EmptyState
                icon="pi-heart"
                message="Questo adottante non ha ancora adottato animali"
            />
        )
    }

    const visible = adoptions.filter((a) =>
        filter === "all"
            ? true
            : filter === "active"
              ? a.status === "active"
              : a.status !== "active",
    )

    return (
        <div className="space-y-4">
            <SelectButton
                value={filter}
                options={FILTER_OPTIONS}
                onChange={(e) => e.value && setFilter(e.value)}
                allowEmpty={false}
            />
            {visible.length === 0 ? (
                <EmptyState icon="pi-filter" message="Nessun animale" />
            ) : (
                <div className="grid grid-cols-1 md:grid-cols-2 2xl:grid-cols-3 gap-4">
                    {visible.map((a) => (
                        <AdoptionCard key={a.adoption_id} adoption={a} />
                    ))}
                </div>
            )}
        </div>
    )
}

export default AdopterAnimals
