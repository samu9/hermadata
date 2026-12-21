import {
    faCopy,
    faEnvelope,
    faFile,
    faHome,
    faLocationDot,
    faPencil,
    faPhone,
    faSyringe,
    faUserDoctor,
    IconDefinition,
} from "@fortawesome/free-solid-svg-icons"
import { FontAwesomeIcon } from "@fortawesome/react-fontawesome"
import { Button } from "primereact/button"
import { ProgressSpinner } from "primereact/progressspinner"
import { classNames } from "primereact/utils"
import { NavLink, Outlet, useNavigate, useParams } from "react-router-dom"
import {
    contactName,
    formatEuro,
    vetInitials,
} from "../components/vet/profile/vetUtils"
import { Permission } from "../constants"
import { useAuth } from "../contexts/AuthContext"
import { VetProfile } from "../models/vet.schema"
import { useVetProfileQuery } from "../queries"
import { toastService } from "../services/toast"

type Tab = { label: string; path: string; icon: IconDefinition; end?: boolean }

const buildTabs = (can: (code: string) => boolean): Tab[] => {
    const tabs: Tab[] = [
        { label: "Panoramica", path: "", icon: faHome, end: true },
        { label: "Documenti", path: "docs", icon: faFile },
    ]
    can(Permission.BROWSE_HEALTH_ACTIVITY) &&
        tabs.push({ label: "Eventi sanitari", path: "health", icon: faSyringe })
    can(Permission.EDIT_VET) &&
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

const ProfileHeader = ({ profile }: { profile: VetProfile }) => {
    const copyFiscalCode = async () => {
        try {
            await navigator.clipboard.writeText(profile.fiscal_code)
            toastService.showSuccess("Partita IVA copiata")
        } catch {
            toastService.showError("Impossibile copiare la partita IVA")
        }
    }

    const city = profile.city_name
        ? `${profile.city_name}${profile.province ? ` (${profile.province})` : ""}`
        : null
    const contact = contactName(profile)

    return (
        <div className="bg-white rounded-xl shadow-sm border border-surface-200 p-5">
            <div className="flex flex-col lg:flex-row lg:items-center gap-5">
                <div className="flex items-center gap-4 flex-1 min-w-0">
                    <div className="flex-shrink-0 w-16 h-16 rounded-full bg-primary-100 text-primary-700 flex items-center justify-center text-2xl font-bold">
                        {vetInitials(profile.business_name)}
                    </div>
                    <div className="min-w-0 space-y-1">
                        <h1 className="text-2xl font-bold text-surface-900 tracking-tight truncate">
                            {profile.business_name}
                        </h1>
                        <div className="flex flex-wrap items-center gap-x-4 gap-y-1">
                            <button
                                type="button"
                                onClick={copyFiscalCode}
                                title="Copia partita IVA"
                                className="inline-flex items-center gap-2 font-mono text-sm text-surface-600 hover:text-primary-700"
                            >
                                {profile.fiscal_code}
                                <FontAwesomeIcon
                                    icon={faCopy}
                                    className="text-xs text-surface-400"
                                />
                            </button>
                            {contact && (
                                <span className="inline-flex items-center gap-1.5 text-sm text-surface-600">
                                    <FontAwesomeIcon
                                        icon={faUserDoctor}
                                        className="text-surface-400"
                                    />
                                    {contact}
                                </span>
                            )}
                        </div>
                        <div className="flex flex-wrap items-center gap-x-4 gap-y-1 text-sm text-surface-600">
                            {profile.phone && (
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
                            )}
                            {profile.email && (
                                <a
                                    href={`mailto:${profile.email}`}
                                    className="inline-flex items-center gap-1.5 hover:text-primary-700"
                                >
                                    <FontAwesomeIcon
                                        icon={faEnvelope}
                                        className="text-surface-400"
                                    />
                                    {profile.email}
                                </a>
                            )}
                            {city && (
                                <span className="inline-flex items-center gap-1.5">
                                    <FontAwesomeIcon
                                        icon={faLocationDot}
                                        className="text-surface-400"
                                    />
                                    {city}
                                </span>
                            )}
                        </div>
                    </div>
                </div>
                <div className="flex flex-wrap gap-2">
                    <Stat label="Documenti" value={profile.documents_count} />
                    <Stat label="Fatture" value={profile.invoices_count} />
                    <Stat
                        label="Totale fatture"
                        value={formatEuro(profile.invoices_total) ?? "-"}
                        accent={profile.invoices_total > 0}
                    />
                </div>
            </div>
        </div>
    )
}

const VetProfilePage = () => {
    const { id } = useParams()
    const vetId = Number(id)
    const navigate = useNavigate()
    const { can } = useAuth()
    const profileQuery = useVetProfileQuery(vetId)
    const tabs = buildTabs(can)

    const backButton = (
        <Button
            icon="pi pi-arrow-left"
            label="Veterinari"
            text
            size="small"
            onClick={() => navigate("/vets")}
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
                        icon={faUserDoctor}
                        className="text-4xl text-surface-300"
                    />
                    <span>Veterinario non trovato</span>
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
                aria-label="Sezioni veterinario"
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

export default VetProfilePage
