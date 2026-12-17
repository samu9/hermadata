import { zodResolver } from "@hookform/resolvers/zod"
import { Button } from "primereact/button"
import { FormProvider, useForm } from "react-hook-form"
import { useMutation, useQueryClient } from "react-query"
import { apiService } from "../../main"
import { NewVet, newVetSchema, Vet } from "../../models/vet.schema"
import { toastService } from "../../services/toast"
import ControlledCityPicker from "../forms/city/ControlledCityPicker"
import ControlledInputText from "../forms/ControlledInputText"
import ControlledTextarea from "../forms/ControlledTextarea"

type Props = {
    /** Edits this vet; creates a new one when missing. */
    vet?: Vet
    onSaved?: (result: Vet) => void
}

const toFormValues = (vet?: Vet): Partial<NewVet> => ({
    business_name: vet?.business_name ?? "",
    fiscal_code: vet?.fiscal_code ?? "",
    name: vet?.name ?? "",
    surname: vet?.surname ?? "",
    phone: vet?.phone ?? "",
    email: vet?.email ?? "",
    address: vet?.address ?? "",
    city_code: vet?.city_code ?? null,
    notes: vet?.notes ?? "",
})

const VetForm = ({ vet, onSaved }: Props) => {
    const form = useForm<NewVet>({
        resolver: zodResolver(newVetSchema),
        defaultValues: toFormValues(vet),
    })
    const queryClient = useQueryClient()

    const mutation = useMutation({
        mutationKey: vet ? ["update-vet", vet.id] : "new-vet",
        mutationFn: (data: NewVet) =>
            vet ? apiService.updateVet(vet.id, data) : apiService.newVet(data),
        onSuccess: (saved) => {
            queryClient.invalidateQueries({ queryKey: ["vet-search"] })
            if (vet) {
                queryClient.invalidateQueries({ queryKey: ["vet", vet.id] })
                queryClient.invalidateQueries({
                    queryKey: ["vet-profile", vet.id],
                })
                toastService.showSuccess("Veterinario aggiornato")
            } else {
                form.reset(toFormValues())
            }
            onSaved?.(saved)
        },
    })

    return (
        <FormProvider {...form}>
            <form
                onSubmit={form.handleSubmit((data) => mutation.mutate(data))}
                className="flex flex-col gap-3 items-start w-full max-w-3xl"
            >
                <div className="grid grid-cols-1 sm:grid-cols-2 gap-3 w-full">
                    <ControlledInputText<NewVet>
                        fieldName="business_name"
                        label="Ragione sociale"
                        maxLength={100}
                    />
                    <ControlledInputText<NewVet>
                        fieldName="fiscal_code"
                        label="Partita IVA / Codice fiscale"
                        uppercase
                        maxLength={16}
                    />
                    <ControlledInputText<NewVet>
                        fieldName="name"
                        label="Nome referente"
                    />
                    <ControlledInputText<NewVet>
                        fieldName="surname"
                        label="Cognome referente"
                    />
                    <ControlledInputText<NewVet>
                        fieldName="phone"
                        label="Telefono"
                        maxLength={20}
                    />
                    <ControlledInputText<NewVet>
                        fieldName="email"
                        label="Email"
                    />
                    <div className="sm:col-span-2">
                        <ControlledInputText<NewVet>
                            fieldName="address"
                            label="Indirizzo"
                        />
                    </div>
                </div>
                <ControlledCityPicker<NewVet>
                    provinciaLabel="Provincia"
                    comuneLabel="Comune"
                    fieldName="city_code"
                    className="w-64"
                />
                <ControlledTextarea<NewVet>
                    fieldName="notes"
                    label="Note"
                    className="w-full"
                />
                <Button
                    label={vet ? "Salva modifiche" : "Salva"}
                    icon="pi pi-check"
                    size="small"
                    loading={mutation.isLoading}
                    className="!bg-primary-600 !border-primary-600 hover:!bg-primary-700"
                />
            </form>
        </FormProvider>
    )
}

export default VetForm
