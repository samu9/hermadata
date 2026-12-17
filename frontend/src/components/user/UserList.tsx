import React, { useState } from "react"
import { DataTable } from "primereact/datatable"
import { Column } from "primereact/column"
import { Button } from "primereact/button"
import { Tag } from "primereact/tag"
import { Dialog } from "primereact/dialog"
import { Toast } from "primereact/toast"
import { confirmDialog, ConfirmDialog } from "primereact/confirmdialog"
import { useRef } from "react"
import { useMutation, useQuery, useQueryClient } from "react-query"
import { apiService } from "../../main"
import { useAuth } from "../../contexts/AuthContext"
import { ManagementUser } from "../../models/user.schema"
import { useComuneQuery } from "../../queries"
import { useEntryTypesMap } from "../../hooks/useMaps"
import EditUserForm from "./EditUserForm"
import UserPermissionsDialog from "./UserPermissionsDialog"
import { useMobileTableScroll } from "../../hooks/useMediaQuery"

// Component to fetch and display city name
const CityNameTag: React.FC<{ code: string }> = ({ code }) => {
    const { data: city, isLoading } = useComuneQuery(code)

    return (
        <Tag
            value={isLoading ? "..." : city?.name || code}
            className="!text-xs !bg-surface-200 !text-surface-700 !font-mono"
            title={code}
        />
    )
}

