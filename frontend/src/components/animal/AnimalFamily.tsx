import { Button } from "primereact/button"
import { Dialog } from "primereact/dialog"
import { InputText } from "primereact/inputtext"
import { useState } from "react"
import { Link, useParams } from "react-router-dom"
import { Permission } from "../../constants"
import { useAuth } from "../../contexts/AuthContext"
import { FamilyAnimal } from "../../models/animal.schema"
import {
    useAnimalFamilyCandidatesQuery,
    useAnimalFamilyQuery,
    useAnimalQuery,
    useUpdateAnimalFamily,
} from "../../queries"

const parentLabels = { mother: "Madre", father: "Padre" }
type ParentRole = keyof typeof parentLabels

const animalLabel = (animal: FamilyAnimal) =>
    animal.name ? `${animal.name} (${animal.code})` : animal.code

const FamilyLink = ({ animal }: { animal: FamilyAnimal }) => (
    <Link
        className="font-medium text-blue-700 underline"
        to={`/animal/${animal.id}/family`}
    >
        {animalLabel(animal)}
    </Link>
)

const FamilyList = ({
    title,
    animals,
}: {
    title: string
    animals: FamilyAnimal[]
}) => (
    <section>
        <h2 className="mb-2 text-lg font-semibold">{title}</h2>
        {animals.length ? (
            <ul className="space-y-2">
                {animals.map((animal) => (
                    <li key={animal.id}>
                        <FamilyLink animal={animal} />
                    </li>
                ))}
            </ul>
        ) : (
            <p className="text-gray-600">Nessun legame registrato</p>
        )}
    </section>
)

const ParentPicker = ({
    animalId,
    role,
    saving,
    close,
    save,
}: {
    animalId: string
    role: ParentRole
    saving: boolean
    close: () => void
    save: (parentId: number) => void
}) => {
    const [input, setInput] = useState("")
    const [term, setTerm] = useState("")
    const [sexAlert, setSexAlert] = useState("")
    const candidates = useAnimalFamilyCandidatesQuery(animalId, term)

    const selectParent = (animal: FamilyAnimal) => {
        if (role === "mother" && animal.sex === 0) {
            setSexAlert("Un maschio non può essere registrato come madre")
            return
        }
        if (role === "father" && animal.sex === 1) {
            setSexAlert("Una femmina non può essere registrata come padre")
            return
        }
        setSexAlert("")
        save(animal.id)
    }

    return (
        <Dialog
            visible
            header={`Seleziona ${parentLabels[role].toLowerCase()}`}
            onHide={close}
            closable={!saving}
            className="w-full max-w-lg"
        >
            <form
                className="flex flex-wrap gap-2"
                onSubmit={(event) => {
                    event.preventDefault()
                    setTerm(input.trim())
                }}
            >
                <label htmlFor="family-animal-search" className="w-full">
                    Nome o codice animale
                </label>
                <InputText
                    id="family-animal-search"
                    value={input}
                    maxLength={100}
                    onChange={(event) => {
                        setSexAlert("")
                        setInput(event.target.value)
                        setTerm("")
                    }}
                    className="min-w-0 flex-1"
                    autoFocus
                />
                <Button
                    type="submit"
                    label="Cerca"
                    disabled={input.trim().length < 2 || saving}
                />
            </form>
            {term && candidates.isLoading && (
                <p role="status">Ricerca in corso…</p>
            )}
            {candidates.isError && <p role="alert">Ricerca non riuscita.</p>}
            {candidates.data?.length === 0 && <p>Nessun animale trovato.</p>}
            {sexAlert && (
                <p role="alert" className="mt-2 text-red-700">{sexAlert}</p>
            )}
            <ul className="mt-3 space-y-1">
                {candidates.data?.map((animal) => (
                    <li key={animal.id}>
                        <Button
                            type="button"
                            label={animalLabel(animal)}
                            text
                            disabled={saving}
                            onClick={() => selectParent(animal)}
                        />
                    </li>
                ))}
            </ul>
        </Dialog>
    )
}

const AnimalFamilyDetails = ({ animalId }: { animalId: string }) => {
    const { can } = useAuth()
    const animal = useAnimalQuery(animalId)
    const family = useAnimalFamilyQuery(animalId)
    const updateFamily = useUpdateAnimalFamily(animalId)
    const [editing, setEditing] = useState<ParentRole | null>(null)
    const canEdit =
        can(Permission.EDIT_ANIMAL) && !!animal.data && !animal.data.deleted_at

    if (family.isLoading) return <p role="status">Caricamento famiglia…</p>
    if (!family.data) return <p role="alert">Impossibile caricare la famiglia.</p>

    const save = (role: ParentRole, parentId: number | null) => {
        updateFamily.mutate(
            role === "mother" ? { mother_id: parentId } : { father_id: parentId },
            { onSuccess: () => setEditing(null) },
        )
    }
    const { mother, father, children, siblings } = family.data
    const parents = { mother, father }
    const hiddenParents = {
        mother: family.data.mother_hidden,
        father: family.data.father_hidden,
    }

    return (
        <div className="space-y-6 p-4">
            <section>
                <h2 className="mb-2 text-lg font-semibold">Genitori</h2>
                {(["mother", "father"] as const).map((role) => {
                    const parent = parents[role]
                    const hidden = hiddenParents[role]
                    const editLabel = parent ? "Sostituisci" : "Aggiungi"
                    return (
                        <div
                            key={role}
                            className="flex flex-wrap items-center gap-3 py-1"
                        >
                            <span className="font-medium">{parentLabels[role]}</span>
                            {parent ? (
                                <FamilyLink animal={parent} />
                            ) : hidden ? (
                                <span className="text-gray-600">
                                    Registrato (non visibile)
                                </span>
                            ) : (
                                <span className="text-gray-600">Non registrato</span>
                            )}
                            {canEdit && !hidden && (
                                <>
                                    <Button
                                        type="button"
                                        label={editLabel}
                                        aria-label={`${editLabel} ${parentLabels[role].toLowerCase()}`}
                                        text
                                        disabled={updateFamily.isLoading}
                                        onClick={() => setEditing(role)}
                                    />
                                    {parent && (
                                        <Button
                                            type="button"
                                            label="Rimuovi"
                                            aria-label={`Rimuovi ${parentLabels[role].toLowerCase()}`}
                                            text
                                            severity="danger"
                                            disabled={updateFamily.isLoading}
                                            onClick={() => save(role, null)}
                                        />
                                    )}
                                </>
                            )}
                        </div>
                    )
                })}
            </section>
            <FamilyList title="Figli" animals={children} />
            <FamilyList title="Fratelli e sorelle" animals={siblings} />
            {editing && canEdit && (
                <ParentPicker
                    animalId={animalId}
                    role={editing}
                    saving={updateFamily.isLoading}
                    close={() => {
                        if (!updateFamily.isLoading) setEditing(null)
                    }}
                    save={(parentId) => save(editing, parentId)}
                />
            )}
        </div>
    )
}

const AnimalFamily = () => {
    const { id } = useParams()
    return id ? <AnimalFamilyDetails key={id} animalId={id} /> : null
}

export default AnimalFamily
