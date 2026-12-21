import {
    faFileImage,
    faFileLines,
    faFilePdf,
    faTrash,
    faUpload,
} from "@fortawesome/free-solid-svg-icons"
import { FontAwesomeIcon } from "@fortawesome/react-fontawesome"
import { Button } from "primereact/button"
import { Column } from "primereact/column"
import { ConfirmDialog, confirmDialog } from "primereact/confirmdialog"
import { DataTable } from "primereact/datatable"
import { Dialog } from "primereact/dialog"
import { Dropdown } from "primereact/dropdown"
import { SelectButton } from "primereact/selectbutton"
import { Tag } from "primereact/tag"
import { useMemo, useState } from "react"
import { useMutation, useQueryClient } from "react-query"
import { Permission } from "../../../constants"
import { useAuth } from "../../../contexts/AuthContext"
import { useMobileTableScroll } from "../../../hooks/useMediaQuery"
import { apiService } from "../../../main"
import {
    VetDocument,
    VetDocumentKind,
    vetDocumentKindLabel,
} from "../../../models/vet.schema"
import { useVetDocumentsQuery } from "../../../queries"
import { toastService } from "../../../services/toast"
import { formatDate } from "../../adopter/profile/profileUtils"
import VetDocumentUploadForm from "./VetDocumentUploadForm"
import { formatEuro, useVetProfileContext } from "./vetUtils"

type KindFilter = "all" | VetDocumentKind

const KIND_FILTER_OPTIONS: { value: KindFilter; label: string }[] = [
    { value: "all", label: "Tutti" },
    { value: "F", label: "Fatture" },
    { value: "A", label: "Altro" },
]

const fileIcon = (mimetype: string) =>
    mimetype === "application/pdf"
        ? { icon: faFilePdf, className: "text-red-500" }
        : mimetype.startsWith("image/")
          ? { icon: faFileImage, className: "text-sky-500" }
          : { icon: faFileLines, className: "text-surface-500" }

