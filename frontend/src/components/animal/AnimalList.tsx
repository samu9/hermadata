import {
    IconDefinition,
    faCat,
    faDog,
    faHospital,
    faHome,
    faPrint,
    faGear,
} from "@fortawesome/free-solid-svg-icons"
import { FontAwesomeIcon } from "@fortawesome/react-fontawesome"
import { format } from "date-fns"
import { FilterMatchMode } from "primereact/api"
import { Column, ColumnFilterElementTemplateOptions } from "primereact/column"
import {
    DataTable,
    DataTableFilterMeta,
    DataTableFilterMetaData,
    DataTableSortEvent,
    DataTableStateEvent,
    SortOrder,
} from "primereact/datatable"
import { Dropdown } from "primereact/dropdown"
import { InputSwitch } from "primereact/inputswitch"
import { MultiSelect } from "primereact/multiselect"
import { useEffect, useRef, useState } from "react"
import { Sidebar } from "primereact/sidebar"
import { AnimalListPreview, AnimalPhoto } from "./AnimalListPreview"
import { chipLabel } from "../../utils/animalFormatters"
import "./AnimalList.css"
import { useSessionStorage } from "../../hooks/useSessionStorage"
import { Link, useNavigate } from "react-router-dom"
import { useMutation } from "react-query"
import {
    AnimalListReportExtraField,
    AnimalSearchQuery,
    AnimalSearchResult,
} from "../../models/animal.schema"
import {
    useAnimalSearchQuery,
    useEntryTypesQuery,
    useRacesQuery,
    useExitTypesQuery,
    useStructuresQuery,
} from "../../queries"
import CityPicker from "../forms/city/CityPicker"
import { classNames } from "primereact/utils"
import { InputText } from "primereact/inputtext"
import { useEntryTypesMap, useExitTypesMap } from "../../hooks/useMaps"
import UncontrolledRacesDropdown from "../forms/uncontrolled/UncontrolledRacesDropdown"
import { useAuth } from "../../contexts/AuthContext"
import { Permission } from "../../constants"
import { Tooltip } from "primereact/tooltip"
import { Button } from "primereact/button"
import { Dialog } from "primereact/dialog"
import { apiService } from "../../main"
import MobileFilters from "../MobileFilters"
import { useMobileTableScroll } from "../../hooks/useMediaQuery"
import { MOBILE_FULL_BLEED_CARD } from "../layout/fullBleed"

type LazyTableState = {
    first: number
    rows: number
    page?: number | undefined
    sortField?: string
    sortOrder?: number | null
    filters: DataTableFilterMeta
}

const RACE_ICON_MAP: { [key: string]: IconDefinition } = {
    G: faCat,
    C: faDog,
}

const INITIAL_FILTERS: DataTableFilterMeta = {
    race_id: { matchMode: FilterMatchMode.EQUALS, value: null },
    chip_code: { matchMode: FilterMatchMode.EQUALS, value: null },
    name: { matchMode: FilterMatchMode.EQUALS, value: null },
    comune: { matchMode: FilterMatchMode.EQUALS, value: null },
    entry_type: { matchMode: FilterMatchMode.EQUALS, value: null },
    exit_type: { matchMode: FilterMatchMode.EQUALS, value: null },
}

const ENTRY_TYPE_BADGE: Record<string, string> = {
    R: "bg-amber-100 text-amber-800",
    C: "bg-red-100 text-red-800",
    P: "bg-blue-100 text-blue-800",
    Q: "bg-orange-100 text-orange-800",
    T: "bg-yellow-100 text-yellow-800",
    O: "bg-purple-100 text-purple-800",
    N: "bg-primary-100 text-primary-800",
    L: "bg-rose-100 text-rose-800",
}

const EXIT_TYPE_BADGE: Record<string, string> = {
    A: "bg-green-100 text-green-800",
    T: "bg-teal-100 text-teal-800",
    D: "bg-surface-200 text-surface-600",
    R: "bg-orange-100 text-orange-800",
    I: "bg-yellow-100 text-yellow-800",
    C: "bg-blue-100 text-blue-800",
    L: "bg-lime-100 text-lime-800",
}

