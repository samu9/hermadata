import { ProgressSpinner } from "primereact/progressspinner"
import { useNavigate } from "react-router-dom"
import { Permission } from "../../../constants"
import { useAuth } from "../../../contexts/AuthContext"
import { useVetQuery } from "../../../queries"
import { EmptyState, SectionCard } from "../../adopter/profile/shared"
import VetForm from "../VetForm"
import { useVetProfileContext } from "./vetUtils"

const VetEdit = () => {
    const { profile } = useVetProfileContext()
    const { can } = useAuth()
    const navigate = useNavigate()
    const vetQuery = useVetQuery(profile.id)

    if (!can(Permission.EDIT_VET)) {
        return (
            <EmptyState
                icon="pi-lock"
                message="Non hai i permessi per modificare i veterinari"
            />
        )
    }

    if (vetQuery.isLoading || !vetQuery.data) {
        return (
            <div className="flex justify-center py-12">
                <ProgressSpinner />
            </div>
        )
    }

    return (
        <SectionCard title="Modifica dati veterinario">
            <VetForm
                vet={vetQuery.data}
                onSaved={() => navigate("..", { relative: "path" })}
            />
        </SectionCard>
    )
}

export default VetEdit
