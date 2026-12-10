import { faFilePdf } from "@fortawesome/free-solid-svg-icons"
import { FontAwesomeIcon } from "@fortawesome/react-fontawesome"
import { Column } from "primereact/column"
import { DataTable } from "primereact/datatable"
import { Tag } from "primereact/tag"
import { Link } from "react-router-dom"
import { useMobileTableScroll } from "../../../hooks/useMediaQuery"
import { apiService } from "../../../main"
import { AdopterDocument } from "../../../models/adopter.schema"
import { useAdopterDocumentsQuery } from "../../../queries"
import {
    formatDate,
    useAdopterProfileContext,
} from "./profileUtils"

const AdopterDocs = () => {
    const { profile } = useAdopterProfileContext()
    const documentsQuery = useAdopterDocumentsQuery(profile.id)
    const mobileTableScroll = useMobileTableScroll("36rem")

    const documentBody = (doc: AdopterDocument) => {
        const kind = doc.document_kind_name || doc.document_kind_code
        return (
            <div className="flex items-center gap-3 py-1">
                <FontAwesomeIcon
                    icon={faFilePdf}
                    className="text-xl text-red-500"
                />
                <div className="flex flex-col gap-0.5">
                    <div className="flex items-center gap-2">
                        <span className="font-medium text-surface-900">
                            {kind}
                        </span>
                        {doc.dirty && (
                            <Tag
                                severity="warning"
                                value="Da rigenerare"
                                icon="pi pi-exclamation-triangle"
                            />
                        )}
                    </div>
                    {doc.title && doc.title !== kind && (
                        <span className="text-sm text-surface-600">
                            {doc.title}
                        </span>
                    )}
                </div>
            </div>
        )
    }

    const animalBody = (doc: AdopterDocument) => (
        <Link
            to={`/animal/${doc.animal_id}/docs`}
            onClick={(e) => e.stopPropagation()}
            className="flex flex-col hover:text-primary-700"
            title="Documenti dell'animale"
        >
            <span className="text-sm font-medium">
                {doc.animal_name || "Senza nome"}
            </span>
            <span className="font-mono text-xs text-surface-500">
                {doc.animal_code}
            </span>
        </Link>
    )

    return (
        <div className="bg-white rounded-xl shadow-sm border border-surface-200 overflow-hidden">
            <div className="px-4 py-2.5 border-b border-surface-200 bg-surface-50 text-sm text-surface-600">
                Documenti di adozione, affido e variazione legati alle
                adozioni di questo adottante. Clicca un documento per aprirlo.
            </div>
            <DataTable
                value={documentsQuery.data ?? []}
                loading={documentsQuery.isLoading}
                dataKey="document_id"
                emptyMessage="Nessun documento"
                onRowClick={(e) =>
                    apiService.openDocument(
                        (e.data as AdopterDocument).document_id,
                    )
                }
                rowClassName={() =>
                    "cursor-pointer hover:bg-surface-50 transition-colors"
                }
                {...mobileTableScroll}
            >
                <Column header="Documento" body={documentBody} />
                <Column header="Animale" body={animalBody} />
                <Column
                    header="Data"
                    body={(doc: AdopterDocument) => formatDate(doc.created_at)}
                    style={{ width: "8rem" }}
                />
            </DataTable>
        </div>
    )
}

export default AdopterDocs