const UserList: React.FC = () => {
    const mobileTableScroll = useMobileTableScroll("64rem")
    const [selectedUser, setSelectedUser] = useState<ManagementUser | null>(
        null,
    )
    const [showEditDialog, setShowEditDialog] = useState(false)
    const [showPermissionsDialog, setShowPermissionsDialog] = useState(false)
    const toast = useRef<Toast>(null)
    const queryClient = useQueryClient()
    const { isSuperUser } = useAuth()
    const entryTypesMap = useEntryTypesMap()

    const usersQuery = useQuery("users", () => apiService.getAllUsers(), {
        staleTime: 30000, // 30 seconds
    })

    const deleteUserMutation = useMutation(
        (userId: number) => apiService.deleteUser(userId),
        {
            onSuccess: () => {
                queryClient.invalidateQueries("users")
                toast.current?.show({
                    severity: "success",
                    summary: "Successo",
                    detail: "Utente eliminato con successo",
                })
            },
            onError: () => {
                toast.current?.show({
                    severity: "error",
                    summary: "Errore",
                    detail: "Errore durante l'eliminazione dell'utente",
                })
            },
        },
    )

    const toggleUserStatusMutation = useMutation(
        ({ userId, isActive }: { userId: number; isActive: boolean }) =>
            apiService.updateUser(userId, { is_active: isActive }),
        {
            onSuccess: () => {
                queryClient.invalidateQueries("users")
                toast.current?.show({
                    severity: "success",
                    summary: "Successo",
                    detail: "Status utente aggiornato",
                })
            },
        },
    )

    const statusBodyTemplate = (user: ManagementUser) => {
        return (
            <Tag
                value={user.is_active ? "Attivo" : "Inattivo"}
                severity={user.is_active ? "success" : "danger"}
                className="text-sm"
            />
        )
    }

    const roleBodyTemplate = (user: ManagementUser) => {
        const getRoleDisplay = (roleName?: string, isSuperuser?: boolean) => {
            if (isSuperuser) {
                return { label: "Super Admin", severity: "warning" as const }
            }

            switch (roleName) {
                case "operator":
                    return { label: "Operatore", severity: "info" as const }
                case "city_admin":
                    return { label: "Comune", severity: "success" as const }
                case "volunteer":
                    return { label: "Volontario", severity: "info" as const }
                default:
                    return {
                        label: roleName || "Nessun Ruolo",
                        severity: "danger" as const,
                    }
            }
        }

        const roleInfo = getRoleDisplay(user.role_name, user.is_superuser)

        return (
            user.role_name && (
                <Tag
                    value={roleInfo.label}
                    severity={roleInfo.severity}
                    className="text-sm"
                />
            )
        )
    }

    const cityCodesBodyTemplate = (user: ManagementUser) => {
        if (!user.city_codes || user.city_codes.length === 0) {
            return "-"
        }

        const maxDisplay = 2
        const displayCodes = user.city_codes.slice(0, maxDisplay)
        const remaining = user.city_codes.length - maxDisplay

        return (
            <div className="flex gap-1 flex-wrap item-center">
                {displayCodes.map((code) => (
                    <CityNameTag key={code} code={code} />
                ))}
                {remaining > 0 && (
                    <Tag
                        value={`+${remaining}`}
                        className="!text-xs !bg-surface-100 !text-surface-600"
                        // Since we can't easily get names for tooltip without fetching, we show codes or simplified text
                        title={user.city_codes.slice(maxDisplay).join(", ")}
                    />
                )}
            </div>
        )
    }

    const entryTypesBodyTemplate = (user: ManagementUser) => {
        if (!user.entry_types || user.entry_types.length === 0) {
            return "-"
        }

        return (
            <div className="flex gap-1 flex-wrap item-center">
                {user.entry_types.map((code) => (
                    <Tag
                        key={code}
                        value={entryTypesMap?.[code] ?? code}
                        className="!text-xs !bg-surface-200 !text-surface-700"
                        title={code}
                    />
                ))}
            </div>
        )
    }

    const actionsBodyTemplate = (user: ManagementUser) => {
        return (
            <div className="flex gap-2">
                <Button
                    icon="pi pi-pencil"
                    className="p-button-rounded p-button-text"
                    onClick={() => {
                        setSelectedUser(user)
                        setShowEditDialog(true)
                    }}
                    tooltip="Modifica utente"
                />
                {isSuperUser && (
                    <Button
                        icon="pi pi-key"
                        className="p-button-rounded p-button-text"
                        onClick={() => {
                            setSelectedUser(user)
                            setShowPermissionsDialog(true)
                        }}
                        tooltip="Gestisci permessi"
                    />
                )}
                <Button
                    icon={user.is_active ? "pi pi-eye-slash" : "pi pi-eye"}
                    className="p-button-rounded p-button-text"
                    severity={user.is_active ? "warning" : "success"}
                    onClick={() => {
                        confirmDialog({
                            message: `Vuoi ${
                                user.is_active ? "disattivare" : "attivare"
                            } questo utente?`,
                            header: "Conferma",
                            icon: "pi pi-exclamation-triangle",
                            accept: () => {
                                toggleUserStatusMutation.mutate({
                                    userId: user.id,
                                    isActive: !user.is_active,
                                })
                            },
                        })
                    }}
                    tooltip={
                        user.is_active ? "Disattiva utente" : "Attiva utente"
                    }
                />
                <Button
                    icon="pi pi-trash"
                    className="p-button-rounded p-button-text p-button-danger"
                    onClick={() => {
                        confirmDialog({
                            message:
                                "Sei sicuro di voler eliminare questo utente?",
                            header: "Conferma eliminazione",
                            icon: "pi pi-exclamation-triangle",
                            accept: () => deleteUserMutation.mutate(user.id),
                        })
                    }}
                    tooltip="Elimina utente"
                />
            </div>
        )
    }

    const nameBodyTemplate = (user: ManagementUser) => {
        const fullName = [user.name, user.surname].filter(Boolean).join(" ")
        return fullName || "-"
    }

    const dateBodyTemplate = (user: ManagementUser) => {
        return new Date(user.created_at).toLocaleDateString("it-IT")
    }

    if (usersQuery.isLoading) {
        return <div className="text-center p-4">Caricamento utenti...</div>
    }

    if (usersQuery.error) {
        return (
            <div className="text-center p-4 text-red-600">
                Errore nel caricamento degli utenti
            </div>
        )
    }

    return (
        <>
            <Toast ref={toast} />
            <ConfirmDialog />

            <div className="bg-white">
                <div className="mb-6 flex justify-between items-center">
                    <h2 className="text-xl font-semibold text-surface-900">
                        Lista Utenti ({usersQuery.data?.total || 0})
                    </h2>
                    <Button
                        label="Aggiorna"
                        icon="pi pi-refresh"
                        className="!bg-white !text-surface-700 !border-surface-300 hover:!bg-surface-50"
                        onClick={() => queryClient.invalidateQueries("users")}
                        loading={usersQuery.isRefetching}
                    />
                </div>

                <DataTable
                    value={usersQuery.data?.items || []}
                    paginator
                    rows={10}
                    rowsPerPageOptions={[5, 10, 25]}
                    // Edge to edge on mobile: cancel the tab panel padding
                    className="p-datatable-sm max-lg:-mx-6"
                    {...mobileTableScroll}
                    emptyMessage="Nessun utente trovato"
                    sortField="created_at"
                    sortOrder={-1}
                    pt={{
                        headerRow: {
                            className: "bg-surface-50 text-surface-700",
                        },
                        thead: { className: "bg-surface-50" },
                    }}
                >
                    <Column
                        field="id"
                        header="ID"
                        sortable
                        style={{ width: "60px" }}
                    />
                    <Column
                        field="name"
                        header="Nome Completo"
                        body={nameBodyTemplate}
                        sortable
                    />
                    <Column field="email" header="Email" sortable />
                    <Column
                        field="is_active"
                        header="Status"
                        body={statusBodyTemplate}
                        style={{ width: "100px" }}
                    />
                    <Column
                        field="is_superuser"
                        header="Ruolo"
                        body={roleBodyTemplate}
                        style={{ width: "120px" }}
                    />
                    <Column
                        header="Comuni"
                        body={cityCodesBodyTemplate}
                        style={{ width: "150px" }}
                    />
                    <Column
                        header="Tipi di ingresso"
                        body={entryTypesBodyTemplate}
                        style={{ width: "180px" }}
                    />
                    <Column
                        field="created_at"
                        header="Data Creazione"
                        body={dateBodyTemplate}
                        sortable
                        style={{ width: "140px" }}
                    />
                    <Column
                        header="Azioni"
                        body={actionsBodyTemplate}
                        style={{ width: "200px" }}
                    />
                </DataTable>
            </div>

            {/* Edit User Dialog */}
            <Dialog
                header="Modifica Utente"
                visible={showEditDialog}
                onHide={() => {
                    setShowEditDialog(false)
                    setSelectedUser(null)
                }}
                style={{ width: "500px" }}
                breakpoints={{ "640px": "95vw" }}
                modal
            >
                {selectedUser && (
                    <EditUserForm
                        user={selectedUser}
                        onUserUpdated={() => {
                            setShowEditDialog(false)
                            setSelectedUser(null)
                            queryClient.invalidateQueries("users")
                        }}
                        onCancel={() => {
                            setShowEditDialog(false)
                            setSelectedUser(null)
                        }}
                    />
                )}
            </Dialog>

            {/* User Permissions Dialog */}
            <Dialog
                header={`Permessi – ${selectedUser?.email ?? ""}`}
                visible={showPermissionsDialog}
                onHide={() => {
                    setShowPermissionsDialog(false)
                    setSelectedUser(null)
                }}
                style={{ width: "950px" }}
                modal
            >
                {selectedUser && (
                    <UserPermissionsDialog
                        user={selectedUser}
                        onSaved={() => {
                            setShowPermissionsDialog(false)
                            setSelectedUser(null)
                        }}
                        onCancel={() => {
                            setShowPermissionsDialog(false)
                            setSelectedUser(null)
                        }}
                    />
                )}
            </Dialog>
        </>
    )
}

export default UserList
