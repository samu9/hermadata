import { faCheckCircle } from "@fortawesome/free-solid-svg-icons"
import { FontAwesomeIcon } from "@fortawesome/react-fontawesome"
import { zodResolver } from "@hookform/resolvers/zod"
import { Button } from "primereact/button"
import { FileUpload, FileUploadHandlerEvent } from "primereact/fileupload"
import { SelectButton } from "primereact/selectbutton"
import { useRef, useState } from "react"
import { Controller, FormProvider, useForm } from "react-hook-form"
import { useMutation, useQueryClient } from "react-query"
import { apiService } from "../../../main"
import {
    NewVetDocument,
    NewVetDocumentForm,
    newVetDocumentSchema,
    VET_DOCUMENT_KIND_OPTIONS,
    VetDocument,
} from "../../../models/vet.schema"
import { toastService } from "../../../services/toast"
import ControlledInputDate from "../../forms/ControlledInputDate"
import ControlledInputNumber from "../../forms/ControlledInputNumber"
import ControlledInputText from "../../forms/ControlledInputText"
import FieldError from "../../forms/FieldError"
import { InputLabel } from "../../typography"

type Props = {
    vetId: number
    onSaved?: (doc: VetDocument) => void
}

const ACCEPTED_FILES = "application/pdf,image/*"

const VetDocumentUploadForm = ({ vetId, onSaved }: Props) => {
    const form = useForm<NewVetDocumentForm, unknown, NewVetDocument>({
        resolver: zodResolver(newVetDocumentSchema),
        defaultValues: {
            kind: "F",
            document_date: new Date(),
            amount: null,
            causal: "",
            description: "",
        },
    })
    const { control, handleSubmit, setValue, watch, formState } = form
    const kind = watch("kind")
    const [filename, setFilename] = useState<string | null>(null)
    const fileUpload = useRef<FileUpload>(null)
    const queryClient = useQueryClient()

    const uploadFileMutation = useMutation({
        mutationFn: (file: File) => apiService.uploadDoc(file),
        onSuccess: (documentId, file) => {
            setValue("document_id", documentId, { shouldValidate: true })
            setFilename(file.name)
        },
        onError: () => toastService.showError("Upload del file fallito"),
        onSettled: () => fileUpload.current?.clear(),
    })

    const saveMutation = useMutation({
        mutationFn: (data: NewVetDocument) =>
            apiService.newVetDocument(vetId, data),
        onSuccess: (doc) => {
            queryClient.invalidateQueries({ queryKey: ["vet-documents", vetId] })
            queryClient.invalidateQueries({ queryKey: ["vet-profile", vetId] })
            queryClient.invalidateQueries({ queryKey: ["vet-search"] })
            toastService.showSuccess("Documento caricato")
            onSaved?.(doc)
        },
    })

    const onUpload = (event: FileUploadHandlerEvent) =>
        uploadFileMutation.mutate(event.files[0])

    return (
        <FormProvider {...form}>
            <form
                onSubmit={handleSubmit((data) => saveMutation.mutate(data))}
                className="flex flex-col gap-4 w-full sm:w-[28rem]"
            >
                <div>
                    <InputLabel htmlFor="kind">Tipo di documento</InputLabel>
                    <Controller
                        name="kind"
                        control={control}
                        render={({ field }) => (
                            <SelectButton
                                id="kind"
                                value={field.value}
                                // Keep a selection: clicking the active option
                                // would otherwise clear it
                                onChange={(e) => e.value && field.onChange(e.value)}
                                options={VET_DOCUMENT_KIND_OPTIONS}
                                optionLabel="name"
                                optionValue="id"
                                allowEmpty={false}
                            />
                        )}
                    />
                </div>

                <div>
                    <InputLabel htmlFor="document_file">File</InputLabel>
                    <div className="flex items-center gap-3">
                        <FileUpload
                            ref={fileUpload}
                            name="document_file"
                            mode="basic"
                            auto
                            customUpload
                            uploadHandler={onUpload}
                            accept={ACCEPTED_FILES}
                            chooseLabel={
                                filename ? "Sostituisci file" : "Seleziona file"
                            }
                            disabled={uploadFileMutation.isLoading}
                        />
                        {uploadFileMutation.isLoading && (
                            <i className="pi pi-spin pi-spinner text-surface-500" />
                        )}
                        {filename && !uploadFileMutation.isLoading && (
                            <span className="inline-flex items-center gap-2 text-sm text-surface-700 min-w-0">
                                <FontAwesomeIcon
                                    icon={faCheckCircle}
                                    className="text-green-500"
                                />
                                <span className="truncate">{filename}</span>
                            </span>
                        )}
                    </div>
                    <FieldError error={formState.errors.document_id} />
                </div>

                <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                    <ControlledInputDate<NewVetDocumentForm>
                        fieldName="document_date"
                        label={kind === "F" ? "Data fattura" : "Data"}
                    />
                    {kind === "F" && (
                        <ControlledInputNumber<NewVetDocumentForm>
                            fieldName="amount"
                            label="Importo"
                            currency="EUR"
                            min={0}
                        />
                    )}
                </div>
                {kind === "F" && (
                    <ControlledInputText<NewVetDocumentForm>
                        fieldName="causal"
                        label="Causale"
                        maxLength={255}
                    />
                )}
                <ControlledInputText<NewVetDocumentForm>
                    fieldName="description"
                    label="Descrizione (facoltativa)"
                    maxLength={255}
                />

                <div className="flex justify-end">
                    <Button
                        type="submit"
                        label="Salva documento"
                        icon="pi pi-check"
                        size="small"
                        loading={saveMutation.isLoading}
                        disabled={uploadFileMutation.isLoading}
                        className="!bg-primary-600 !border-primary-600 hover:!bg-primary-700"
                    />
                </div>
            </form>
        </FormProvider>
    )
}

export default VetDocumentUploadForm
