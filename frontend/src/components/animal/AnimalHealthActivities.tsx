import { useRef, useState } from "react"
import { format, parseISO } from "date-fns"
import { AutoComplete } from "primereact/autocomplete"
import { Button } from "primereact/button"
import { Column } from "primereact/column"
import { confirmDialog } from "primereact/confirmdialog"
import { DataTable } from "primereact/datatable"
import { Dialog } from "primereact/dialog"
import { InputText } from "primereact/inputtext"
import { InputTextarea } from "primereact/inputtextarea"
import { SelectButton } from "primereact/selectbutton"
import { Tag } from "primereact/tag"
import { Permission } from "../../constants"
import { useAuth } from "../../contexts/AuthContext"
import { apiService } from "../../main"
import {
    HEALTH_CATEGORIES,
    HEALTH_CATEGORY_META,
    HealthActivity,
    HealthActivityFilters,
    HealthActivityForm,
    healthActivityWriteSchema,
    HealthCategory,
    HealthVetOption,
    VET_CATEGORIES,
} from "../../models/healthActivity.schema"
import {
    useAttachHealthDocumentsMutation,
    useDeleteHealthActivityMutation,
    useDetachHealthDocumentMutation,
    useHealthActivitiesQuery,
    useSaveHealthActivityMutation,
} from "../../queries"
import { toastService } from "../../services/toast"

const formatDate = (value: string) => format(parseISO(value), "dd/MM/yyyy")

const CATEGORY_TABS: { label: string; value: HealthCategory | "ALL" }[] = [
    { label: "Tutti", value: "ALL" },
    ...HEALTH_CATEGORIES.map((c) => ({ label: HEALTH_CATEGORY_META[c].plural, value: c })),
]

const CATEGORY_SEVERITY: Record<HealthCategory, "success" | "info" | null> = {
    VAC: "success",
    VIS: "info",
    ALT: null,
}

const emptyForm = (category: HealthCategory): HealthActivityForm => ({
    category,
    activity_date: format(new Date(), "yyyy-MM-dd"),
    description: "",
    vet_id: null,
    vaccine_batch: "",
    next_due_date: "",
})

/** Picks a vet from the vets registry, searching by name. */
const VetPicker = ({ value, onChange }: {
    value: HealthVetOption | null
    onChange: (vet: HealthVetOption | null) => void
}) => {
    const [suggestions, setSuggestions] = useState<HealthVetOption[]>([])
    const [text, setText] = useState<string | HealthVetOption | null>(value)
    return <AutoComplete inputId="health-activity-vet" value={text} field="label" dropdown forceSelection
        placeholder="Cerca un veterinario" suggestions={suggestions}
        completeMethod={async (event) => {
            try {
                setSuggestions(await apiService.getHealthVetOptions(event.query))
            } catch {
                setSuggestions([])
            }
        }}
        onChange={(event) => {
            setText(event.value)
            if (event.value === null || event.value === "") onChange(null)
            else if (typeof event.value === "object") onChange(event.value)
        }} />
}

const DocumentsCell = ({ activity, canAttach, canDetach }: {
    activity: HealthActivity
    canAttach: boolean
    canDetach: boolean
}) => {
    const inputRef = useRef<HTMLInputElement>(null)
    const attach = useAttachHealthDocumentsMutation(activity.animal_id)
    const detach = useDetachHealthDocumentMutation(activity.animal_id)
    return <div className="flex flex-col gap-1">
        {activity.documents.map((doc) => <div key={doc.id} className="flex items-center gap-1">
            <Button link className="p-0 text-left text-sm break-all" icon="pi pi-file" label={doc.filename}
                onClick={() => apiService.openHealthDocument(activity.animal_id, activity.id, doc.id)} />
            {canDetach && <Button icon="pi pi-times" text rounded size="small" severity="danger"
                aria-label={`Rimuovi ${doc.filename}`} disabled={detach.isLoading}
                onClick={() => confirmDialog({
                    header: "Rimuovi documento",
                    message: `Vuoi rimuovere ${doc.filename} da questo evento?`,
                    acceptLabel: "Rimuovi", rejectLabel: "Annulla",
                    acceptClassName: "p-button-danger",
                    accept: () => detach.mutate({ activityId: activity.id, linkId: doc.id }),
                })} />}
        </div>)}
        {canAttach && <>
            <input ref={inputRef} type="file" multiple className="hidden"
                aria-label={`Allega documenti all'evento del ${formatDate(activity.activity_date)}`}
                onChange={async (event) => {
                    const files = Array.from(event.target.files || [])
                    event.target.value = ""
                    if (!files.length) return
                    try {
                        await attach.mutateAsync({ activityId: activity.id, files })
                        toastService.showSuccess("Documenti allegati")
                    } catch { /* HTTP errors are toasted by the API interceptor. */ }
                }} />
            <Button icon="pi pi-paperclip" label="Allega" text size="small" className="self-start"
                loading={attach.isLoading} onClick={() => inputRef.current?.click()} />
        </>}
    </div>
}

