import {
    faArrowUpFromBracket,
    faCircleXmark,
    faFile,
    faHome,
    faSitemap,
    faHospital,
    faImages,
    faList,
    faPencil,
    faTrash,
    faHouseCircleCheck,
    faCheckCircle,
    faRotateLeft,
} from "@fortawesome/free-solid-svg-icons"
import { FontAwesomeIcon } from "@fortawesome/react-fontawesome"
import { format } from "date-fns"
import { MenuItem } from "primereact/menuitem"
import { TabMenu } from "primereact/tabmenu"
import { classNames } from "primereact/utils"
import { useEffect, useMemo, useState } from "react"
import {
    NavLink,
    Outlet,
    useLocation,
    useNavigate,
    useParams,
} from "react-router-dom"
import { Permission, REQUIRED_EXIT_FIELDS_LABELS } from "../../constants"
import { useAuth } from "../../contexts/AuthContext"
import { useToolbar } from "../../contexts/Toolbar"
import { Animal } from "../../models/animal.schema"
import NewAnimalForm from "../new-entry/NewAnimalEntryForm"
import AnimalRecordHeader from "./AnimalRecordHeader"
import { Dialog } from "primereact/dialog"
import { ConfirmDialog } from "primereact/confirmdialog"
import { Calendar } from "primereact/calendar"
import { Button } from "primereact/button"
import { Dropdown } from "primereact/dropdown"
import { apiService } from "../../main"
import { toastService } from "../../services/toast"
import { useQueryClient } from "react-query"
import { useStructuresQuery } from "../../queries"

type Props = {
    data: Animal
}

type Item = {
    label: string
    icon: JSX.Element
    path: string
    disabled?: boolean
}

const generateItems = (
    data: Animal,
    can: (permissionCode: string) => boolean
): Item[] => {
    const items: Item[] = [
        {
            label: "Panoramica",
            icon: <FontAwesomeIcon icon={faHome} fixedWidth className="px-1" />,
            path: "overview",
        },
    ]

    // Documents tab - requires document viewing permissions
    can(Permission.DOWNLOAD_DOCUMENT) &&
        items.push({
            label: "Documenti",
            icon: <FontAwesomeIcon icon={faFile} fixedWidth className="px-1" />,
            path: "docs",
        })

    items.push({
        label: "Galleria",
        icon: <FontAwesomeIcon icon={faImages} fixedWidth className="px-1" />,
        path: "gallery",
    })

    can(Permission.BROWSE_ANIMAL_EVENTS) &&
        items.push({
            label: "Eventi",
            icon: <FontAwesomeIcon icon={faList} fixedWidth className="px-1" />,
            path: "events",
        })

    // Health data tab - always visible for now (could add specific permission later)
    items.push({
        label: "Dati sanitari",
        icon: <FontAwesomeIcon icon={faHospital} fixedWidth className="px-1" />,
        path: "health",
    })

    items.push({
        label: "Famiglia",
        icon: <FontAwesomeIcon icon={faSitemap} fixedWidth className="px-1" />,
        path: "family",
    })

    // Deleted animals are read-only: no edit/exit tabs
    if (data.deleted_at) return items

    // Edit tab - requires animal editing permissions
    can(Permission.EDIT_ANIMAL) &&
        items.push({
            label: "Modifica",
            icon: (
                <FontAwesomeIcon icon={faPencil} fixedWidth className="px-1" />
            ),
            path: "edit",
        })

    // Exit tab - only show if animal hasn't exited yet and user can create animals
    !data.exit_date &&
        can(Permission.CREATE_ANIMAL) &&
        items.push({
            label: "Uscita",
            icon: (
                <FontAwesomeIcon
                    icon={faCircleXmark}
                    fixedWidth
                    className="px-1"
                />
            ),
            path: "exit",
            disabled: Boolean(data.exit_date),
        })

    return items
}

