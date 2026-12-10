import {
    faChevronRight,
    faMagnifyingGlass,
    faSliders,
    faXmark,
} from "@fortawesome/free-solid-svg-icons"
import { FontAwesomeIcon } from "@fortawesome/react-fontawesome"
import { format } from "date-fns"
import { Checkbox } from "primereact/checkbox"
import { Column } from "primereact/column"
import {
    DataTable,
    DataTablePageEvent,
    DataTableSortEvent,
    SortOrder,
} from "primereact/datatable"
import { InputText } from "primereact/inputtext"
import { Tag } from "primereact/tag"
import { classNames } from "primereact/utils"
import { useEffect, useMemo, useRef, useState } from "react"
import { useNavigate } from "react-router-dom"
import { useMobileTableScroll } from "../../hooks/useMediaQuery"
import { useSessionStorage } from "../../hooks/useSessionStorage"
import {
    AdopterSearch,
    AdopterSearchResult,
} from "../../models/adopter.schema"
import { useAdopterSearchQuery } from "../../queries"
import { MOBILE_FULL_BLEED_CARD } from "../layout/fullBleed"

const SEARCH_DEBOUNCE_MS = 300

type AdvancedFilters = {
    name: string
    surname: string
    fiscal_code: string
    phone: string
    city: string
}

const ADVANCED_FILTER_FIELDS: { key: keyof AdvancedFilters; label: string }[] =
    [
        { key: "surname", label: "Cognome" },
        { key: "name", label: "Nome" },
        { key: "fiscal_code", label: "Codice fiscale" },
        { key: "phone", label: "Telefono" },
        { key: "city", label: "Comune di residenza" },
    ]

type ListState = {
    q: string
    withActiveAdoptions: boolean
    showAdvanced: boolean
    filters: AdvancedFilters
    first: number
    rows: number
    sortField?: string
    sortOrder?: SortOrder
}

const EMPTY_FILTERS: AdvancedFilters = {
    name: "",
    surname: "",
    fiscal_code: "",
    phone: "",
    city: "",
}

const INITIAL_STATE: ListState = {
    q: "",
    withActiveAdoptions: false,
    showAdvanced: false,
    filters: EMPTY_FILTERS,
    first: 0,
    rows: 10,
}

const useDebounced = <T,>(value: T, delay: number): T => {
    const [debounced, setDebounced] = useState(value)
    useEffect(() => {
        const timeout = setTimeout(() => setDebounced(value), delay)
        return () => clearTimeout(timeout)
    }, [value, delay])
    return debounced
}

const blankToNull = (value: string) => value.trim() || null

const formatDate = (value?: string | null) =>
    value ? format(new Date(value), "dd/MM/yyyy") : "-"

const AdoptionsBadge = ({ adopter }: { adopter: AdopterSearchResult }) => {
    if (!adopter.adoptions_count) {
        return <span className="text-sm text-surface-400">Nessuna</span>
    }
    return (
        <div className="flex flex-wrap items-center gap-1.5">
            {adopter.active_adoptions_count > 0 && (
                <Tag
                    severity="success"
                    value={`${adopter.active_adoptions_count} ${
                        adopter.active_adoptions_count === 1 ? "attiva" : "attive"
                    }`}
                />
            )}
            <span className="text-sm text-surface-500">
                {adopter.adoptions_count} in totale
            </span>
        </div>
    )
}

