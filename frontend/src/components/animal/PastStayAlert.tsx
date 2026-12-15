import { faClockRotateLeft } from "@fortawesome/free-solid-svg-icons"
import { FontAwesomeIcon } from "@fortawesome/react-fontawesome"
import { classNames } from "primereact/utils"

type Props = {
    title: string
    className?: string
    children: React.ReactNode
}

/** Warns that the stay being entered is a past one, not the current one. */
const PastStayAlert = ({ title, className, children }: Props) => (
    <div
        role="alert"
        className={classNames(
            "flex gap-3 rounded-lg px-4 py-3 border bg-orange-50 border-orange-300 text-orange-900",
            className,
        )}
    >
        <FontAwesomeIcon
            icon={faClockRotateLeft}
            className="mt-0.5 shrink-0 text-orange-500"
        />
        <div className="flex flex-col gap-1 min-w-0">
            <span className="font-semibold text-sm">{title}</span>
            <p className="text-sm">{children}</p>
        </div>
    </div>
)

export default PastStayAlert
