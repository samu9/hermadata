import { parseISO } from "date-fns"
import { classNames } from "primereact/utils"
import { Controller, FieldValues, useFormContext } from "react-hook-form"
import { InputLabel } from "../typography"
import { Calendar } from "primereact/calendar"
import { ControlledInputProps } from "./ControlledInputProps"
import FieldError from "./FieldError"

type Props<T extends FieldValues> = ControlledInputProps<T> & {
    label: string
    disabled?: boolean
}

const ControlledInputDate = <T extends FieldValues>(props: Props<T>) => {
    const form = useFormContext<T>()

    const { control } = form
    return (
        <Controller
            name={props.fieldName}
            control={control}
            rules={{}}
            render={({ field, fieldState }) => (
                <>
                    {/* <label
                        htmlFor={field.name}
                        className={classNames({
                            // "p-error": errors.name,
                        })}
                    ></label> */}
                    <div className={props.className}>
                        <InputLabel htmlFor={field.name}>
                            {props.label}
                        </InputLabel>
                        <Calendar
                            inputId={field.name}
                            value={
                                typeof field.value === "string"
                                    ? parseISO(field.value)
                                    : field.value ?? null
                            }
                            onChange={field.onChange}
                            dateFormat="dd/mm/yy"
                            className="w-full"
                            inputClassName={classNames({
                                "p-invalid": fieldState.error,
                            })}
                        />
                        <FieldError error={fieldState.error} />
                    </div>
                    {/* {getFormErrorMessage(field.name)} */}
                </>
            )}
            disabled={props.disabled}
        />
    )
}

export default ControlledInputDate