const AnimalRecord = (props: Props) => {
    const navigate = useNavigate()
    const { id } = useParams()
    const { can, isSuperUser } = useAuth()
    const queryClient = useQueryClient()

    const location = useLocation()
    const items: Item[] = useMemo(
        () => generateItems(props.data, can),
        [props.data, can]
    )
    const [activeIndex, setActiveIndex] = useState(1)
    const [deleteDialogVisible, setDeleteDialogVisible] = useState(false)
    const [isDeleting, setIsDeleting] = useState(false)
    const [restoreDialogVisible, setRestoreDialogVisible] = useState(false)
    const [isRestoring, setIsRestoring] = useState(false)
    const [deleteExitDialogVisible, setDeleteExitDialogVisible] =
        useState(false)
    const [moveToShelterDialogVisible, setMoveToShelterDialogVisible] =
        useState(false)
    const [moveToShelterDate, setMoveToShelterDate] = useState<Date | null>(
        new Date()
    )
    const [moveToShelterStructureId, setMoveToShelterStructureId] = useState<number | null>(null)
    const [isMovingToShelter, setIsMovingToShelter] = useState(false)
    const { data: structures = [] } = useStructuresQuery()
    const shelterStructures = useMemo(
        () => structures.filter((s) => s.structure_type === "R"),
        [structures],
    )

    // Temporary adoption states
    const [confirmAdoptionDialogVisible, setConfirmAdoptionDialogVisible] =
        useState(false)
    const [confirmAdoptionDate, setConfirmAdoptionDate] = useState<Date | null>(
        new Date()
    )
    const [isConfirmingAdoption, setIsConfirmingAdoption] = useState(false)

    const { addButton, removeButton } = useToolbar()
    const isDeleted = Boolean(props.data.deleted_at)

    const closeDeleteDialog = () => setDeleteDialogVisible(false)
    const closeRestoreDialog = () => setRestoreDialogVisible(false)

    const confirmDelete = async () => {
        try {
            setIsDeleting(true)
            await apiService.deleteAnimal(Number(id))
            await queryClient.invalidateQueries(["animal-search"])
            await queryClient.invalidateQueries(["animal", id])
            await queryClient.invalidateQueries(["animal-family"])
            await queryClient.invalidateQueries(["animal-family-candidates"])
            toastService.showSuccess("Animale eliminato correttamente")
            navigate("/")
        } catch (error) {
            console.error("Failed to delete animal", error)
        } finally {
            setIsDeleting(false)
        }
    }

    const confirmRestore = async () => {
        try {
            setIsRestoring(true)
            await apiService.restoreAnimal(Number(id))
            await queryClient.invalidateQueries(["animal-search"])
            await queryClient.invalidateQueries(["animal", id])
            await queryClient.invalidateQueries(["animal-family"])
            await queryClient.invalidateQueries(["animal-family-candidates"])
            toastService.showSuccess("Animale ripristinato correttamente")
            setRestoreDialogVisible(false)
        } catch (error) {
            console.error("Failed to restore animal", error)
        } finally {
            setIsRestoring(false)
        }
    }

    const confirmDeleteExit = async () => {
        if (!id) return
        try {
            await apiService.deleteAnimalExit(Number(id))
            await queryClient.invalidateQueries(["animal", id])
            await queryClient.invalidateQueries(["animal-entries", id])
            await queryClient.invalidateQueries(["animal-search"])
            toastService.showSuccess("Uscita eliminata correttamente")
            setDeleteExitDialogVisible(false)
        } catch (error) {
            console.error("Failed to delete animal exit", error)
        }
    }

    const confirmMoveToShelter = async () => {
        if (!id || !moveToShelterDate || !moveToShelterStructureId) return

        try {
            setIsMovingToShelter(true)
            await apiService.moveAnimalToShelter(id, moveToShelterDate, moveToShelterStructureId)

            const animalName = props.data.name || "L'animale"
            toastService.showSuccess(
                `${animalName} è stato spostato in rifugio`,
                "Spostamento completato"
            )
            queryClient.invalidateQueries(["animal", id])
            setMoveToShelterDialogVisible(false)
        } catch (error) {
            console.error("Failed to move animal to shelter:", error)
        } finally {
            setIsMovingToShelter(false)
        }
    }

    const confirmTemporaryAdoption = async () => {
        if (!id || !confirmAdoptionDate) return

        try {
            setIsConfirmingAdoption(true)
            await apiService.confirmTemporaryAdoption(
                Number(id),
                confirmAdoptionDate
            )
            const animalName = props.data.name || "L'animale"
            toastService.showSuccess(
                `Adozione di ${animalName} confermata`,
                "Adozione confermata"
            )
            queryClient.invalidateQueries(["animal", id])
            queryClient.invalidateQueries(["animal-search"])
            setConfirmAdoptionDialogVisible(false)
        } catch (error) {
            console.error("Failed to confirm temporary adoption:", error)
        } finally {
            setIsConfirmingAdoption(false)
        }
    }

    const undoTemporaryAdoption = async () => {
        if (!id) return

        try {
            await apiService.undoTemporaryAdoption(Number(id))
            const animalName = props.data.name || "L'animale"
            toastService.showSuccess(
                `${animalName} è rientrato in rifugio`,
                "Adozione annullata"
            )
            queryClient.invalidateQueries(["animal", id])
            queryClient.invalidateQueries(["animal-search"])
        } catch (error) {
            console.error("Failed to undo temporary adoption:", error)
        }
    }

    useEffect(() => {
        if (
            !isDeleted &&
            props.data.healthcare_stage &&
            !props.data.exit_type
        ) {
            addButton({
                id: "move-to-shelter",
                buttonText: "Sposta in rifugio",
                buttonIcon: faHouseCircleCheck,
                severity: "success",
                order: 20,
                onClick: () => {
                    setMoveToShelterDate(new Date())
                    setMoveToShelterStructureId(null)
                    setMoveToShelterDialogVisible(true)
                },
            })
        }
        return () => removeButton("move-to-shelter")
    }, [
        isDeleted,
        props.data.healthcare_stage,
        props.data.exit_type,
        addButton,
        removeButton,
    ])

    // Temporary adoption action buttons
    useEffect(() => {
        if (
            !isDeleted &&
            props.data.exit_type === "T" &&
            can(Permission.MAKE_ADOPTION)
        ) {
            addButton({
                id: "confirm-temp-adoption",
                buttonText: "Conferma adozione",
                buttonIcon: faCheckCircle,
                severity: "success",
                order: 40,
                onClick: () => {
                    setConfirmAdoptionDate(new Date())
                    setConfirmAdoptionDialogVisible(true)
                },
            })
            addButton({
                id: "undo-temp-adoption",
                buttonText: "Annulla adozione",
                buttonIcon: faRotateLeft,
                severity: "warning",
                order: 20,
                onClick: undoTemporaryAdoption,
            })
        }
        return () => {
            removeButton("confirm-temp-adoption")
            removeButton("undo-temp-adoption")
        }
        // eslint-disable-next-line react-hooks/exhaustive-deps
    }, [isDeleted, props.data.exit_type, can, addButton, removeButton])

    useEffect(() => {
        if (isSuperUser && !isDeleted) {
            addButton({
                id: "delete-animal",
                buttonText: "Elimina animale",
                buttonIcon: faTrash,
                severity: "danger",
                order: 0,
                subtle: true,
                onClick: () => setDeleteDialogVisible(true),
            })
        }
        return () => removeButton("delete-animal")
    }, [isSuperUser, isDeleted, addButton, removeButton])

    useEffect(() => {
        if (isSuperUser && isDeleted) {
            addButton({
                id: "restore-animal",
                buttonText: "Ripristina animale",
                buttonIcon: faRotateLeft,
                severity: "success",
                order: 10,
                onClick: () => setRestoreDialogVisible(true),
            })
        }
        return () => removeButton("restore-animal")
    }, [isSuperUser, isDeleted, addButton, removeButton])

    useEffect(() => {
        if (isSuperUser && !isDeleted && props.data.exit_date) {
            addButton({
                id: "delete-exit",
                buttonText: "Elimina uscita",
                buttonIcon: faRotateLeft,
                severity: "warning",
                order: 5,
                subtle: true,
                onClick: () => setDeleteExitDialogVisible(true),
            })
        }
        return () => removeButton("delete-exit")
    }, [isSuperUser, isDeleted, props.data.exit_date, addButton, removeButton])

    useEffect(() => {
        if (
            !isDeleted &&
            props.data?.exit_date &&
            can(Permission.CREATE_ANIMAL)
        ) {
            addButton({
                id: "new-entry",
                buttonText: "Nuovo ingresso",
                buttonIcon: faArrowUpFromBracket,
                severity: "success",
                order: 30,
                FormComponent: NewAnimalForm,
                formProps: { animalId: id },
                onSuccessAction: (data) => {
                    console.log("Animal document added:", data)
                    removeButton("new-entry")
                },
            })
        }
        return () => removeButton("new-entry")
    }, [isDeleted, props.data?.exit_date, can, addButton, removeButton, id])

    useEffect(() => {
        const pathElements = location.pathname.split("/").filter((e) => e)

        const path = pathElements[pathElements.length - 1]
        const index = items.findIndex((i) => i.path == path)
        if (index >= 0) {
            setActiveIndex(index)
        } else {
            setActiveIndex(0)
            if (items.length > 0) {
                navigate(items[0].path)
            }
        }
    }, [items, location.pathname, navigate])
    const tabMenuItems: MenuItem[] = items.map((tabItem, i) => ({
        icon: tabItem.icon,
        label: tabItem.label,
        command: () => setActiveIndex(i),
        template: (item, options) => (
            <NavLink
                onClick={async (e) => {
                    e.preventDefault()
                    if (tabItem.path === "exit" && id) {
                        try {
                            const check = await apiService.checkAnimalExit(
                                Number(id)
                            )
                            if (!check.can_exit) {
                                toastService.showError(
                                    <div>
                                        <p>
                                            Alcuni dati necessari per l'uscita
                                            sono mancanti:
                                        </p>
                                        <ul className="list-disc pl-5 mt-2">
                                            {check.missing_fields.map((f) => (
                                                <li key={f}>
                                                    {REQUIRED_EXIT_FIELDS_LABELS[
                                                        f
                                                    ] || f}
                                                </li>
                                            ))}
                                        </ul>
                                    </div>,
                                    "Dati mancanti"
                                )
                                return
                            }
                        } catch (error) {
                            console.error(error)
                            return
                        }
                    }
                    options.onClick(e)
                    navigate(tabItem.path)
                }}
                role="menuitem"
                to={tabItem.path}
                className={classNames(
                    "flex items-center px-4 py-3 font-medium transition-all duration-200 border-b-2 outline-none focus:outline-none",
                    {
                        "border-primary-600 text-primary-700":
                            activeIndex === i,
                        "border-transparent text-surface-600 hover:text-surface-900 hover:border-surface-300":
                            activeIndex !== i,
                        "opacity-50 cursor-not-allowed": item.disabled,
                        "cursor-pointer": !item.disabled,
                    }
                )}
            >
                <span className="mr-2">{item.icon}</span>
                <span>{item.label}</span>
            </NavLink>
        ),
    }))
    return (
        <div>
            {props.data.deleted_at && (
                <div className="mb-4 flex items-center gap-3 px-4 py-3 rounded-lg bg-red-50 border border-red-200 text-red-800">
                    <FontAwesomeIcon icon={faTrash} className="flex-shrink-0" />
                    <span className="text-sm font-medium">
                        Animale eliminato il{" "}
                        {format(props.data.deleted_at, "dd/MM/yyyy HH:mm")}.
                        La scheda è in sola lettura.
                    </span>
                </div>
            )}
            <div className="mb-6">
                <AnimalRecordHeader data={props.data} />
            </div>
            <TabMenu
                model={tabMenuItems}
                activeIndex={activeIndex}
                onTabChange={(e) => setActiveIndex(e.index)}
                pt={{
                    root: {
                        className:
                            "bg-transparent border-b border-surface-200 mb-6",
                    },
                    menu: {
                        className:
                            "bg-transparent border-none flex flex-nowrap overflow-x-auto lg:flex-wrap lg:overflow-x-visible",
                    },
                    menuitem: { className: "bg-transparent border-none mr-2" },
                    action: { className: "hidden" }, // Hide default action since we use template
                }}
            />
            <div className="py-4 animate-fade-in">
                <Outlet />
            </div>

            {/* Delete Animal Dialog */}
            <Dialog
                header="Eliminare definitivamente l'animale?"
                visible={deleteDialogVisible}
                style={{ width: "480px" }}
                onHide={closeDeleteDialog}
                footer={
                    <div className="flex justify-end gap-2">
                        <Button
                            label="Annulla"
                            icon="pi pi-times"
                            onClick={closeDeleteDialog}
                            className="p-button-text"
                            autoFocus
                        />
                        <Button
                            label="Elimina definitivamente"
                            icon="pi pi-trash"
                            severity="danger"
                            onClick={confirmDelete}
                            loading={isDeleting}
                        />
                    </div>
                }
            >
                <div className="flex gap-3 items-start p-3 rounded-md bg-red-50 text-red-800 border border-red-200">
                    <i className="pi pi-exclamation-triangle text-xl mt-0.5" />
                    <p>
                        Stai per eliminare l'animale{" "}
                        <strong>
                            {props.data.name
                                ? `${props.data.name} (${props.data.code})`
                                : props.data.code}
                        </strong>{" "}
                        con tutti i suoi dati. L'animale non sarà più visibile
                        nell'applicazione.{" "}
                        <strong>Questa azione non può essere annullata.</strong>
                    </p>
                </div>
            </Dialog>

            {/* Restore Animal Dialog */}
            <Dialog
                header="Ripristinare l'animale?"
                visible={restoreDialogVisible}
                style={{ width: "480px" }}
                onHide={closeRestoreDialog}
                footer={
                    <div className="flex justify-end gap-2">
                        <Button
                            label="Annulla"
                            icon="pi pi-times"
                            onClick={closeRestoreDialog}
                            className="p-button-text"
                            disabled={isRestoring}
                        />
                        <Button
                            label="Ripristina"
                            icon="pi pi-replay"
                            severity="success"
                            onClick={confirmRestore}
                            loading={isRestoring}
                            autoFocus
                        />
                    </div>
                }
            >
                <p className="m-0">
                    Stai per ripristinare l'animale{" "}
                    <strong>
                        {props.data.name
                            ? `${props.data.name} (${props.data.code})`
                            : props.data.code}
                    </strong>
                    . L'animale tornerà visibile e modificabile
                    nell'applicazione.
                </p>
            </Dialog>

            <ConfirmDialog
                visible={deleteExitDialogVisible}
                onHide={() => setDeleteExitDialogVisible(false)}
                message="Sei sicuro di voler eliminare l'uscita di questo animale? L'animale tornerà presente in struttura e l'eventuale adozione collegata verrà annullata."
                header="Conferma eliminazione uscita"
                icon="pi pi-exclamation-triangle"
                accept={confirmDeleteExit}
                reject={() => setDeleteExitDialogVisible(false)}
                acceptLabel="Elimina uscita"
                rejectLabel="Annulla"
                acceptClassName="p-button-danger"
            />

            {/* Move to Shelter Dialog */}
            <Dialog
                header="Sposta in rifugio"
                visible={moveToShelterDialogVisible}
                style={{ width: "400px" }}
                breakpoints={{ "640px": "95vw" }}
                onHide={() => setMoveToShelterDialogVisible(false)}
                footer={
                    <div className="flex justify-end gap-2">
                        <Button
                            label="Annulla"
                            icon="pi pi-times"
                            onClick={() => setMoveToShelterDialogVisible(false)}
                            className="p-button-text"
                        />
                        <Button
                            label="Conferma"
                            icon="pi pi-check"
                            onClick={confirmMoveToShelter}
                            loading={isMovingToShelter}
                            disabled={!moveToShelterDate || !moveToShelterStructureId}
                            autoFocus
                        />
                    </div>
                }
            >
                <div className="flex flex-col gap-4">
                    <div className="flex flex-col gap-1">
                        <label className="text-sm font-medium">Rifugio di destinazione</label>
                        <Dropdown
                            value={moveToShelterStructureId}
                            options={shelterStructures}
                            optionLabel="name"
                            optionValue="id"
                            onChange={(e) => setMoveToShelterStructureId(e.value)}
                            placeholder="Seleziona rifugio"
                            className="w-full"
                        />
                    </div>
                    <div className="flex flex-col gap-1">
                        <label className="text-sm font-medium">Data spostamento</label>
                        <Calendar
                            value={moveToShelterDate}
                            onChange={(e) => setMoveToShelterDate(e.value as Date)}
                            showIcon
                            dateFormat="dd/mm/yy"
                            className="w-full"
                            maxDate={new Date()}
                        />
                    </div>
                </div>
            </Dialog>

            {/* Confirm Temporary Adoption Dialog */}
            <Dialog
                header="Conferma adozione"
                visible={confirmAdoptionDialogVisible}
                style={{ width: "400px" }}
                breakpoints={{ "640px": "95vw" }}
                onHide={() => setConfirmAdoptionDialogVisible(false)}
                footer={
                    <div className="flex justify-end gap-2">
                        <Button
                            label="Annulla"
                            icon="pi pi-times"
                            onClick={() =>
                                setConfirmAdoptionDialogVisible(false)
                            }
                            className="p-button-text"
                        />
                        <Button
                            label="Conferma"
                            icon="pi pi-check"
                            onClick={confirmTemporaryAdoption}
                            loading={isConfirmingAdoption}
                            autoFocus
                        />
                    </div>
                }
            >
                <div className="flex flex-col gap-4">
                    <p className="m-0">
                        Seleziona la data di conferma dell'adozione definitiva:
                    </p>
                    <Calendar
                        value={confirmAdoptionDate}
                        onChange={(e) =>
                            setConfirmAdoptionDate(e.value as Date)
                        }
                        showIcon
                        dateFormat="dd/mm/yy"
                        className="w-full"
                        maxDate={new Date()}
                    />
                </div>
            </Dialog>
        </div>
    )
}

export default AnimalRecord