const VetDocs = () => {
    const { profile } = useVetProfileContext()
    const { can } = useAuth()
    const canUpload = can(Permission.UPLOAD_VET_DOCUMENT)
    const canOpen = can(Permission.DOWNLOAD_DOCUMENT)
    const documentsQuery = useVetDocumentsQuery(profile.id)
    const mobileTableScroll = useMobileTableScroll("44rem")
    const queryClient = useQueryClient()

    const [showUpload, setShowUpload] = useState(false)
    const [kindFilter, setKindFilter] = useState<KindFilter>("all")
    const [year, setYear] = useState<number | null>(null)

    const documents = useMemo(
        () => documentsQuery.data ?? [],
        [documentsQuery.data],
    )
    const years = useMemo(
        () =>
            Array.from(
                new Set(
                    documents.map((d) => Number(d.document_date.slice(0, 4))),
                ),
            ).sort((a, b) => b - a),
        [documents],
    )
    const filtered = documents.filter(
        (d) =>
            (kindFilter === "all" || d.kind === kindFilter) &&
            (year === null || d.document_date.startsWith(`${year}-`)),
    )
    const invoices = filtered.filter((d) => d.kind === "F")
    const invoicesTotal = invoices.reduce((sum, d) => sum + (d.amount ?? 0), 0)

    const deleteMutation = useMutation({
        mutationFn: (doc: VetDocument) =>
            apiService.deleteVetDocument(profile.id, doc.id),
        onSuccess: () => {
            queryClient.invalidateQueries({
                queryKey: ["vet-documents", profile.id],
            })
            queryClient.invalidateQueries({
                queryKey: ["vet-profile", profile.id],
            })
            queryClient.invalidateQueries({ queryKey: ["vet-search"] })
            toastService.showSuccess("Documento eliminato")
        },
    })

    const confirmDelete = (doc: VetDocument) =>
        confirmDialog({
            header: "Elimina documento",
            message: `Eliminare ${vetDocumentKindLabel(doc.kind).toLowerCase()} del ${formatDate(doc.document_date)}?`,
            icon: "pi pi-exclamation-triangle",
            acceptLabel: "Elimina",
            rejectLabel: "Annulla",
            acceptClassName: "p-button-danger",
            accept: () => deleteMutation.mutate(doc),
        })

    const detailsBody = (doc: VetDocument) => {
        const { icon, className } = fileIcon(doc.mimetype)
        const title =
            doc.kind === "F" ? doc.causal : doc.description || doc.filename
        return (
            <div className="flex items-center gap-3 py-1 min-w-0">
                <FontAwesomeIcon icon={icon} className={`text-xl ${className}`} />
                <div className="flex flex-col gap-0.5 min-w-0">
                    <span className="font-medium text-surface-900 truncate">
                        {title}
                    </span>
                    {doc.kind === "F" && doc.description && (
                        <span className="text-sm text-surface-600 truncate">
                            {doc.description}
                        </span>
                    )}
                    <span className="text-xs text-surface-400 truncate">
                        {doc.filename}
                    </span>
                </div>
            </div>
        )
    }

    const actionsBody = (doc: VetDocument) => (
        <Button
            type="button"
            icon={<FontAwesomeIcon icon={faTrash} />}
            text
            rounded
            severity="danger"
            aria-label="Elimina documento"
            onClick={(e) => {
                e.stopPropagation()
                confirmDelete(doc)
            }}
        />
    )

    return (
        <div className="space-y-4">
            <div className="flex flex-col md:flex-row md:items-center gap-3">
                <SelectButton
                    value={kindFilter}
                    onChange={(e) => e.value && setKindFilter(e.value)}
                    options={KIND_FILTER_OPTIONS}
                    optionLabel="label"
                    optionValue="value"
                    allowEmpty={false}
                />
                <Dropdown
                    value={year}
                    onChange={(e) => setYear(e.value ?? null)}
                    options={years.map((y) => ({ label: `${y}`, value: y }))}
                    placeholder="Tutti gli anni"
                    showClear
                    className="w-44"
                    aria-label="Filtra per anno"
                />
                <div className="flex-1" />
                {canUpload && (
                    <Button
                        className="!bg-primary-600 !border-primary-600 hover:!bg-primary-700 gap-2"
                        size="small"
                        onClick={() => setShowUpload(true)}
                    >
                        <FontAwesomeIcon icon={faUpload} />
                        Carica documento
                    </Button>
                )}
            </div>

            <div className="bg-white rounded-xl shadow-sm border border-surface-200 overflow-hidden">
                <div className="flex flex-wrap items-center justify-between gap-2 px-4 py-2.5 border-b border-surface-200 bg-surface-50 text-sm text-surface-600">
                    <span>
                        {filtered.length === 1
                            ? "1 documento"
                            : `${filtered.length} documenti`}
                        {canOpen && " · clicca un documento per aprirlo"}
                    </span>
                    {invoices.length > 0 && (
                        <span>
                            Totale fatture:{" "}
                            <span className="font-semibold text-surface-900">
                                {formatEuro(invoicesTotal)}
                            </span>
                        </span>
                    )}
                </div>
                <DataTable
                    value={filtered}
                    loading={documentsQuery.isLoading}
                    dataKey="id"
                    emptyMessage={
                        documents.length
                            ? "Nessun documento corrisponde ai filtri"
                            : "Nessun documento caricato"
                    }
                    onRowClick={
                        canOpen
                            ? (e) =>
                                  apiService.openDocument(
                                      (e.data as VetDocument).document_id,
                                  )
                            : undefined
                    }
                    rowClassName={() =>
                        canOpen
                            ? "cursor-pointer hover:bg-surface-50 transition-colors"
                            : ""
                    }
                    {...mobileTableScroll}
                >
                    <Column
                        header="Data"
                        body={(d: VetDocument) => formatDate(d.document_date)}
                        style={{ width: "8rem" }}
                    />
                    <Column
                        header="Tipo"
                        body={(d: VetDocument) => (
                            <Tag
                                value={vetDocumentKindLabel(d.kind)}
                                severity={d.kind === "F" ? "info" : undefined}
                                className={
                                    d.kind === "F"
                                        ? undefined
                                        : "!bg-surface-200 !text-surface-700"
                                }
                            />
                        )}
                        style={{ width: "7rem" }}
                    />
                    <Column header="Causale / descrizione" body={detailsBody} />
                    <Column
                        header="Importo"
                        body={(d: VetDocument) =>
                            d.kind === "F" ? (
                                <span className="font-semibold whitespace-nowrap">
                                    {formatEuro(d.amount)}
                                </span>
                            ) : (
                                <span className="text-surface-400">-</span>
                            )
                        }
                        style={{ width: "9rem" }}
                        bodyClassName="text-right"
                        headerClassName="[&>div]:justify-end"
                    />
                    {canUpload && (
                        <Column body={actionsBody} style={{ width: "4rem" }} />
                    )}
                </DataTable>
            </div>

            <Dialog
                header="Carica documento"
                visible={showUpload}
                onHide={() => setShowUpload(false)}
                draggable={false}
                dismissableMask
            >
                {showUpload && (
                    <VetDocumentUploadForm
                        vetId={profile.id}
                        onSaved={() => setShowUpload(false)}
                    />
                )}
            </Dialog>
            <ConfirmDialog />
        </div>
    )
}

export default VetDocs
