import { zodResolver } from "@hookform/resolvers/zod"
import { Button } from "primereact/button"
import { FormProvider, useForm } from "react-hook-form"
import { useMutation, useQueryClient } from "react-query"
import { apiService } from "../../main"
import {
    Animal,
    AnimalCompleteEntry,
    animalCompleteEntrySchema,
} from "../../models/animal.schema"
import ControlledInputDate from "../forms/ControlledInputDate"
import { useLoader } from "../../contexts/Loader"
import { useAnimalEntriesQuery } from "../../queries"
import { findLaterStays, formatDayKey } from "../../utils/pastStay"
import PastStayAlert from "./PastStayAlert"

type Props = {
    animal_id: string
    onComplete: () => void
}
const AnimalCompleteEntryForm = (props: Props) => {
    const form = useForm<AnimalCompleteEntry>({
        resolver: zodResolver(animalCompleteEntrySchema),
    })

    const queryClient = useQueryClient()
    const { startLoading, stopLoading } = useLoader()

    const completeEntryMutation = useMutation({
        mutationFn: (data: AnimalCompleteEntry) =>
            apiService.completeAnimalEntry(props.animal_id, data),
        mutationKey: ["complete-animal-entry"],
        onMutate: () => {
            // Start loading before the mutation is executed
            startLoading()
        },
        onSettled: () => {
            // Optionally, ensure loading stops regardless of success or error
            stopLoading()
        },
        onSuccess: (data, variables) => {
            queryClient.invalidateQueries(["animal-entries", props.animal_id])
            queryClient.setQueryData(
                ["animal", props.animal_id],
                //@ts-ignore: types Updater and Animal are not compatible
                (old: Animal) => ({
                    ...old,
                    entry_date: variables.entry_date,
                })
            )

            props.onComplete()
        },
    })
    const onSubmit = (data: AnimalCompleteEntry) => {
        completeEntryMutation.mutate(data)
    }
    const { handleSubmit, watch } = form
    const entriesQuery = useAnimalEntriesQuery(props.animal_id)
    const laterStays = findLaterStays(entriesQuery.data, watch("entry_date"))
    return (
        <div className="">
            <FormProvider {...form}>
                <form
                    onSubmit={handleSubmit(onSubmit)}
                    className="flex flex-col gap-4 items-start"
                >
                    <ControlledInputDate<AnimalCompleteEntry>
                        fieldName="entry_date"
                        label="Data ingresso"
                        className="w-48"
                    />

                    {laterStays && (
                        <PastStayAlert title="Stai inserendo una permanenza passata">
                            La data è precedente alla permanenza del{" "}
                            {formatDayKey(laterStays.latest)}, che resterà la
                            permanenza attuale dell'animale. Dopo aver
                            registrato l'uscita di questa permanenza la scheda
                            tornerà a mostrare quella attuale.
                        </PastStayAlert>
                    )}

                    <Button severity="warning">Conferma</Button>
                </form>
            </FormProvider>
        </div>
    )
}

export default AnimalCompleteEntryForm
