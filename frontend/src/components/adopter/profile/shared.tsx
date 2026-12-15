import { Tag, TagProps } from "primereact/tag"
import { ReactNode } from "react"
import cat from "../../../assets/cat.svg"
import dog from "../../../assets/dog.svg"
import { AdoptionStatus } from "../../../models/adopter.schema"

const STATUS_TAG: Record<AdoptionStatus, TagProps> = {
    active: { value: "In corso", severity: "success" },
    returned: { value: "Rientrato", severity: "warning" },
    cancelled: {
        value: "Annullata",
        className: "!bg-surface-200 !text-surface-700",
    },
}

export const AdoptionStatusTag = ({ status }: { status: AdoptionStatus }) => (
    <Tag {...STATUS_TAG[status]} />
)

export const RaceIcon = ({
    raceId,
    className = "w-10 h-10",
}: {
    raceId: string
    className?: string
}) => (
    <div
        className={`flex-shrink-0 rounded-full bg-surface-100 flex items-center justify-center ${className}`}
    >
        <img
            src={raceId === "G" ? cat : dog}
            alt={raceId === "G" ? "Gatto" : "Cane"}
            className="w-3/5 h-3/5"
        />
    </div>
)

export const SectionCard = ({
    title,
    action,
    children,
}: {
    title: string
    action?: ReactNode
    children: ReactNode
}) => (
    <section className="bg-white rounded-xl shadow-sm border border-surface-200">
        <header className="flex items-center justify-between gap-2 px-5 py-3 border-b border-surface-100">
            <h2 className="text-sm font-semibold uppercase tracking-wider text-surface-500">
                {title}
            </h2>
            {action}
        </header>
        <div className="p-5">{children}</div>
    </section>
)

export const EmptyState = ({
    icon,
    message,
}: {
    icon: string
    message: string
}) => (
    <div className="flex flex-col items-center justify-center gap-2 py-12 text-surface-400">
        <i className={`pi ${icon} text-3xl`} />
        <span className="text-sm">{message}</span>
    </div>
)
