import { NavLink } from "react-router-dom"
import { useIsMobile } from "../../hooks/useMediaQuery"
import { useSessionStorage } from "../../hooks/useSessionStorage"
import LoggedUserCard from "../LoggedUserCard"
import { FontAwesomeIcon } from "@fortawesome/react-fontawesome"
import { IconProp } from "@fortawesome/fontawesome-svg-core"
import {
    faAnglesLeft,
    faAnglesRight,
    faDatabase,
    faDog,
    faListDots,
    faPerson,
    faUserDoctor,
    faUserShield,
} from "@fortawesome/free-solid-svg-icons"
import { usePermissions } from "../../hooks/usePermissions"
import logo from "../../assets/hermadata-primary.svg"
import { useAuth } from "../../contexts/AuthContext"
import { Permission, REPORT_PERMISSIONS } from "../../constants"
import { classNames } from "primereact/utils"
import { faXmark } from "@fortawesome/free-solid-svg-icons"
type MenuElementProps = {
    to: string
    label: string
    icon?: IconProp
}
const MenuElement = (props: MenuElementProps) => (
    <NavLink
        to={props.to}
        title={props.label}
        className={({ isActive }) =>
            classNames(
                "flex items-center gap-3 px-3 py-2.5 rounded-lg transition-all duration-200 group",
                {
                    "bg-primary-600 text-white shadow-md shadow-primary-900/20":
                        isActive,
                    "text-surface-400 hover:bg-surface-800 hover:text-surface-100":
                        !isActive,
                }
            )
        }
    >
        {({ isActive }) => (
            <>
                {props.icon && (
                    <FontAwesomeIcon
                        fixedWidth
                        className={classNames("text-sm transition-colors", {
                            "text-white": isActive,
                            "text-surface-500 group-hover:text-surface-300":
                                !isActive,
                        })}
                        icon={props.icon}
                    />
                )}
                <span className="font-medium text-sm group-[.rail]/menu:sr-only">{props.label}</span>
            </>
        )}
    </NavLink>
)
type Props = {
    /** Drawer open state (mobile only). Ignored at `lg` where the menu is static. */
    isOpen?: boolean
    /** Called when the user closes the drawer (mobile only). */
    onClose?: () => void
}

const SideMenu = ({ isOpen = false, onClose }: Props) => {
    const { can } = useAuth()
    const { canAccessSuperUserFeatures } = usePermissions()
    const mobile = useIsMobile()
    const [collapsed, setCollapsed] = useSessionStorage("navigation:collapsed", false)
    const rail = !mobile && collapsed
    const toggleLabel = rail ? "Espandi menu" : "Comprimi menu"

    return (
        <div
            className={classNames(
                "group/menu h-screen shrink-0 bg-surface-900 flex flex-col border-r border-surface-800 shadow-xl",
                rail ? "rail w-[72px]" : "w-72",
                // Mobile: fixed slide-in drawer. Desktop: static, always visible.
                "fixed inset-y-0 left-0 z-40 transition-transform duration-300 lg:static lg:translate-x-0 lg:z-20",
                {
                    "translate-x-0": isOpen,
                    "-translate-x-full": !isOpen,
                }
            )}
        >
            <div className={classNames("flex items-center gap-3 py-5 mb-2", rail ? "flex-col" : "px-5")}>
                <img src={logo} className="w-8 h-8" alt="Logo" />
                <div className={rail ? "sr-only" : "font-bold text-xl text-white tracking-tight"}>
                    Hermadata
                </div>
                <button
                    type="button"
                    aria-label={toggleLabel}
                    title={toggleLabel}
                    aria-expanded={!rail}
                    onClick={() => setCollapsed(previous => !previous)}
                    className={classNames("hidden lg:block p-2 rounded-lg text-surface-300 hover:bg-surface-800 hover:text-white", !rail && "ml-auto")}
                >
                    <FontAwesomeIcon icon={rail ? faAnglesRight : faAnglesLeft} />
                </button>
                <button
                    onClick={onClose}
                    aria-label="Chiudi menu"
                    className="ml-auto lg:hidden p-2 -mr-2 rounded-lg text-surface-400 hover:text-white hover:bg-surface-800 transition-colors"
                >
                    <FontAwesomeIcon icon={faXmark} className="text-lg" />
                </button>
            </div>

            <div className={classNames("flex-1 overflow-y-auto space-y-1 custom-scrollbar", rail ? "px-3 [&_a]:justify-center" : "px-4")}>
                <div className={rail ? "sr-only" : "text-xs font-semibold text-surface-500 uppercase tracking-wider mb-2 mt-2 px-3"}>
                    Menu
                </div>

                <MenuElement to="/" label="Bacheca" icon={faListDots} />

                <MenuElement to="/animal" label="Animali" icon={faDog} />

                {can(Permission.BROWSE_ADOPTERS) && (
                    <MenuElement
                        to="/adopters"
                        label="Adottanti"
                        icon={faPerson}
                    />
                )}

                {can(Permission.BROWSE_VETS) && (
                    <MenuElement
                        to="/vets"
                        label="Veterinari"
                        icon={faUserDoctor}
                    />
                )}

                {REPORT_PERMISSIONS.some((p) => can(p)) && (
                    <MenuElement
                        to="/exports"
                        label="Estrazioni"
                        icon={faDatabase}
                    />
                )}

                {canAccessSuperUserFeatures() && (
                    <>
                        <div className={rail ? "sr-only" : "text-xs font-semibold text-surface-500 uppercase tracking-wider mb-2 mt-6 px-3"}>
                            Amministrazione
                        </div>
                        <MenuElement
                            to="/admin"
                            label="Pannello Admin"
                            icon={faUserShield}
                        />
                    </>
                )}
            </div>

            <div className="p-4 border-t border-surface-800 bg-surface-900">
                <LoggedUserCard compact={rail} />
            </div>
        </div>
    )
}

export default SideMenu