const AdopterList = () => {
    const mobileTableScroll = useMobileTableScroll("48rem")
    const navigate = useNavigate()
    const searchInput = useRef<HTMLInputElement>(null)

    const [state, setState] = useSessionStorage<ListState>(
        "adopter-list:state:v2",
        INITIAL_STATE,
    )
    const update = (patch: Partial<ListState>) =>
        setState((prev) => ({ ...prev, ...patch }))
    // Any filter change restarts from the first page
    const updateFilter = (patch: Partial<ListState>) =>
        update({ ...patch, first: 0 })

    const debouncedQ = useDebounced(state.q, SEARCH_DEBOUNCE_MS)
    const debouncedFilters = useDebounced(state.filters, SEARCH_DEBOUNCE_MS)

    const queryData: AdopterSearch = useMemo(
        () => ({
            from_index: state.first,
            to_index: state.first + state.rows,
            sort_field: state.sortField ?? null,
            sort_order: state.sortOrder ?? null,
            q: blankToNull(debouncedQ),
            with_active_adoptions: state.withActiveAdoptions || null,
            name: blankToNull(debouncedFilters.name),
            surname: blankToNull(debouncedFilters.surname),
            fiscal_code: blankToNull(debouncedFilters.fiscal_code),
            phone: blankToNull(debouncedFilters.phone),
            city: blankToNull(debouncedFilters.city),
        }),
        [
            state.first,
            state.rows,
            state.sortField,
            state.sortOrder,
            state.withActiveAdoptions,
            debouncedQ,
            debouncedFilters,
        ],
    )

    const adopterQuery = useAdopterSearchQuery(queryData)
    const total = adopterQuery.data?.total ?? 0

    const activeAdvancedCount = Object.values(state.filters).filter((v) =>
        v.trim(),
    ).length
    const hasActiveFilters =
        Boolean(state.q.trim()) ||
        state.withActiveAdoptions ||
        activeAdvancedCount > 0

    useEffect(() => {
        searchInput.current?.focus()
    }, [])

    const resetFilters = () =>
        update({
            q: "",
            withActiveAdoptions: false,
            filters: EMPTY_FILTERS,
            first: 0,
        })

    const openAdopter = (adopter: AdopterSearchResult) =>
        navigate(adopter.id.toString())

    const onSearchKeyDown = (e: React.KeyboardEvent<HTMLInputElement>) => {
        // Enter opens the adopter when the search leaves a single match
        const items = adopterQuery.data?.items
        if (e.key === "Enter" && items?.length === 1 && total === 1) {
            openAdopter(items[0])
        }
        if (e.key === "Escape") updateFilter({ q: "" })
    }

    const onPage = (e: DataTablePageEvent) =>
        update({ first: e.first, rows: e.rows })

    const onSort = (e: DataTableSortEvent) =>
        update({
            sortField: e.sortField,
            sortOrder: e.sortOrder ?? undefined,
            first: 0,
        })

    const adopterBody = (adopter: AdopterSearchResult) => (
        <div className="flex items-center gap-3">
            <div className="flex-shrink-0 w-9 h-9 rounded-full bg-primary-100 text-primary-700 flex items-center justify-center text-sm font-semibold">
                {adopter.surname.charAt(0)}
                {adopter.name.charAt(0)}
            </div>
            <div className="min-w-0">
                <div className="font-semibold text-surface-900 truncate">
                    {adopter.surname} {adopter.name}
                </div>
                <div className="font-mono text-xs text-surface-500">
                    {adopter.fiscal_code}
                </div>
            </div>
        </div>
    )

    const cityBody = (adopter: AdopterSearchResult) =>
        adopter.city ? (
            <span>
                {adopter.city}
                {adopter.province && (
                    <span className="text-surface-500">
                        {" "}
                        ({adopter.province})
                    </span>
                )}
            </span>
        ) : (
            <span className="text-surface-400">-</span>
        )

    return (
        <div className="w-full space-y-4">
            <div className="p-4 bg-white rounded-xl shadow-sm border border-surface-200 space-y-3">
                <div className="flex flex-col lg:flex-row lg:items-center gap-3">
                    <div className="relative flex-1">
                        <FontAwesomeIcon
                            icon={faMagnifyingGlass}
                            className="absolute left-3 top-1/2 -translate-y-1/2 text-surface-400 pointer-events-none"
                        />
                        <InputText
                            ref={searchInput}
                            value={state.q}
                            onChange={(e) => updateFilter({ q: e.target.value })}
                            onKeyDown={onSearchKeyDown}
                            placeholder="Cerca per nome, cognome, codice fiscale, telefono o comune"
                            aria-label="Cerca adottanti"
                            className="w-full !pl-9 !pr-9"
                        />
                        {state.q && (
                            <button
                                type="button"
                                onClick={() => updateFilter({ q: "" })}
                                aria-label="Cancella ricerca"
                                className="absolute right-3 top-1/2 -translate-y-1/2 text-surface-400 hover:text-surface-700"
                            >
                                <FontAwesomeIcon icon={faXmark} />
                            </button>
                        )}
                    </div>
                    <div className="flex flex-wrap items-center gap-3">
                        <label className="inline-flex items-center gap-2 text-sm text-surface-700 cursor-pointer select-none">
                            <Checkbox
                                inputId="with-active-adoptions"
                                checked={state.withActiveAdoptions}
                                onChange={(e) =>
                                    updateFilter({
                                        withActiveAdoptions: !!e.checked,
                                    })
                                }
                            />
                            Solo con adozioni attive
                        </label>
                        <button
                            type="button"
                            onClick={() =>
                                update({ showAdvanced: !state.showAdvanced })
                            }
                            aria-expanded={state.showAdvanced}
                            className={classNames(
                                "inline-flex items-center gap-1.5 px-3 py-1.5 text-sm font-medium rounded-lg transition-all",
                                state.showAdvanced || activeAdvancedCount
                                    ? "text-primary-700 bg-primary-50 hover:bg-primary-100"
                                    : "text-surface-600 hover:text-surface-800 hover:bg-surface-100",
                            )}
                        >
                            <FontAwesomeIcon icon={faSliders} />
                            Filtri avanzati
                            {activeAdvancedCount > 0 && (
                                <span className="ml-1 px-1.5 rounded-full bg-primary-600 text-white text-xs">
                                    {activeAdvancedCount}
                                </span>
                            )}
                        </button>
                        {hasActiveFilters && (
                            <button
                                type="button"
                                onClick={resetFilters}
                                className="inline-flex items-center gap-1.5 px-3 py-1.5 text-sm font-medium text-surface-500 hover:text-surface-700 hover:bg-surface-100 rounded-lg transition-all"
                            >
                                <i className="pi pi-times text-xs" />
                                Azzera filtri
                            </button>
                        )}
                    </div>
                </div>

                {state.showAdvanced && (
                    <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-5 gap-3 pt-3 border-t border-surface-100">
                        {ADVANCED_FILTER_FIELDS.map(({ key, label }) => (
                            <div key={key} className="flex flex-col gap-1">
                                <label
                                    htmlFor={`adopter-filter-${key}`}
                                    className="text-xs font-medium text-surface-600"
                                >
                                    {label}
                                </label>
                                <InputText
                                    id={`adopter-filter-${key}`}
                                    value={state.filters[key]}
                                    onChange={(e) =>
                                        updateFilter({
                                            filters: {
                                                ...state.filters,
                                                [key]: e.target.value,
                                            },
                                        })
                                    }
                                    placeholder="Inizia con..."
                                    className="p-inputtext-sm w-full"
                                />
                            </div>
                        ))}
                    </div>
                )}
            </div>

            <div
                className={`bg-white rounded-xl shadow-sm border border-surface-200 overflow-hidden ${MOBILE_FULL_BLEED_CARD}`}
            >
                <div className="px-4 py-2.5 border-b border-surface-200 bg-surface-50 text-sm text-surface-600">
                    {adopterQuery.isLoading
                        ? "Ricerca in corso..."
                        : total === 1
                          ? "1 adottante"
                          : `${total} adottanti`}
                </div>
                <DataTable
                    className="w-full"
                    {...mobileTableScroll}
                    value={adopterQuery.data?.items}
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
                    loading={adopterQuery.isFetching}
                    onRowClick={(e) =>
                        openAdopter(e.data as AdopterSearchResult)
                    }
                    emptyMessage={
                        hasActiveFilters
                            ? "Nessun adottante corrisponde alla ricerca"
                            : "Nessun adottante registrato"
                    }
                    rowClassName={() =>
                        "cursor-pointer hover:bg-surface-50 transition-colors"
                    }
                    pt={{ thead: { className: "bg-surface-50" } }}
                >
                    <Column
                        header="Adottante"
                        field="surname"
                        sortable
                        body={adopterBody}
                    />
                    <Column header="Telefono" field="phone" sortable />
                    <Column
                        header="Comune"
                        field="city"
                        sortable
                        body={cityBody}
                    />
                    <Column
                        header="Adozioni"
                        field="adoptions_count"
                        sortable
                        body={(a: AdopterSearchResult) => (
                            <AdoptionsBadge adopter={a} />
                        )}
                    />
                    <Column
                        header="Registrato il"
                        field="created_at"
                        sortable
                        body={(a: AdopterSearchResult) =>
                            formatDate(a.created_at)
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

export default AdopterList