type SwitchFilterProps = {
    compact?: boolean
    label: string
    checked: boolean
    onChange: (e: { value: boolean }) => void
}

const SwitchFilter = (props: SwitchFilterProps) => {
    if (props.compact) {
        return (
            <button type="button" aria-pressed={props.checked}
                onClick={() => props.onChange({ value: !props.checked })}
                className={classNames("inline-flex items-center gap-1.5 whitespace-nowrap rounded-lg border px-2.5 py-2 text-sm font-medium", props.checked
                    ? "bg-primary-50 text-primary-800 border-primary-200"
                    : "bg-white text-surface-600 border-surface-200 hover:bg-surface-50")}>
                <i className={classNames("pi text-xs", props.checked ? "pi-check" : "pi-plus")} aria-hidden="true" />
                {props.label}
            </button>
        )
    }
    return (
        <div
            className={classNames(
                "animal-switch inline-flex text-sm items-center gap-3 px-4 py-2 rounded-full transition-all border",
                {
                    "bg-primary-50 border-primary-200 text-primary-700":
                        props.checked,
                    "bg-surface-0 border-surface-200 text-surface-600 hover:bg-surface-50":
                        !props.checked,
                },
            )}
        >
            <label
                htmlFor={props.label}
                className="font-medium cursor-pointer select-none"
            >
                {props.label}
            </label>
            <InputSwitch
                inputId={props.label}
                checked={props.checked}
                onChange={props.onChange}
                className="scale-75"
            />
        </div>
    )
}

function AnimalHeader({ value, onChange }: { value: string | null, onChange: (value: string | null) => void }) {
    const { data: races } = useRacesQuery()
    return (
        <span className="inline-flex items-center gap-2">
            Animale
            <select aria-label="Filtra per tipo" value={value ?? ""}
                onChange={event => onChange(event.target.value || null)}
                className="rounded border border-surface-200 bg-white p-1 text-xs font-medium text-surface-700">
                <option value="">Tipo</option>
                {races?.map(race => <option key={race.id} value={race.id}>{race.name}</option>)}
            </select>
        </span>
    )
}

