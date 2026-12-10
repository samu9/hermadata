import { ProgressSpinner } from "primereact/progressspinner"
import { useNavigate } from "react-router-dom"
import { Permission } from "../../../constants"
import { useAuth } from "../../../contexts/AuthContext"
import { useAdopterQuery } from "../../../queries"
import EditAdopterForm from "../EditAdopterForm"
import {
    EmptyState,
    SectionCard,
} from "./shared"
import {
    useAdopterProfileContext,
} from "./profileUtils"

const AdopterEdit = () => {
    const { profile } = useAdopterProfileContext()
    const { can } = useAuth()
    const navigate = useNavigate()
    const adopterQuery = useAdopterQuery(profile.id)

    if (!can(Permission.EDIT_ADOPTER)) {
        return (
            <EmptyState
                icon="pi-lock"
                message="Non hai i permessi per modificare gli adottanti"
            />
        )
    }

    if (adopterQuery.isLoading || !adopterQuery.data) {
        return (
            <div className="flex justify-center py-12">
                <ProgressSpinner />
            </div>
        )
    }

    return (
        <SectionCard title="Modifica dati adottante">
            <p className="text-sm text-surface-500 mb-4">
                Data e luogo di nascita sono ricavati dal codice fiscale. I
                documenti di adozione e variazione già generati verranno
                segnalati come da rigenerare.
            </p>
            <EditAdopterForm
                adopter={adopterQuery.data}
                onSaved={() => navigate("..", { relative: "path" })}
            />
        </SectionCard>
    )
}

export default AdopterEdit
