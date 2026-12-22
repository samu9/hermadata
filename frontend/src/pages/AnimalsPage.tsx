import AnimalList from "../components/animal/AnimalList"
import { PageTitle } from "../components/typography"
import NewEntry from "../components/new-entry/NewEntry"
import { useAuth } from "../contexts/AuthContext"
import { Permission } from "../constants"
import { useState } from "react"

type View = "classic" | "compact"

const AnimalsPage = () => {
    const { user } = useAuth()
    return <AnimalWorkspace key={user?.username} username={user?.username} />
}

const AnimalWorkspace = ({ username }: { username?: string }) => {
    const { can } = useAuth()
    const key = `animal-list:view:v1:${username}`
    const [view, setView] = useState<View | null>(() => {
        if (!username) return null
        try {
            const saved = localStorage.getItem(key)
            return saved === "compact" || saved === "classic" ? saved : null
        } catch {
            return null
        }
    })
    const choose = (next: View) => {
        setView(next)
        try {
            if (username) localStorage.setItem(key, next)
        } catch {
            // The choice still works for this visit if storage is disabled.
        }
    }
    const compact = view === "compact"
    return (
        <div className="min-w-0">
            <div className="flex items-center justify-between flex-wrap gap-2 mb-3">
                <PageTitle className="!mb-0 mr-auto">Animali</PageTitle>
                {view && (
                    <button
                        className="text-sm text-primary-700 hover:underline"
                        onClick={() => choose(compact ? "classic" : "compact")}
                    >
                        {compact ? "Torna alla vista classica" : "Passa alla vista compatta"}
                    </button>
                )}
                {compact && can(Permission.CREATE_ANIMAL) && <NewEntry inline />}
            </div>
            {!view && username && (
                <section
                    aria-label="Nuova vista disponibile"
                    className="mb-4 flex flex-wrap items-center gap-3 rounded-xl border border-primary-200 bg-primary-50 p-4 text-sm"
                >
                    <div className="flex-1 min-w-[12rem]">
                        <strong>
                            È disponibile una nuova versione dell’elenco animali. Vuoi
                            provarla?
                        </strong>
                        <p>
                            La vista compatta mostra le foto e un’anteprima della scheda. Puoi
                            tornare alla vista classica in qualsiasi momento.
                        </p>
                    </div>
                    <button className="px-3 py-2" onClick={() => choose("classic")}>
                        Mantieni la vista classica
                    </button>
                    <button
                        className="rounded-lg bg-primary-600 text-white px-4 py-2"
                        onClick={() => choose("compact")}
                    >
                        Prova la vista compatta
                    </button>
                </section>
            )}
            <AnimalList compact={compact} />
            {!compact && can(Permission.CREATE_ANIMAL) && <NewEntry />}
        </div>
    )
}

export default AnimalsPage
