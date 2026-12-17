import { InputNumber } from "primereact/inputnumber"
import { classNames } from "primereact/utils"
import { Controller, FieldValues, useFormContext } from "react-hook-form"
import { InputLabel } from "../typography"
import { ControlledInputProps } from "./ControlledInputProps"
import FieldError from "./FieldError"

type Props<T extends FieldValues> = ControlledInputProps<T> & {
    label: string
    /** Shows the value as an amount in this currency (e.g. "EUR"). */
    currency?: string
    min?: number
}

const ControlledInputNumber = <T extends FieldValues>(props: Props<T>) => {
    const { control } = useFormContext<T>()

    return (
        <Controller
            name={props.fieldName}
            control={control}
            render={({ field, fieldState }) => (
                <div className={props.className}>
                    <InputLabel htmlFor={field.name} disabled={props.disabled}>
                        {props.label}
                    </InputLabel>
                    <InputNumber
                        inputId={field.name}
                        inputRef={field.ref}
                        value={field.value ?? null}
                        onValueChange={(e) => field.onChange(e.value ?? null)}
                        onBlur={field.onBlur}
                        mode={props.currency ? "currency" : "decimal"}
                        currency={props.currency}
                        locale="it-IT"
                        min={props.min}
                        minFractionDigits={props.currency ? 2 : undefined}
                        maxFractionDigits={2}
                        disabled={props.disabled}
                        className="w-full"
                        inputClassName={classNames("p-inputtext-sm w-full", {
                            "p-invalid": fieldState.error,
                        })}
                    />
                    <FieldError error={fieldState.error} />
                </div>
            )}
        />
    )
}

export default ControlledInputNumber
