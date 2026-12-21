import { useRef } from "react"
import { format, parseISO } from "date-fns"
import { Button } from "primereact/button"
import { confirmDialog } from "primereact/confirmdialog"
import { Tag } from "primereact/tag"
import { apiService } from "../../main"
import {
    HEALTH_CATEGORY_META,
    HealthActivity,
    HealthCategory,
} from "../../models/healthActivity.schema"
import {
    useAttachHealthDocumentsMutation,
    useDetachHealthDocumentMutation,
} from "../../queries"
import { toastService } from "../../services/toast"

/** Shared pieces of the health event rows (animal register, vet profile). */

const formatDate = (value: string) => format(parseISO(value), "dd/MM/yyyy")

const CATEGORY_SEVERITY: Record<HealthCategory, "success" | "info" | null> = {
    VAC: "success",
    VIS: "info",
    ALT: null,
}

export const CategoryTag = ({ category }: { category: HealthCategory }) =>
    <Tag severity={CATEGORY_SEVERITY[category]} icon={HEALTH_CATEGORY_META[category].icon}
        value={HEALTH_CATEGORY_META[category].label} />

export const DocumentsCell = ({ activity, canAttach, canDetach }: {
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

export const ActivityDetails = ({ activity, showVet = true }: {
    activity: HealthActivity
    showVet?: boolean
}) => <div className="flex flex-col gap-1">
    <span className="whitespace-pre-wrap break-words">{activity.description}</span>
    {showVet && activity.vet_name && <span className="text-sm text-surface-500">
        <i className="pi pi-user mr-1 text-xs" />{activity.vet_name}
    </span>}
    {activity.category === "VAC" && (activity.vaccine_batch || activity.next_due_date) &&
        <span className="text-sm text-surface-500">
            {activity.vaccine_batch && <>Lotto {activity.vaccine_batch}</>}
            {activity.vaccine_batch && activity.next_due_date && " · "}
            {activity.next_due_date && <>Richiamo {formatDate(activity.next_due_date)}</>}
        </span>}
</div>
