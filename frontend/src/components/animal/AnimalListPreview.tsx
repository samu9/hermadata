import { faCat, faDog } from "@fortawesome/free-solid-svg-icons"
import { FontAwesomeIcon } from "@fortawesome/react-fontawesome"
import { format } from "date-fns"
import { useState } from "react"
import { Link } from "react-router-dom"
import { apiService } from "../../main"
import { AnimalSearchResult } from "../../models/animal.schema"
import { useAnimalQuery } from "../../queries"
import { calculateAge, chipLabel, formatSex } from "../../utils/animalFormatters"

export function AnimalPhoto({
    animal,
    large = false,
}: {
    animal: AnimalSearchResult
    large?: boolean
}) {
    const [failed, setFailed] = useState<string>()
    const url = animal.profile_image_id
        ? apiService.getAnimalImageUrl(animal.id, animal.profile_image_id) +
          (large ? "" : "?thumbnail=true")
        : null
    const size = large ? "w-full h-40 rounded-xl animal-preview-photo" : "w-10 h-10 rounded-lg"
    return url && failed !== url ? (
        <img
            src={url}
            alt=""
            className={`${size} object-cover`}
            loading={large ? "eager" : "lazy"}
            decoding="async"
            onError={() => setFailed(url)}
        />
    ) : (
        <span
            className={`${large ? "h-16 w-full rounded-lg text-3xl" : size} inline-flex items-center justify-center bg-surface-100 text-surface-500`}
        >
            <FontAwesomeIcon icon={animal.race_id === "G" ? faCat : faDog} />
        </span>
    )
}

export function AnimalListPreview({
    animal,
    structure,
    entry,
    exit,
}: {
    animal: AnimalSearchResult
    structure?: string
    entry: string
    exit?: string
}) {
    const { data } = useAnimalQuery(String(animal.id))
    const facts = [
        ["Stato", animal.healthcare_stage ? "Sanitario" : "Rifugio"],
        ["Struttura", structure],
        ["Microchip", chipLabel(animal)],
        ["Provenienza", `${animal.rescue_city} (${animal.rescue_province})`],
        [
            "Ingresso",
            [animal.entry_date && format(animal.entry_date, "dd/MM/yyyy"), entry]
                .filter(Boolean)
                .join(" · "),
        ],
        [
            "Uscita",
            [animal.exit_date && format(animal.exit_date, "dd/MM/yyyy"), exit]
                .filter(Boolean)
                .join(" · "),
        ],
        ["Eliminato il", animal.deleted_at && format(animal.deleted_at, "dd/MM/yyyy")],
    ]
    return (
        <div className="space-y-3 break-words text-sm text-surface-800">
            <AnimalPhoto animal={animal} large />
            <div>
                <h3 className="text-xl font-semibold">{animal.name || animal.code}</h3>
                <p className="text-surface-600">
                    {[
                        animal.name && animal.code,
                        animal.race_id === "G" ? "Gatto" : "Cane",
                        data?.sex != null && formatSex(data.sex),
                        data?.birth_date && calculateAge(data.birth_date),
                    ]
                        .filter(Boolean)
                        .join(" · ")}
                </p>
            </div>
            <dl className="divide-y divide-surface-100">
                {facts.map(
                    ([label, value]) =>
                        value && (
                            <div key={label} className="flex justify-between gap-3 py-2">
                                <dt className="text-surface-600">{label}</dt>
                                <dd className="min-w-0 text-right font-medium">{value}</dd>
                            </div>
                        ),
                )}
            </dl>
            {!animal.entry_date && <p className="text-amber-800">Ingresso incompleto</p>}
            {!animal.chip_code && !animal.without_chip && (
                <p className="text-amber-800">Dati chip mancanti</p>
            )}
            <Link
                to={String(animal.id)}
                className="block rounded-lg bg-primary-600 py-2 text-center font-medium text-white hover:bg-primary-700"
            >
                Apri scheda
            </Link>
        </div>
    )
}
