import {
    faClockRotateLeft,
    faCopy,
    faFile,
    faHandHoldingHeart,
    faHome,
    faPaw,
    faPencil,
    faPhone,
    faLocationDot,
    IconDefinition,
} from "@fortawesome/free-solid-svg-icons"
import { FontAwesomeIcon } from "@fortawesome/react-fontawesome"
import { Button } from "primereact/button"
import { ProgressSpinner } from "primereact/progressspinner"
import { classNames } from "primereact/utils"
import { NavLink, Outlet, useNavigate, useParams } from "react-router-dom"
import {
    formatDate,
} from "../components/adopter/profile/profileUtils"
import { Permission } from "../constants"
import { useAuth } from "../contexts/AuthContext"
import { AdopterProfile } from "../models/adopter.schema"
import { useAdopterProfileQuery } from "../queries"
import { toastService } from "../services/toast"

type Tab = { label: string; path: string; icon: IconDefinition; end?: boolean }

const buildTabs = (can: (code: string) => boolean): Tab[] => {
    const tabs: Tab[] = [
        { label: "Panoramica", path: "", icon: faHome, end: true },
        { label: "Animali", path: "animals", icon: faPaw },
    ]
    can(Permission.DOWNLOAD_DOCUMENT) &&
        tabs.push({ label: "Documenti", path: "docs", icon: faFile })
    can(Permission.BROWSE_ANIMAL_EVENTS) &&
        tabs.push({
            label: "Attività",
            path: "activity",
            icon: faClockRotateLeft,
        })
    can(Permission.EDIT_ADOPTER) &&
        tabs.push({ label: "Modifica", path: "edit", icon: faPencil })
    return tabs
}

const Stat = ({
    label,
    value,
    accent,
}: {
    label: string
    value: string | number
    accent?: boolean
}) => (
    <div className="flex flex-col px-4 py-2 rounded-lg bg-surface-50 min-w-[7rem]">
        <span
            className={classNames("text-xl font-bold", {
                "text-primary-700": accent,
                "text-surface-900": !accent,
            })}
        >
            {value}
        </span>
        <span className="text-xs text-surface-500">{label}</span>
    </div>
)

const ProfileHeader = ({ profile }: { profile: AdopterProfile }) => {
    const copyFiscalCode = async () => {
        try {
            await navigator.clipboard.writeText(profile.fiscal_code)
            toastService.showSuccess("Codice fiscale copiato")
        } catch {
            toastService.showError("Impossibile copiare il codice fiscale")
        }
    }

    const residence = profile.residence_city_name
        ? `${profile.residence_city_name}${
              profile.residence_province
                  ? ` (${profile.residence_province})`
                  : ""
          }`
        : null

    return (
        <div className="bg-white rounded-xl shadow-sm border border-surface-200 p-5">
            <div className="flex flex-col lg:flex-row lg:items-center gap-5">
                <div className="flex items-center gap-4 flex-1 min-w-0">
                    <div className="flex-shrink-0 w-16 h-16 rounded-full bg-primary-100 text-primary-700 flex items-center justify-center text-2xl font-bold">
                        {profile.surname.charAt(0)}
                        {profile.name.charAt(0)}
                    </div>
                    <div className="min-w-0 space-y-1">
                        <h1 className="text-2xl font-bold text-surface-900 tracking-tight truncate">
                            {profile.surname} {profile.name}
                        </h1>
                        <button
                            type="button"
                            onClick={copyFiscalCode}
                            title="Copia codice fiscale"
                            className="inline-flex items-center gap-2 font-mono text-sm text-surface-600 hover:text-primary-700"
                        >
                            {profile.fiscal_code}
                            <FontAwesomeIcon
                                icon={faCopy}
                                className="text-xs text-surface-400"
                            />
                        </button>
                        <div className="flex flex-wrap items-center gap-x-4 gap-y-1 text-sm text-surface-600">
                            <a
                                href={`tel:${profile.phone.replace(/\s/g, "")}`}
                                className="inline-flex items-center gap-1.5 hover:text-primary-700"
                            >
                                <FontAwesomeIcon
                                    icon={faPhone}
                                    className="text-surface-400"
                                />
                                {profile.phone}
                            </a>
                            {residence && (
                                <span className="inline-flex items-center gap-1.5">
                                    <FontAwesomeIcon
                                        icon={faLocationDot}
                                        className="text-surface-400"
                                    />
                                    {residence}
                                </span>
                            )}
                        </div>
                    </div>
                </div>
                <div className="flex flex-wrap gap-2">
                    <Stat
                        label="Adozioni in corso"
                        value={profile.active_adoptions_count}
                        accent={profile.active_adoptions_count > 0}
                    />
                    <Stat
                        label="Adozioni totali"
                        value={profile.adoptions_count}
                    />
                    <Stat
                        label="Registrato il"
                        value={formatDate(profile.created_at) ?? "-"}
                    />
                </div>
            </div>
        </div>
    )
}

const AdopterProfilePage = () => {
    const { id } = useParams()
    const adopterId = Number(id)
    const navigate = useNavigate()
    const { can } = useAuth()
    const profileQuery = useAdopterProfileQuery(adopterId)
    const tabs = buildTabs(can)

    const backButton = (
        <Button
            icon="pi pi-arrow-left"
            label="Adottanti"
            text
            size="small"
            onClick={() => navigate("/adopters")}
        />
    )

    if (profileQuery.isLoading) {
        return (
            <div className="flex justify-center py-16">
                <ProgressSpinner />
            </div>
        )
    }

    if (!profileQuery.data) {
        return (
            <div className="space-y-4">
                {backButton}
                <div className="flex flex-col items-center gap-2 py-16 text-surface-500">
                    <FontAwesomeIcon
                        icon={faHandHoldingHeart}
                        className="text-4xl text-surface-300"
                    />
                    <span>Adottante non trovato</span>
                </div>
            </div>
        )
    }

    const profile = profileQuery.data

    return (
        <div className="space-y-4">
            {backButton}
            <ProfileHeader profile={profile} />
            <nav
                className="flex gap-1 overflow-x-auto border-b border-surface-200"
                aria-label="Sezioni adottante"
            >
                {tabs.map((tab) => (
                    <NavLink
                        key={tab.path}
                        to={tab.path}
                        end={tab.end}
                        className={({ isActive }) =>
                            classNames(
                                "inline-flex items-center gap-2 px-4 py-2.5 text-sm font-medium whitespace-nowrap border-b-2 -mb-px transition-colors",
                                isActive
                                    ? "border-primary-600 text-primary-700"
                                    : "border-transparent text-surface-500 hover:text-surface-800 hover:border-surface-300",
                            )
                        }
                    >
                        <FontAwesomeIcon icon={tab.icon} fixedWidth />
                        {tab.label}
                    </NavLink>
                ))}
            </nav>
            <Outlet context={{ profile }} />
        </div>
    )
}

export default AdopterProfilePage
