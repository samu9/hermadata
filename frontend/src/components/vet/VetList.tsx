import {
    faChevronRight,
    faMagnifyingGlass,
    faXmark,
} from "@fortawesome/free-solid-svg-icons"
import { FontAwesomeIcon } from "@fortawesome/react-fontawesome"
import { Column } from "primereact/column"
import {
    DataTable,
    DataTablePageEvent,
    DataTableSortEvent,
    SortOrder,
} from "primereact/datatable"
import { InputText } from "primereact/inputtext"
import { useEffect, useMemo, useRef, useState } from "react"
import { useNavigate } from "react-router-dom"
import { useMobileTableScroll } from "../../hooks/useMediaQuery"
import { useSessionStorage } from "../../hooks/useSessionStorage"
import { VetSearch, VetSearchResult } from "../../models/vet.schema"
import { useVetSearchQuery } from "../../queries"
import { MOBILE_FULL_BLEED_CARD } from "../layout/fullBleed"
import { contactName, vetInitials } from "./profile/vetUtils"

const SEARCH_DEBOUNCE_MS = 300

type ListState = {
    q: string
    first: number
    rows: number
    sortField?: string
    sortOrder?: SortOrder
}

const INITIAL_STATE: ListState = { q: "", first: 0, rows: 10 }

const useDebounced = <T,>(value: T, delay: number): T => {
    const [debounced, setDebounced] = useState(value)
    useEffect(() => {
        const timeout = setTimeout(() => setDebounced(value), delay)
        return () => clearTimeout(timeout)
    }, [value, delay])
    return debounced
}

