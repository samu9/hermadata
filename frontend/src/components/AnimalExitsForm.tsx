import { faDownload } from "@fortawesome/free-solid-svg-icons"
import { FontAwesomeIcon } from "@fortawesome/react-fontawesome"
import { zodResolver } from "@hookform/resolvers/zod"
import { Button } from "primereact/button"
import { FormProvider, useForm } from "react-hook-form"
import { useMutation } from "react-query"
import { apiService } from "../main"
import {
    animalExitsReportSchema,
    AnimalExitsReportSchema,
} from "../models/animal.schema"
import { useExitTypesQuery } from "../queries"
import ControlledCityPicker from "./forms/city/ControlledCityPicker"
import ControlledInputDate from "./forms/ControlledInputDate"
import ControlledRaceMultiSelect from "./forms/ControlledRaceMultiSelect"
import ControlledTypesMultiSelect from "./forms/ControlledTypesMultiSelect"
import { SubTitle } from "./typography"

const AnimalExitsForm = () => {
    const exitTypesQuery = useExitTypesQuery()

    const form = useForm<AnimalExitsReportSchema>({
        defaultValues: { race_ids: [], exit_types: [] },
        resolver: zodResolver(animalExitsReportSchema),
    })

    const {
        handleSubmit,
        formState: { isValid },
    } = form

    // React Query Mutation for API call
    const downloadReport = useMutation({
        mutationFn: (request: AnimalExitsReportSchema) =>
            apiService.animalExitsReport(request),
        onSuccess: (result: { url: string; filename: string }) => {
            const link = document.createElement("a")
            link.href = result.url
            link.setAttribute("download", result.filename)
            document.body.appendChild(link)
            link.click()
        },
        mutationKey: "animalDays",
    })

    // Handle form submission
    const onSubmit = async (data: AnimalExitsReportSchema) => {
        const validated = animalExitsReportSchema.parse(data)
        downloadReport.mutateAsync(validated)
    }

    return (
        <div className="bg-white rounded-xl shadow-sm border border-surface-200 p-6">
            <form onSubmit={handleSubmit(onSubmit)}>
                <SubTitle className="!mb-6">Report uscite</SubTitle>
                <FormProvider {...form}>
                    <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
                        <ControlledInputDate
                            fieldName="from_date"
                            label="Data inizio"
                        />
                        <ControlledInputDate
                            fieldName="to_date"
                            label="Data fine"
                        />
                        <ControlledRaceMultiSelect />
                        <ControlledCityPicker
                            fieldName="city_code"
                            className="w-full"
                        />
                        <div className="md:col-span-2">
                            <ControlledTypesMultiSelect
                                name="exit_types"
                                label="Tipi di uscita"
                                options={exitTypesQuery.data}
                                placeholder="Seleziona almeno un tipo"
                            />
                        </div>
                    </div>
                    <div className="mt-6 flex justify-end">
                        <Button
                            type="button"
                            onClick={handleSubmit(onSubmit)}
                            disabled={!isValid}
                            className="!bg-primary-600 !border-primary-600 hover:!bg-primary-700 gap-2"
                        >
                            <FontAwesomeIcon icon={faDownload} fixedWidth />
                            Scarica Report
                        </Button>
                    </div>
                </FormProvider>
            </form>
        </div>
    )
}

export default AnimalExitsForm
