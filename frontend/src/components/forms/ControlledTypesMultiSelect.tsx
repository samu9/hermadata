import { MultiSelect } from "primereact/multiselect"
import { useId } from "react"
import { Controller, useFormContext } from "react-hook-form"
import LabelWithActions from "./LabelWithActions"

/** Multi-select of entry/exit types with "Tutti" / "Nessuno" quick links. */
const ControlledTypesMultiSelect = (props: {
    name: string
    label: string
    options?: { id: string; label: string }[]
    placeholder?: string
}) => {
    const { control } = useFormContext<Record<string, string[]>>()
    const inputId = useId()
    return (
        <Controller
            name={props.name}
            control={control}
            render={({ field }) => (
                <div>
                    <LabelWithActions
                        htmlFor={inputId}
                        label={props.label}
                        actions={[
                            {
                                label: "Tutti",
                                onClick: () =>
                                    field.onChange(
                                        (props.options ?? []).map((o) => o.id),
                                    ),
                                disabled:
                                    !props.options?.length ||
                                    field.value.length === props.options.length,
                            },
                            {
                                label: "Nessuno",
                                onClick: () => field.onChange([]),
                                disabled: field.value.length === 0,
                            },
                        ]}
                    />
                    <MultiSelect
                        inputId={inputId}
                        value={field.value}
                        onChange={(event) => field.onChange(event.value)}
                        onBlur={field.onBlur}
                        options={props.options}
                        optionLabel="label"
                        optionValue="id"
                        placeholder={props.placeholder}
                        display="chip"
                        className="w-full"
                    />
                </div>
            )}
        />
    )
}

export default ControlledTypesMultiSelect
