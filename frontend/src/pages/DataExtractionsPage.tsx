import AnimalDaysForm from "../components/AnimalDaysForm"
import AnimalEntriesForm from "../components/AnimalEntriesForm"
import AnimalExitsForm from "../components/AnimalExitsForm"
import AnimalOverviewReportForm from "../components/AnimalOverviewReportForm"
import { Permission, REPORT_PERMISSIONS } from "../constants"
import { useAuth } from "../contexts/AuthContext"

const DataExtractionsPage = () => {
    const { can } = useAuth()

    if (!REPORT_PERMISSIONS.some((p) => can(p))) {
        return (
            <p className="text-surface-500">
                Non hai i permessi per scaricare nessun report.
            </p>
        )
    }

    return (
        <div className="flex flex-col gap-5">
            {can(Permission.DOWNLOAD_SUMMARY) && <AnimalOverviewReportForm />}
            {can(Permission.DOWNLOAD_DAYS_REPORT) && <AnimalDaysForm />}
            {can(Permission.DOWNLOAD_ENTRIES_REPORT) && <AnimalEntriesForm />}
            {can(Permission.DOWNLOAD_EXITS_REPORT) && <AnimalExitsForm />}
        </div>
    )
}

export default DataExtractionsPage
