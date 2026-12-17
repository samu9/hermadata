import NewItemButton from "../components/NewItemButton"
import { PageTitle } from "../components/typography"
import VetForm from "../components/vet/VetForm"
import VetList from "../components/vet/VetList"
import { Permission } from "../constants"
import { useAuth } from "../contexts/AuthContext"

const VetsPage = () => {
    const { can } = useAuth()
    return (
        <div>
            <PageTitle>Veterinari</PageTitle>
            <VetList />
            {can(Permission.EDIT_VET) && (
                <NewItemButton
                    label="Nuovo veterinario"
                    successLabel="Veterinario registrato"
                    formComponent={<VetForm />}
                />
            )}
        </div>
    )
}

export default VetsPage