const VetList = () => {
    const mobileTableScroll = useMobileTableScroll("44rem")
    const navigate = useNavigate()
    const searchInput = useRef<HTMLInputElement>(null)

    const [state, setState] = useSessionStorage<ListState>(
        "vet-list:state:v1",
        INITIAL_STATE,
    )
    const update = (patch: Partial<ListState>) =>
        setState((prev) => ({ ...prev, ...patch }))

    const debouncedQ = useDebounced(state.q, SEARCH_DEBOUNCE_MS)

    const queryData: VetSearch = useMemo(
        () => ({
            from_index: state.first,
            to_index: state.first + state.rows,
            sort_field: state.sortField ?? null,
            sort_order: state.sortOrder ?? null,
            q: debouncedQ.trim() || null,
        }),
        [state.first, state.rows, state.sortField, state.sortOrder, debouncedQ],
    )

    const vetQuery = useVetSearchQuery(queryData)
    const total = vetQuery.data?.total ?? 0
    const hasSearch = Boolean(state.q.trim())

    useEffect(() => {
        searchInput.current?.focus()
    }, [])

    const openVet = (vet: VetSearchResult) => navigate(vet.id.toString())

    const onSearchKeyDown = (e: React.KeyboardEvent<HTMLInputElement>) => {
        // Enter opens the vet when the search leaves a single match
        const items = vetQuery.data?.items
        if (e.key === "Enter" && items?.length === 1 && total === 1) {
            openVet(items[0])
        }
        if (e.key === "Escape") update({ q: "", first: 0 })
    }

    const onPage = (e: DataTablePageEvent) =>
        update({ first: e.first, rows: e.rows })

    const onSort = (e: DataTableSortEvent) =>
        update({
            sortField: e.sortField,
            sortOrder: e.sortOrder ?? undefined,
            first: 0,
        })

    const vetBody = (vet: VetSearchResult) => (
        <div className="flex items-center gap-3">
            <div className="flex-shrink-0 w-9 h-9 rounded-full bg-primary-100 text-primary-700 flex items-center justify-center text-sm font-semibold">
                {vetInitials(vet.business_name)}
            </div>
            <div className="min-w-0">
                <div className="font-semibold text-surface-900 truncate">
                    {vet.business_name}
                </div>
                <div className="font-mono text-xs text-surface-500">
                    {vet.fiscal_code}
                </div>
            </div>
        </div>
    )

    const dash = <span className="text-surface-400">-</span>

    const cityBody = (vet: VetSearchResult) =>
        vet.city ? (
            <span>
                {vet.city}
                {vet.province && (
                    <span className="text-surface-500"> ({vet.province})</span>
                )}
            </span>
        ) : (
            dash
        )

    return (
        <div className="w-full space-y-4">
            <div className="p-4 bg-white rounded-xl shadow-sm border border-surface-200">
                <div className="relative">
                    <FontAwesomeIcon
                        icon={faMagnifyingGlass}
                        className="absolute left-3 top-1/2 -translate-y-1/2 text-surface-400 pointer-events-none"
                    />
                    <InputText
                        ref={searchInput}
                        value={state.q}
                        onChange={(e) =>
                            update({ q: e.target.value, first: 0 })
                        }
                        onKeyDown={onSearchKeyDown}
                        placeholder="Cerca per ragione sociale, referente, partita IVA, telefono o comune"
                        aria-label="Cerca veterinari"
                        className="w-full !pl-9 !pr-9"
                    />
                    {state.q && (
                        <button
                            type="button"
                            onClick={() => update({ q: "", first: 0 })}
                            aria-label="Cancella ricerca"
                            className="absolute right-3 top-1/2 -translate-y-1/2 text-surface-400 hover:text-surface-700"
                        >
                            <FontAwesomeIcon icon={faXmark} />
                        </button>
                    )}
                </div>
            </div>

            <div
                className={`bg-white rounded-xl shadow-sm border border-surface-200 overflow-hidden ${MOBILE_FULL_BLEED_CARD}`}
            >
                <div className="px-4 py-2.5 border-b border-surface-200 bg-surface-50 text-sm text-surface-600">
                    {vetQuery.isLoading
                        ? "Ricerca in corso..."
                        : total === 1
                          ? "1 veterinario"
                          : `${total} veterinari`}
                </div>
                <DataTable
                    className="w-full"
                    {...mobileTableScroll}
                    value={vetQuery.data?.items}
                    dataKey="id"
                    lazy
                    paginator
                    first={state.first}
                    rows={state.rows}
                    totalRecords={total}
                    rowsPerPageOptions={[10, 25, 50]}
                    onPage={onPage}
                    onSort={onSort}
                    sortField={state.sortField}
                    sortOrder={state.sortOrder}
                    removableSort
                    loading={vetQuery.isFetching}
                    onRowClick={(e) => openVet(e.data as VetSearchResult)}
                    emptyMessage={
                        hasSearch
                            ? "Nessun veterinario corrisponde alla ricerca"
                            : "Nessun veterinario registrato"
                    }
                    rowClassName={() =>
                        "cursor-pointer hover:bg-surface-50 transition-colors"
                    }
                    pt={{ thead: { className: "bg-surface-50" } }}
                >
                    <Column
                        header="Veterinario"
                        field="business_name"
                        sortable
                        body={vetBody}
                    />
                    <Column
                        header="Referente"
                        field="surname"
                        sortable
                        body={(v: VetSearchResult) => contactName(v) ?? dash}
                    />
                    <Column
                        header="Telefono"
                        field="phone"
                        sortable
                        body={(v: VetSearchResult) => v.phone || dash}
                    />
                    <Column
                        header="Comune"
                        field="city"
                        sortable
                        body={cityBody}
                    />
                    <Column
                        header="Documenti"
                        field="documents_count"
                        sortable
                        body={(v: VetSearchResult) =>
                            v.documents_count || dash
                        }
                    />
                    <Column
                        style={{ width: "3rem" }}
                        body={() => (
                            <FontAwesomeIcon
                                icon={faChevronRight}
                                className="text-surface-400"
                            />
                        )}
                    />
                </DataTable>
            </div>
        </div>
    )
}

export default VetList