const ActivityDetails = ({ activity }: { activity: HealthActivity }) => <div className="flex flex-col gap-1">
    <span className="whitespace-pre-wrap break-words">{activity.description}</span>
    {activity.vet_name && <span className="text-sm text-surface-500">
        <i className="pi pi-user mr-1 text-xs" />{activity.vet_name}
    </span>}
    {activity.category === "VAC" && (activity.vaccine_batch || activity.next_due_date) &&
        <span className="text-sm text-surface-500">
            {activity.vaccine_batch && <>Lotto {activity.vaccine_batch}</>}
            {activity.vaccine_batch && activity.next_due_date && " · "}
            {activity.next_due_date && <>Richiamo {formatDate(activity.next_due_date)}</>}
        </span>}
</div>

const AnimalHealthActivities = ({ animalId }: { animalId: number }) => {
    const { can } = useAuth()
    const canBrowse = can(Permission.BROWSE_HEALTH_ACTIVITY)
    const canCreate = can(Permission.CREATE_HEALTH_ACTIVITY)
    const canEdit = can(Permission.EDIT_HEALTH_ACTIVITY)
    const canDelete = can(Permission.DELETE_HEALTH_ACTIVITY)
    const [tab, setTab] = useState<HealthCategory | "ALL">("ALL")
    const [filters, setFilters] = useState<HealthActivityFilters>({})
    const [search, setSearch] = useState<HealthActivityFilters>({})
    const [first, setFirst] = useState(0)
    const [editing, setEditing] = useState<HealthActivity | null>(null)
    const [showForm, setShowForm] = useState(false)
    const [form, setForm] = useState<HealthActivityForm>(emptyForm("VAC"))
    const [vet, setVet] = useState<HealthVetOption | null>(null)
    const [files, setFiles] = useState<File[]>([])
    const [formError, setFormError] = useState("")
    const [printing, setPrinting] = useState(false)
    const invalidRange = !!(filters.from_date && filters.to_date
        && filters.from_date > filters.to_date)
    const query = useHealthActivitiesQuery(animalId, {
        ...search, category: tab === "ALL" ? undefined : [tab],
    }, canBrowse)
    const save = useSaveHealthActivityMutation(animalId)
    const remove = useDeleteHealthActivityMutation(animalId)
    const attach = useAttachHealthDocumentsMutation(animalId)

    if (!canBrowse) return null

    const saving = save.isLoading || attach.isLoading
    const meta = HEALTH_CATEGORY_META[form.category]

    const openForm = (activity: HealthActivity | null) => {
        setEditing(activity)
        setForm(activity ? {
            category: activity.category,
            activity_date: activity.activity_date,
            description: activity.description,
            vet_id: activity.vet_id ?? null,
            vaccine_batch: activity.vaccine_batch ?? "",
            next_due_date: activity.next_due_date ?? "",
        } : emptyForm(tab === "ALL" ? "VAC" : tab))
        setVet(activity?.vet_id ? { id: activity.vet_id, label: activity.vet_name || "" } : null)
        setFiles([])
        setFormError("")
        setShowForm(true)
    }

    const handleDelete = (activity: HealthActivity) => confirmDialog({
        header: "Elimina evento sanitario",
        message: "Vuoi eliminare questo evento sanitario?",
        icon: "pi pi-exclamation-triangle",
        acceptLabel: "Elimina", rejectLabel: "Annulla",
        acceptClassName: "p-button-danger",
        accept: async () => {
            try {
                await remove.mutateAsync(activity.id)
                setFirst(0)
                toastService.showSuccess("Evento sanitario eliminato")
            } catch { /* HTTP errors are toasted by the API interceptor. */ }
        },
    })

    const downloadBooklet = async () => {
        setPrinting(true)
        try {
            const { url, filename } = await apiService.healthBooklet(animalId)
            const link = document.createElement("a")
            link.href = url
            link.download = filename
            document.body.appendChild(link)
            link.click()
            link.remove()
        } catch { /* HTTP errors are toasted by the API interceptor. */ } finally {
            setPrinting(false)
        }
    }

    const hasFilters = !!(search.description || search.from_date || search.to_date || tab !== "ALL")
    return <section className="flex flex-col gap-4" aria-labelledby="health-register-title">
        <div className="flex items-center justify-between gap-2">
            <h2 id="health-register-title" className="text-lg font-semibold">Registro sanitario</h2>
            <div className="flex gap-2">
                <Button label="Libretto sanitario" icon="pi pi-file-pdf" outlined loading={printing}
                    onClick={downloadBooklet} />
                {canCreate && <Button label="Nuovo evento" icon="pi pi-plus" onClick={() => openForm(null)} />}
            </div>
        </div>
        <SelectButton aria-label="Categoria" value={tab} options={CATEGORY_TABS} allowEmpty={false}
            onChange={(event) => { setTab(event.value); setFirst(0) }} />
        <form className="flex flex-wrap items-end gap-3" onSubmit={(event) => {
            event.preventDefault()
            if (!invalidRange) {
                setSearch({ ...filters, description: filters.description?.trim() || undefined })
                setFirst(0)
            }
        }}>
            <div className="flex flex-col gap-1 flex-1">
                <label htmlFor="health-description-filter">Descrizione</label>
                <InputText id="health-description-filter" value={filters.description || ""}
                    placeholder="Cerca nella descrizione"
                    onChange={(event) => setFilters({ ...filters, description: event.target.value })} />
            </div>
            <div className="flex flex-col gap-1">
                <label htmlFor="health-from">Dal</label>
                <InputText id="health-from" type="date" value={filters.from_date || ""}
                    onChange={(event) => setFilters({ ...filters, from_date: event.target.value || undefined })} />
            </div>
            <div className="flex flex-col gap-1">
                <label htmlFor="health-to">Al</label>
                <InputText id="health-to" type="date" value={filters.to_date || ""}
                    onChange={(event) => setFilters({ ...filters, to_date: event.target.value || undefined })} />
            </div>
            <Button type="submit" label="Cerca" icon="pi pi-search" disabled={invalidRange} />
            <Button type="button" label="Reimposta" outlined onClick={() => {
                setFilters({}); setSearch({}); setTab("ALL"); setFirst(0)
            }} />
            {invalidRange && <p role="alert" className="text-red-600 w-full">La data iniziale deve precedere o coincidere con la data finale.</p>}
        </form>
        {query.isError ? <div role="alert" className="flex items-center gap-3">
            <span>Impossibile caricare il registro sanitario.</span>
            <Button label="Riprova" outlined onClick={() => query.refetch()} />
        </div> : <DataTable value={query.data || []} dataKey="id" loading={query.isLoading || query.isFetching}
            paginator rows={10} first={first} onPage={(event) => setFirst(event.first)}
            emptyMessage={hasFilters ? "Nessun evento corrisponde ai filtri" : "Nessun evento sanitario registrato"}>
            <Column field="activity_date" header="Data" style={{ width: "8rem" }}
                body={(activity: HealthActivity) => formatDate(activity.activity_date)} />
            <Column field="category" header="Tipo" style={{ width: "11rem" }}
                body={(activity: HealthActivity) => <Tag severity={CATEGORY_SEVERITY[activity.category]}
                    icon={HEALTH_CATEGORY_META[activity.category].icon}
                    value={HEALTH_CATEGORY_META[activity.category].label} />} />
            <Column field="description" header="Dettagli"
                body={(activity: HealthActivity) => <ActivityDetails activity={activity} />} />
            <Column header="Documenti" style={{ width: "16rem" }}
                body={(activity: HealthActivity) => <DocumentsCell activity={activity}
                    canAttach={canCreate || canEdit} canDetach={canEdit} />} />
            {(canEdit || canDelete) && <Column header="Azioni" style={{ width: "7rem" }}
                body={(activity: HealthActivity) => <div className="flex gap-1">
                    {canEdit && <Button icon="pi pi-pencil" text aria-label="Modifica evento" onClick={() => openForm(activity)} />}
                    {canDelete && <Button icon="pi pi-trash" text severity="danger" aria-label="Elimina evento"
                        disabled={remove.isLoading} onClick={() => handleDelete(activity)} />}
                </div>} />}
        </DataTable>}
        <Dialog header={editing ? "Modifica evento sanitario" : "Nuovo evento sanitario"}
            visible={showForm} onHide={() => { if (!saving) setShowForm(false) }}
            style={{ width: "40rem" }} modal closable={!saving}>
            <form className="flex flex-col gap-4" onSubmit={async (event) => {
                event.preventDefault()
                const result = healthActivityWriteSchema.safeParse({ ...form, vet_id: vet?.id ?? null })
                if (!result.success) {
                    setFormError(result.error.issues[0].message)
                    return
                }
                setFormError("")
                try {
                    const saved = await save.mutateAsync({ id: editing?.id, data: result.data })
                    // A retry after a failed upload updates the event
                    // instead of creating it twice
                    setEditing(saved)
                    if (files.length) {
                        await attach.mutateAsync({ activityId: saved.id, files })
                        setFiles([])
                    }
                    setShowForm(false)
                    setFirst(0)
                    toastService.showSuccess(editing ? "Evento sanitario aggiornato" : "Evento sanitario aggiunto")
                } catch { /* Keep the form open so the user can retry. */ }
            }}>
                <div className="flex flex-col gap-1">
                    <span id="health-activity-category">Tipo</span>
                    <SelectButton aria-labelledby="health-activity-category" value={form.category} allowEmpty={false}
                        options={HEALTH_CATEGORIES.map((c) => ({ label: HEALTH_CATEGORY_META[c].label, value: c }))}
                        onChange={(event) => setForm({ ...form, category: event.value })} />
                </div>
                <div className="flex flex-col gap-1">
                    <label htmlFor="health-activity-date">Data</label>
                    <InputText id="health-activity-date" type="date" required value={form.activity_date}
                        onChange={(event) => setForm({ ...form, activity_date: event.target.value })} />
                </div>
                {VET_CATEGORIES.includes(form.category) && <div className="flex flex-col gap-1">
                    <label htmlFor="health-activity-vet">Veterinario</label>
                    <VetPicker key={`${editing?.id ?? "new"}`} value={vet} onChange={setVet} />
                </div>}
                <div className="flex flex-col gap-1">
                    <label htmlFor="health-activity-description">{meta.descriptionLabel}</label>
                    {form.category === "VAC"
                        ? <InputText id="health-activity-description" required value={form.description}
                            placeholder="Es. Polivalente, Antirabbica"
                            onChange={(event) => setForm({ ...form, description: event.target.value })} />
                        : <InputTextarea id="health-activity-description" required rows={5} value={form.description}
                            onChange={(event) => setForm({ ...form, description: event.target.value })} />}
                </div>
                {form.category === "VAC" && <div className="grid grid-cols-2 gap-4">
                    <div className="flex flex-col gap-1">
                        <label htmlFor="health-activity-batch">Lotto</label>
                        <InputText id="health-activity-batch" value={form.vaccine_batch || ""} maxLength={50}
                            onChange={(event) => setForm({ ...form, vaccine_batch: event.target.value })} />
                    </div>
                    <div className="flex flex-col gap-1">
                        <label htmlFor="health-activity-next-due">Richiamo</label>
                        <InputText id="health-activity-next-due" type="date" value={form.next_due_date || ""}
                            onChange={(event) => setForm({ ...form, next_due_date: event.target.value })} />
                    </div>
                </div>}
                <div className="flex flex-col gap-1">
                    <label htmlFor="health-activity-files">Allega documenti</label>
                    <input id="health-activity-files" type="file" multiple
                        onChange={(event) => {
                            const chosen = Array.from(event.target.files || [])
                            event.target.value = ""
                            setFiles([...files, ...chosen])
                        }} />
                    {files.map((file, index) => <div key={`${file.name}-${index}`} className="flex items-center gap-2 text-sm">
                        <i className="pi pi-file" />{file.name}
                        <Button type="button" icon="pi pi-times" text rounded size="small"
                            aria-label={`Togli ${file.name}`}
                            onClick={() => setFiles(files.filter((_, i) => i !== index))} />
                    </div>)}
                </div>
                {formError && <p role="alert" className="text-red-600">{formError}</p>}
                <div className="flex justify-end gap-2">
                    <Button type="button" label="Annulla" outlined disabled={saving} onClick={() => setShowForm(false)} />
                    <Button type="submit" label="Salva" loading={saving} />
                </div>
            </form>
        </Dialog>
    </section>
}

export default AnimalHealthActivities
