import { format, parseISO } from "date-fns"
import { Button } from "primereact/button"
import { Column } from "primereact/column"
import { DataTable } from "primereact/datatable"
import { SelectButton } from "primereact/selectbutton"
import { useState } from "react"
import { Link } from "react-router-dom"
import { Permission } from "../../../constants"
import { useAuth } from "../../../contexts/AuthContext"
import { useMobileTableScroll } from "../../../hooks/useMediaQuery"
import {
    HEALTH_CATEGORY_META,
    HealthCategory,
    VET_CATEGORIES,
    VetHealthActivity,
} from "../../../models/healthActivity.schema"
import { useVetHealthActivitiesQuery } from "../../../queries"
import {
    ActivityDetails,
    CategoryTag,
    DocumentsCell,
} from "../../animal/HealthActivityParts"
import { useVetProfileContext } from "./vetUtils"

type CategoryFilter = "ALL" | HealthCategory

// Only vaccines and visits are linked to a vet
const FILTER_OPTIONS: { value: CategoryFilter; label: string }[] = [
    { value: "ALL", label: "Tutti" },
    ...VET_CATEGORIES.map((c) => ({
        value: c,
        label: HEALTH_CATEGORY_META[c].plural,
    })),
]

/** Health events (vaccines, visits) of every animal the vet treated. */
const VetHealthEvents = () => {
    const { profile } = useVetProfileContext()
    const { can } = useAuth()
    const canBrowse = can(Permission.BROWSE_HEALTH_ACTIVITY)
    const [filter, setFilter] = useState<CategoryFilter>("ALL")
    const mobileTableScroll = useMobileTableScroll("44rem")
    const query = useVetHealthActivitiesQuery(
        profile.id,
        filter === "ALL" ? undefined : [filter],
        canBrowse,
    )

    if (!canBrowse) return null

    const events = query.data ?? []
    const animalCount = new Set(events.map((e) => e.animal_id)).size

    return (
        <section
            className="bg-white rounded-xl shadow-sm border border-surface-200 p-5 flex flex-col gap-4"
            aria-labelledby="vet-health-title"
        >
            <div className="flex flex-wrap items-center justify-between gap-3">
                <div>
                    <h2 id="vet-health-title" className="text-lg font-semibold">
                        Eventi sanitari
                    </h2>
                    {query.isSuccess && (
                        <p className="text-sm text-surface-500">
                            {events.length}{" "}
                            {events.length === 1 ? "evento" : "eventi"} su{" "}
                            {animalCount}{" "}
                            {animalCount === 1 ? "animale" : "animali"}
                        </p>
                    )}
                </div>
                <SelectButton
                    aria-label="Categoria"
                    value={filter}
                    options={FILTER_OPTIONS}
                    allowEmpty={false}
                    onChange={(e) => setFilter(e.value)}
                />
            </div>
            {query.isError ? (
                <div role="alert" className="flex items-center gap-3">
                    <span>Impossibile caricare gli eventi sanitari.</span>
                    <Button
                        label="Riprova"
                        outlined
                        onClick={() => query.refetch()}
                    />
                </div>
            ) : (
                <DataTable
                    value={events}
                    dataKey="id"
                    loading={query.isLoading || query.isFetching}
                    paginator
                    rows={10}
                    {...mobileTableScroll}
                    emptyMessage="Nessun evento sanitario registrato con questo veterinario"
                >
                    <Column
                        field="activity_date"
                        header="Data"
                        style={{ width: "8rem" }}
                        body={(e: VetHealthActivity) =>
                            format(parseISO(e.activity_date), "dd/MM/yyyy")
                        }
                    />
                    <Column
                        header="Animale"
                        body={(e: VetHealthActivity) => (
                            <Link
                                to={`/animal/${e.animal_id}/health`}
                                className="flex flex-col hover:text-primary-700"
                            >
                                <span className="font-medium">
                                    {e.animal_name || "Senza nome"}
                                </span>
                                <span className="text-xs text-surface-500 font-mono">
                                    {e.animal_code}
                                </span>
                            </Link>
                        )}
                    />
                    <Column
                        field="category"
                        header="Tipo"
                        style={{ width: "11rem" }}
                        body={(e: VetHealthActivity) => (
                            <CategoryTag category={e.category} />
                        )}
                    />
                    <Column
                        header="Dettagli"
                        body={(e: VetHealthActivity) => (
                            <ActivityDetails activity={e} showVet={false} />
                        )}
                    />
                    <Column
                        header="Documenti"
                        style={{ width: "14rem" }}
                        body={(e: VetHealthActivity) => (
                            <DocumentsCell
                                activity={e}
                                canAttach={false}
                                canDetach={false}
                            />
                        )}
                    />
                </DataTable>
            )}
        </section>
    )
}

export default VetHealthEvents
