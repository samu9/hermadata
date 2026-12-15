import {
    faCircleCheck,
    faCircleDot,
    faRightFromBracket,
    faRightToBracket,
    faRotate,
    faRotateLeft,
    faTrash,
    faUserPen,
    faUserPlus,
    IconDefinition,
} from "@fortawesome/free-solid-svg-icons"
import { FontAwesomeIcon } from "@fortawesome/react-fontawesome"
import { ProgressSpinner } from "primereact/progressspinner"
import { classNames } from "primereact/utils"
import { Link } from "react-router-dom"
import { useAdopterActivityQuery, useDocKindsQuery } from "../../../queries"
import { useExitTypesMap } from "../../../hooks/useMaps"
import { AdopterActivity } from "../../../models/adopter.schema"
import {
    EmptyState,
} from "./shared"
import {
    formatDate,
    formatDateTime,
    useAdopterProfileContext,
} from "./profileUtils"

type EventStyle = { icon: IconDefinition; color: string }

// Keys: activity kind, or the animal event code (backend AnimalEvent)
const EVENT_STYLES: Record<string, EventStyle> = {
    adopter_created: { icon: faUserPlus, color: "bg-primary-100 text-primary-700" },
    adopter_updated: { icon: faUserPen, color: "bg-surface-100 text-surface-600" },
    EX: { icon: faRightFromBracket, color: "bg-green-100 text-green-700" },
    TC: { icon: faCircleCheck, color: "bg-green-100 text-green-700" },
    TU: { icon: faRotateLeft, color: "bg-amber-100 text-amber-700" },
    NE: { icon: faRightToBracket, color: "bg-amber-100 text-amber-700" },
    ED: { icon: faTrash, color: "bg-red-100 text-red-700" },
    DR: { icon: faRotate, color: "bg-blue-100 text-blue-700" },
}

const DEFAULT_STYLE: EventStyle = {
    icon: faCircleDot,
    color: "bg-surface-100 text-surface-600",
}

const styleOf = (activity: AdopterActivity) =>
    EVENT_STYLES[
        activity.kind === "animal_event"
            ? activity.event_code ?? ""
            : activity.kind
    ] ?? DEFAULT_STYLE

/** One-line summary of the event data worth showing. */
const useDetails = () => {
    const exitTypesMap = useExitTypesMap()
    const docKindsQuery = useDocKindsQuery()

    return (activity: AdopterActivity): string | null => {
        const data = activity.data ?? {}
        switch (activity.event_code) {
            case "EX": {
                const parts = [
                    exitTypesMap?.[data.exit_type] ?? data.exit_type,
                    data.exit_date && `il ${formatDate(data.exit_date)}`,
                ].filter(Boolean)
                return parts.length ? parts.join(" ") : null
            }
            case "TC":
                return data.confirmation_date
                    ? `Confermata il ${formatDate(data.confirmation_date)}`
                    : null
            case "DR": {
                const kind = docKindsQuery.data?.find(
                    (k) => k.code === data.document_kind_code,
                )
                return kind?.name ?? data.document_kind_code ?? null
            }
            default:
                return null
        }
    }
}

const AdopterActivityTimeline = () => {
    const { profile } = useAdopterProfileContext()
    const activityQuery = useAdopterActivityQuery(profile.id)
    const details = useDetails()

    if (activityQuery.isLoading) {
        return (
            <div className="flex justify-center py-12">
                <ProgressSpinner />
            </div>
        )
    }

    const activities = activityQuery.data ?? []
    if (activities.length === 0) {
        return <EmptyState icon="pi-history" message="Nessuna attività" />
    }

    return (
        <div className="bg-white rounded-xl shadow-sm border border-surface-200 p-5">
            <ol className="relative">
                {activities.map((activity, index) => {
                    const style = styleOf(activity)
                    const detail = details(activity)
                    const isLast = index === activities.length - 1
                    return (
                        <li
                            key={`${activity.kind}-${activity.event_code}-${activity.created_at}-${index}`}
                            className="relative flex gap-4 pb-6 last:pb-0"
                        >
                            {!isLast && (
                                <span
                                    aria-hidden
                                    className="absolute left-[1.125rem] top-10 bottom-0 w-px bg-surface-200"
                                />
                            )}
                            <div
                                className={classNames(
                                    "flex-shrink-0 w-9 h-9 rounded-full flex items-center justify-center",
                                    style.color,
                                )}
                            >
                                <FontAwesomeIcon icon={style.icon} />
                            </div>
                            <div className="flex-1 min-w-0 pt-1">
                                <div className="flex flex-wrap items-baseline justify-between gap-x-4 gap-y-1">
                                    <div className="font-medium text-surface-900">
                                        {activity.description}
                                        {activity.animal_id && (
                                            <>
                                                {" · "}
                                                <Link
                                                    to={`/animal/${activity.animal_id}/overview`}
                                                    className="text-primary-700 hover:underline"
                                                >
                                                    {activity.animal_name ||
                                                        activity.animal_code}
                                                </Link>
                                            </>
                                        )}
                                    </div>
                                    <time
                                        dateTime={activity.created_at}
                                        className="text-xs text-surface-500 whitespace-nowrap"
                                    >
                                        {formatDateTime(activity.created_at)}
                                    </time>
                                </div>
                                {detail && (
                                    <div className="text-sm text-surface-600">
                                        {detail}
                                    </div>
                                )}
                                {activity.user_name && (
                                    <div className="text-xs text-surface-400 mt-0.5">
                                        da {activity.user_name}
                                    </div>
                                )}
                            </div>
                        </li>
                    )
                })}
            </ol>
        </div>
    )
}

export default AdopterActivityTimeline
