import { useMemo } from "react"
import { useAuth } from "../contexts/AuthContext"
import { useEntryTypesQuery } from "../queries"

/** Entry types the current user can work with: the ones they are bound
 * to, or all of them when they are not bound to any. */
export const useAllowedEntryTypes = () => {
    const entryTypesQuery = useEntryTypesQuery()
    const { user } = useAuth()

    return useMemo(() => {
        const allowed = user?.entry_types?.length
            ? new Set(user.entry_types)
            : null
        return (entryTypesQuery.data ?? []).filter(
            (t) => !allowed || allowed.has(t.id),
        )
    }, [entryTypesQuery.data, user?.entry_types])
}