const AnimalList = ({ compact = false }: { compact?: boolean }) => {
    const mobileTableScroll = useMobileTableScroll("60rem")
    const [totalRecords, setTotalRecords] = useState(0)
    const [lazyState, setLazyState] = useSessionStorage<LazyTableState>(
        "animal-list:lazy-state",
        {
            first: 0,
            rows: 10,
            page: 1,
            filters: INITIAL_FILTERS,
        },
    )
    const { can } = useAuth()
    const { data: structures = [] } = useStructuresQuery()
    const canBrowseDeleted = can(Permission.BROWSE_DELETED_ANIMALS)
    const canBrowseNotPresentOnly =
        can(Permission.BROWSE_NOT_PRESENT_ANIMALS) &&
        !can(Permission.BROWSE_PRESENT_ANIMALS)

    const [queryData, setQueryData] = useSessionStorage<AnimalSearchQuery>(
        "animal-list:query-data",
        {
            from_index: lazyState.first,
            to_index: lazyState.first + lazyState.rows,
            present: canBrowseNotPresentOnly ? false : true,
            not_present: canBrowseNotPresentOnly ? true : false,
            cats: true,
            dogs: true,
        },
    )

    const hasActiveFilters = Object.values(lazyState.filters).some(
        (f) => (f as DataTableFilterMetaData).value !== null,
    )

    const resetFilters = () => {
        setLazyState((prev) => ({ ...prev, filters: INITIAL_FILTERS }))
    }

    useEffect(() => {
        if (!structures.length) return
        setQueryData(prev => prev.structure_ids?.length
            ? prev
            : { ...prev, structure_ids: structures.map(s => s.id) })
    }, [structures, setQueryData])

    // Deleted animals are searched regardless of their presence
    const showDeleted = canBrowseDeleted && Boolean(queryData.deleted)
    // Panel filters changed from their defaults (badge of the mobile toggle)
    const panelFiltersCount = [
        !showDeleted &&
            can(Permission.BROWSE_PRESENT_ANIMALS) &&
            can(Permission.BROWSE_NOT_PRESENT_ANIMALS) &&
            !(queryData.present && !queryData.not_present),
        !(queryData.dogs && queryData.cats),
        showDeleted,
        structures.length > 1 &&
            (queryData.structure_ids?.length ?? 0) > 0 &&
            (queryData.structure_ids?.length ?? 0) < structures.length,
    ].filter(Boolean).length
    const searchQuery: AnimalSearchQuery = {
        ...queryData,
        ...(showDeleted
            ? {
                  present: can(Permission.BROWSE_PRESENT_ANIMALS),
                  not_present: can(Permission.BROWSE_NOT_PRESENT_ANIMALS),
              }
            : {}),
        deleted: showDeleted,
        structure_ids:
            queryData.structure_ids && queryData.structure_ids.length > 0
                ? queryData.structure_ids
                : undefined,
    }
    const animalQuery = useAnimalSearchQuery(searchQuery)
    const entryTypesQuery = useEntryTypesQuery()
    const exitTypesQuery = useExitTypesQuery()
    const entryTypesMap = useEntryTypesMap()
    const exitTypesMap = useExitTypesMap()
    const showExit = Boolean(queryData.not_present || showDeleted)
    const tableWidth = 700 + (showExit ? 125 : 0) + (showDeleted ? 100 : 0)
    const container = useRef<HTMLDivElement>(null)
    const [availableWidth, setAvailableWidth] = useState(0)
    // Keep the preview in place when exit/deletion columns appear. Only the
    // table scrolls if those extra fields don't fit beside the 300px panel.
    const docked = availableWidth >= 700 + 300 + 16
    const [selectedId, setSelectedId] = useState<number>()
    const selected = animalQuery.data?.items.find(a => a.id === selectedId)
    const closePreview = () => setSelectedId(undefined)
    useEffect(() => {
        if (!compact || !container.current || typeof ResizeObserver === "undefined") return
        const observer = new ResizeObserver(([entry]) => setAvailableWidth(entry.contentRect.width))
        observer.observe(container.current)
        return () => observer.disconnect()
    }, [compact])
    useEffect(() => {
        if (!compact || !selected) setSelectedId(undefined)
    }, [compact, selected])
    const preview = compact && selected && (
        <AnimalListPreview
            animal={selected}
            structure={structures.find(s => s.id === selected.structure_id)?.name}
            entry={entryTypesMap?.[selected.entry_type] ?? selected.entry_type}
            exit={selected.exit_type ? exitTypesMap?.[selected.exit_type] ?? selected.exit_type : undefined}
        />
    )

    useEffect(() => {
        animalQuery.data && setTotalRecords(animalQuery.data.total)
    }, [animalQuery.data])
    const navigate = useNavigate()

    const [printSettingsVisible, setPrintSettingsVisible] = useState(false)
    const [printExtraFields, setPrintExtraFields] = useSessionStorage<
        AnimalListReportExtraField[]
    >("animal-list:print-extra-fields", ["age", "sterilized"])

    const togglePrintExtraField = (
        field: AnimalListReportExtraField,
        enabled: boolean,
    ) =>
        setPrintExtraFields((fields) =>
            enabled
                ? [...fields.filter((f) => f !== field), field]
                : fields.filter((f) => f !== field),
        )

    const printReport = useMutation({
        mutationFn: (query: AnimalSearchQuery) =>
            apiService.animalSearchReport(query, printExtraFields),
        onSuccess: (result: { url: string; filename: string }) => {
            const link = document.createElement("a")
            link.href = result.url
            link.setAttribute("download", result.filename)
            document.body.appendChild(link)
            link.click()
            link.remove()
        },
    })

    const comuneFilterTemplate = (
        options: ColumnFilterElementTemplateOptions,
    ) => {
        return (
            <div className="flex flex-col gap-2 p-2">
                <CityPicker
                    value={options.value}
                    onChange={(value) => options.filterCallback(value)}
                    fieldClassName="w-full"
                />
            </div>
        )
    }

    const raceFilterTemplate = (
        options: ColumnFilterElementTemplateOptions,
    ) => {
        return (
            <div className="p-2">
                <UncontrolledRacesDropdown
                    value={options.value}
                    onChange={(value) => options.filterCallback(value)}
                    className="w-full"
                />
            </div>
        )
    }
    const selectFilterTemplate = (
        options: { id: string; label: string }[],
        templateOptions: ColumnFilterElementTemplateOptions,
    ) => {
        return (
            <Dropdown
                options={options}
                optionLabel="label"
                optionValue="id"
                value={templateOptions.value}
                onChange={(e) => templateOptions.filterCallback(e.value)}
                className="w-full"
                placeholder="Seleziona..."
            />
        )
    }

    const textFilterTemplate = (
        templateOptions: ColumnFilterElementTemplateOptions,
    ) => (
        <InputText
            value={templateOptions.value || ""}
            type="text"
            onChange={(e) => templateOptions.filterCallback(e.target.value)}
            className="w-full p-inputtext-sm"
            placeholder="Cerca..."
        />
    )
    const onFilter = (event: DataTableStateEvent) => {
        setLazyState(event)
    }
    const onSort = (event: DataTableSortEvent) => {
        setLazyState({ ...lazyState, ...event })
    }
    useEffect(() => {
        setQueryData(prev => ({
            ...prev,
            from_index: lazyState.first,
            to_index: lazyState.first + lazyState.rows,
            sort_field: lazyState.sortField,
            sort_order: lazyState.sortOrder,
            rescue_city_code: (
                lazyState.filters["comune"] as DataTableFilterMetaData
            ).value,
            entry_type: (
                lazyState.filters["entry_type"] as DataTableFilterMetaData
            ).value,
            exit_type: (
                lazyState.filters["exit_type"] as DataTableFilterMetaData
            ).value,
            chip_code: (
                lazyState.filters["chip_code"] as DataTableFilterMetaData
            ).value,
            name: (lazyState.filters["name"] as DataTableFilterMetaData).value,
            race_id: (lazyState.filters["race_id"] as DataTableFilterMetaData)
                .value,
        }))
    }, [lazyState, setQueryData])
    return (
        <div className="w-full space-y-4">
            <div className={classNames("p-4 bg-white rounded-xl shadow-sm border border-surface-200 flex gap-3 flex-wrap items-center", {"animal-compact-filters": compact})}>
                <MobileFilters
                    activeCount={panelFiltersCount}
                    className="order-last w-full flex gap-3 flex-wrap items-center"
                >
                    {!showDeleted &&
                        can(Permission.BROWSE_PRESENT_ANIMALS) &&
                        can(Permission.BROWSE_NOT_PRESENT_ANIMALS) && (
                            <>
                                <SwitchFilter
                                    compact={compact}
                                    label="Presenti"
                                    checked={queryData.present || false}
                                    onChange={(e) => {
                                        // If trying to disable presenti while non_presenti is already disabled,
                                        // enable non_presenti instead
                                        if (!e.value && !queryData.not_present) {
                                            setQueryData({
                                                ...queryData,
                                                present: false,
                                                not_present: true,
                                            })
                                        } else {
                                            setQueryData({
                                                ...queryData,
                                                present: e.value,
                                            })
                                        }
                                    }}
                                />

                                <SwitchFilter
                                    compact={compact}
                                    label="Non presenti"
                                    checked={queryData.not_present || false}
                                    onChange={(e) => {
                                        if (!e.value && !queryData.present) {
                                            setQueryData({
                                                ...queryData,
                                                not_present: false,
                                                present: true,
                                            })
                                        } else {
                                            setQueryData({
                                                ...queryData,
                                                not_present: e.value,
                                            })
                                        }
                                    }}
                                />
                                <div className="hidden lg:block w-px h-8 bg-surface-200 mx-1"></div>
                            </>
                        )}
                    <SwitchFilter
                        compact={compact}
                        label="Cani"
                        checked={queryData.dogs || false}
                        onChange={(e) => {
                            if (!e.value && !queryData.cats) {
                                setQueryData({
                                    ...queryData,
                                    dogs: false,
                                    cats: true,
                                })
                            } else {
                                setQueryData({
                                    ...queryData,
                                    dogs: e.value,
                                })
                            }
                        }}
                    />
                    <SwitchFilter
                        compact={compact}
                        label="Gatti"
                        checked={queryData.cats || false}
                        onChange={(e) => {
                            if (!e.value && !queryData.dogs) {
                                setQueryData({
                                    ...queryData,
                                    cats: false,
                                    dogs: true,
                                })
                            } else {
                                setQueryData({
                                    ...queryData,
                                    cats: e.value,
                                })
                            }
                        }}
                    />
                    {canBrowseDeleted && (
                        <>
                            <div className="hidden lg:block w-px h-8 bg-surface-200 mx-1"></div>
                            <SwitchFilter
                                compact={compact}
                                label="Eliminati"
                                checked={showDeleted}
                                onChange={(e) =>
                                    setQueryData({
                                        ...queryData,
                                        deleted: e.value,
                                    })
                                }
                            />
                        </>
                    )}
                    {hasActiveFilters && (
                        <>
                            <div className="hidden lg:block w-px h-8 bg-surface-200 mx-1" />
                            <button
                                onClick={resetFilters}
                                className="inline-flex items-center gap-1.5 px-3 py-1.5 text-sm font-medium text-surface-500 hover:text-surface-700 hover:bg-surface-100 rounded-lg transition-all"
                            >
                                <i className="pi pi-times text-xs" />
                                Azzera filtri
                            </button>
                        </>
                    )}
                    {structures.length > 1 && (
                        <>
                            <div className="hidden lg:block w-px h-8 bg-surface-200 mx-1"></div>
                            <div className="flex items-center gap-2">
                                <label className={compact ? "sr-only" : "text-sm font-medium text-surface-600 whitespace-nowrap"}>
                                    Struttura:
                                </label>
                                <MultiSelect
                                    aria-label="Struttura"
                                    value={queryData.structure_ids ?? []}
                                    options={structures}
                                    optionLabel="name"
                                    optionValue="id"
                                    onChange={(e) =>
                                        setQueryData((prev) => ({ ...prev, structure_ids: e.value }))
                                    }
                                    placeholder="Tutte le strutture"
                                    maxSelectedLabels={compact ? 1 : 2}
                                    selectedItemsLabel={compact ? "{0} strutture" : "{0} selezionate"}
                                    className={classNames("text-sm border border-surface-200 rounded-lg", compact && "max-w-[10rem]")}
                                    pt={{
                                        root: {
                                            className:
                                                "!border-surface-200 !rounded-lg !text-sm",
                                        },
                                        label: {
                                            className: "!text-sm !py-1.5 !px-3",
                                        },
                                    }}
                                    itemTemplate={(s) => (
                                        <div className="flex items-center gap-2">
                                            <FontAwesomeIcon
                                                icon={
                                                    s.structure_type === "S"
                                                        ? faHospital
                                                        : faHome
                                                }
                                                className={
                                                    s.structure_type === "S"
                                                        ? "text-red-500"
                                                        : "text-green-500"
                                                }
                                            />
                                            <span>{s.name}</span>
                                        </div>
                                    )}
                                />
                            </div>
                        </>
                    )}
                </MobileFilters>
                {compact && (
                    <button type="button" aria-expanded={!!selected}
                        disabled={!animalQuery.data?.items.length}
                        className="rounded-lg border border-surface-300 px-3 py-2 text-sm disabled:opacity-50"
                        onClick={() => setSelectedId(selected ? undefined : animalQuery.data?.items[0]?.id)}>
                        <i className="pi pi-eye mr-2" aria-hidden="true" />
                        Anteprima
                    </button>
                )}
                {!showDeleted && (
                    <div
                        role="group"
                        aria-label="Stampa"
                        className="ml-auto inline-flex items-stretch"
                    >
                        <Button
                            icon={
                                <FontAwesomeIcon
                                    icon={faPrint}
                                    className="mr-2"
                                />
                            }
                            label="Stampa"
                            className="!bg-primary-600 !border-primary-600 hover:!bg-primary-700 !text-white !text-sm !px-4 !py-2 !rounded-lg !rounded-r-none"
                            onClick={() => {
                                // Deleted animals are never part of the report
                                const {
                                    from_index, // eslint-disable-line @typescript-eslint/no-unused-vars
                                    to_index, // eslint-disable-line @typescript-eslint/no-unused-vars
                                    deleted, // eslint-disable-line @typescript-eslint/no-unused-vars
                                    ...filters
                                } = queryData
                                printReport.mutate({
                                    ...filters,
                                    structure_ids:
                                        queryData.structure_ids?.length
                                            ? queryData.structure_ids
                                            : undefined,
                                } as AnimalSearchQuery)
                            }}
                            loading={printReport.isLoading}
                        />
                        <Button
                            icon={<FontAwesomeIcon icon={faGear} />}
                            tooltip="Impostazioni di stampa"
                            tooltipOptions={{ position: "bottom" }}
                            aria-label="Impostazioni di stampa"
                            className="!bg-primary-600 !border-primary-600 !border-l-primary-400 hover:!bg-primary-700 !text-white !text-sm !px-3 !py-2 !rounded-lg !rounded-l-none"
                            onClick={() => setPrintSettingsVisible(true)}
                        />
                    </div>
                )}
            </div>

            <Dialog
                header="Impostazioni di stampa"
                visible={printSettingsVisible}
                onHide={() => setPrintSettingsVisible(false)}
                modal
                resizable={false}
                draggable={false}
            >
                <p className="text-sm text-surface-600 mb-4">
                    Informazioni aggiuntive da includere nella stampa:
                </p>
                <div className="flex flex-wrap gap-3">
                    <SwitchFilter
                        label="Età"
                        checked={printExtraFields.includes("age")}
                        onChange={(e) =>
                            togglePrintExtraField("age", !!e.value)
                        }
                    />
                    <SwitchFilter
                        label="Sterilizzato"
                        checked={printExtraFields.includes("sterilized")}
                        onChange={(e) =>
                            togglePrintExtraField("sterilized", !!e.value)
                        }
                    />
                </div>
            </Dialog>

            <div ref={container} className={compact ? "flex gap-4 items-start min-w-0" : undefined}
                onKeyDown={event => {
                    if (event.key === "Escape" && docked && selected) closePreview()
                }}>
            <div
                className={`bg-white rounded-xl shadow-sm border border-surface-200 overflow-hidden ${compact ? "min-w-0 flex-1 animal-compact" : MOBILE_FULL_BLEED_CARD}`}
            >
                <DataTable
                    className="w-full"
                    {...(compact ? { tableStyle: { minWidth: tableWidth } } : mobileTableScroll)}
                    filters={lazyState.filters}
                    value={animalQuery.data?.items}
                    selectionMode="single"
                    selection={compact ? selected ?? null : undefined}
                    onSelectionChange={(e) => {
                        if (compact) setSelectedId(e.value?.id)
                        else if (e.value) navigate(e.value.id.toString())
                    }}
                    onRowDoubleClick={compact ? e => navigate(String(e.data.id)) : undefined}
                    paginator
                    first={lazyState.first}
                    dataKey={compact ? "id" : "code"}
                    rows={lazyState.rows}
                    rowsPerPageOptions={[5, 10, 25, 50]}
                    onFilter={onFilter}
                    onPage={setLazyState}
                    onSort={onSort}
                    sortField={lazyState.sortField}
                    sortOrder={lazyState.sortOrder as SortOrder}
                    totalRecords={totalRecords}
                    lazy
                    loading={animalQuery.isLoading}
                    emptyMessage="Nessun risultato trovato"
                    rowClassName={(rowData) =>
                        classNames(
                            "cursor-pointer hover:bg-surface-50 transition-colors",
                            {
                                "bg-surface-50 text-surface-500":
                                    rowData.exit_date &&
                                    rowData.exit_date < new Date(),
                            },
                        )
                    }
                    pt={{
                        header: {
                            className:
                                "bg-surface-50 border-b border-surface-200",
                        },
                        thead: { className: "bg-surface-50" },
                    }}
                >
                    <Column
                        hidden={compact}
                        header="Tipo"
                        body={(animal: AnimalSearchResult) => (
                            <div className="flex justify-center">
                                <FontAwesomeIcon
                                    className={classNames("text-lg", {
                                        "text-primary-600": !animal.exit_date,
                                        "text-surface-400": animal.exit_date,
                                    })}
                                    icon={RACE_ICON_MAP[animal.race_id]}
                                />
                            </div>
                        )}
                        filter
                        filterElement={raceFilterTemplate}
                        showFilterMatchModes={false}
                        filterField="race_id"
                        className="w-16 text-center"
                    />
                    <Column
                        field="name"
                        header={compact ? (
                            <AnimalHeader
                                value={(lazyState.filters.race_id as DataTableFilterMetaData).value}
                                onChange={value => setLazyState(prev => ({
                                    ...prev, first: 0, page: 0,
                                    filters: {
                                        ...prev.filters,
                                        race_id: { matchMode: FilterMatchMode.EQUALS, value },
                                    },
                                }))}
                            />
                        ) : "Nome"}
                        filter
                        showFilterMatchModes={false}
                        filterElement={textFilterTemplate}
                        filterField="name"
                        body={(animal: AnimalSearchResult) => compact ? (
                            <div className="flex items-center gap-2.5">
                                <div className="shrink-0"><AnimalPhoto animal={animal} /></div>
                                <div>
                                    <Link to={String(animal.id)} onClick={e => e.stopPropagation()}
                                        className="font-semibold text-surface-900 hover:underline">
                                        {animal.name || animal.code}
                                    </Link>
                                    <span className="ml-1.5 text-xs text-surface-600">
                                        {animal.race_id === "G" ? "Gatto" : "Cane"}
                                    </span>
                                    {animal.name && <span className="block whitespace-nowrap text-xs text-surface-600">{animal.code}</span>}
                                </div>
                            </div>
                        ) : (
                            <span className="font-medium text-surface-900">
                                {animal.name}
                            </span>
                        )}
                    />
                    <Column
                        filter
                        showFilterMatchModes={false}
                        filterElement={textFilterTemplate}
                        filterField="chip_code"
                        field="chip_code"
                        header="Chip"
                        className="font-mono text-sm"
                        body={(animal: AnimalSearchResult) =>
                            compact ? <span className="whitespace-nowrap">{chipLabel(animal)}</span> :
                            animal.without_chip && !animal.chip_code ? (
                                <span className="inline-flex items-center px-2 py-0.5 rounded-full text-xs font-medium bg-red-100 text-red-700">
                                    Senza chip
                                </span>
                            ) : (
                                <span className="font-mono text-sm">
                                    {animal.chip_code}
                                </span>
                            )
                        }
                    />
                    <Column
                        className="max-w-[200px]"
                        filter
                        filterField="comune"
                        showFilterMatchModes={false}
                        filterElement={comuneFilterTemplate}
                        filterMatchMode={FilterMatchMode.EQUALS}
                        header="Provenienza"
                        field="comune"
                        showFilterMenuOptions={false}
                        showFilterOperator={false}
                        showAddButton={false}
                        body={(animal: AnimalSearchResult) =>
                            `${animal.rescue_city} (${animal.rescue_province})`
                        }
                        sortable
                        sortField="entry_city"
                    />
                    {!compact && <Column
                        body={(animal: AnimalSearchResult) =>
                            animal.entry_date &&
                            format(animal.entry_date, "dd/MM/y")
                        }
                        sortable
                        sortField="entry_date"
                        header="Data ingresso"
                    />}
                    <Column
                        sortable={compact}
                        sortField={compact ? "entry_date" : undefined}
                        filter
                        showFilterMatchModes={false}
                        filterElement={(templateOptions) =>
                            selectFilterTemplate(
                                entryTypesQuery.data || [],
                                templateOptions,
                            )
                        }
                        filterField="entry_type"
                        body={(animal: AnimalSearchResult) => compact ? (
                            <>
                                <span className="whitespace-nowrap">{animal.entry_date ? format(animal.entry_date, "dd/MM/yyyy") : "Da completare"}</span>
                                <span className="block text-xs text-surface-600">{entryTypesMap?.[animal.entry_type] ?? animal.entry_type}</span>
                            </>
                        ) : (
                            <span
                                className={`inline-flex items-center px-2.5 py-0.5 rounded-full text-xs font-medium ${ENTRY_TYPE_BADGE[animal.entry_type] ?? "bg-surface-100 text-surface-800"}`}
                            >
                                {entryTypesMap?.[animal.entry_type]}
                            </span>
                        )}
                        header={compact ? "Ingresso" : "Tipo ingresso"}
                    />

                    {showExit && !compact && (
                        <Column
                            body={(animal: AnimalSearchResult) =>
                                animal.exit_date &&
                                format(animal.exit_date, "dd/MM/y")
                            }
                            header="Data uscita"
                        />
                    )}
                    {showExit && (
                        <Column
                            filter
                            showFilterMatchModes={false}
                            filterElement={(templateOptions) =>
                                selectFilterTemplate(
                                    exitTypesQuery.data || [],
                                    templateOptions,
                                )
                            }
                            filterField="exit_type"
                            body={(animal: AnimalSearchResult) => compact ? (
                                <>
                                    <span className="whitespace-nowrap">{animal.exit_date ? format(animal.exit_date, "dd/MM/yyyy") : "—"}</span>
                                    {animal.exit_type && <span className="block text-xs text-surface-600">{exitTypesMap?.[animal.exit_type] ?? animal.exit_type}</span>}
                                </>
                            ) :
                                animal.exit_type && (
                                    <span
                                        className={`inline-flex items-center px-2.5 py-0.5 rounded-full text-xs font-medium ${EXIT_TYPE_BADGE[animal.exit_type] ?? "bg-surface-100 text-surface-800"}`}
                                    >
                                        {exitTypesMap?.[animal.exit_type]}
                                    </span>
                                )
                            }
                            header={compact ? "Uscita" : "Tipo uscita"}
                        />
                    )}
                    {showDeleted && (
                        <Column
                            body={(animal: AnimalSearchResult) =>
                                animal.deleted_at && (
                                    <span className="inline-flex items-center px-2.5 py-0.5 rounded-full text-xs font-medium bg-red-100 text-red-700">
                                        {format(animal.deleted_at, "dd/MM/y")}
                                    </span>
                                )
                            }
                            header="Eliminato il"
                        />
                    )}
                    <Column
                        header="Stato"
                        body={(animal: AnimalSearchResult) => compact ? (
                            <span className={classNames("inline-block whitespace-nowrap rounded-full px-2 py-1 text-xs font-medium",
                                animal.healthcare_stage ? "bg-amber-100 text-amber-900" : "bg-green-100 text-green-800")}>
                                {animal.healthcare_stage ? "Sanitario" : "Rifugio"}
                            </span>
                        ) : (
                            <div className="flex justify-center">
                                <Tooltip target={`.stato-icon-${animal.id}`} />
                                <FontAwesomeIcon
                                    className={`stato-icon-${animal.id} text-lg ${animal.healthcare_stage ? "text-red-500" : "text-green-500"}`}
                                    icon={
                                        animal.healthcare_stage
                                            ? faHospital
                                            : faHome
                                    }
                                    data-pr-tooltip={
                                        animal.healthcare_stage
                                            ? "Sanitario"
                                            : "Rifugio"
                                    }
                                    data-pr-position="top"
                                />
                            </div>
                        )}
                        className="w-16 text-center"
                    />
                </DataTable>
            </div>
            {preview && (docked ? (
                <aside aria-label="Anteprima animale" className="sticky top-3 w-[300px] shrink-0 rounded-xl border border-surface-200 bg-white p-4 shadow-sm">
                    <button aria-label="Chiudi pannello" onClick={closePreview}
                        className="absolute top-5 right-5 w-8 h-8 rounded-full bg-white text-surface-800 shadow">
                        <i className="pi pi-times" aria-hidden="true" />
                    </button>
                    {preview}
                </aside>
            ) : (
                <Sidebar visible position="right" onHide={closePreview}
                    header="Anteprima animale" style={{ width: "min(360px, 100vw)" }}>
                    {preview}
                </Sidebar>
            ))}
            </div>
        </div>
    )
}

export default AnimalList
