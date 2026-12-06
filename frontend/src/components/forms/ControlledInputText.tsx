import { InputText } from "primereact/inputtext"
import { classNames } from "primereact/utils"
import { Controller, FieldValues, useFormContext } from "react-hook-form"
import { InputLabel } from "../typography"
import { ControlledInputProps } from "./ControlledInputProps"
import FieldError from "./FieldError"

type Props<T extends FieldValues> = ControlledInputProps<T> & {
    label: string
    uppercase?: boolean
    maxLength?: number
}

const ControlledInputText = <T extends FieldValues>(props: Props<T>) => {
    const form = useFormContext<T>()

    const { control, register } = form
    return (
        <Controller
            name={props.fieldName}
            control={control}
            // rules={{ required: "Name - Surname is required." }}
            render={({ field, fieldState }) => (
                <>
                    {/* <label
                        htmlFor={field.name}
                        className={classNames({
                            // "p-error": errors.name,
                        })}
                    ></label> */}
                    <div className={props.className}>
                        <InputLabel
                            htmlFor={field.name}
                            disabled={props.disabled}
                        >
                            {props.label}
                        </InputLabel>
                        <InputText
                            id={field.name}
                            maxLength={props.maxLength}
                            className={classNames("p-inputtext-sm w-full", {
                                "p-invalid": fieldState.error,
                                uppercase: props.uppercase,
                            })}
                            {...register(props.fieldName, {
                                setValueAs: (v: unknown) =>
                                    typeof v === "string" ? v.trim() : v,
                            })}
                            disabled={props.disabled}
                        />
                        <FieldError error={fieldState.error} />
                    </div>
                    {/* {getFormErrorMessage(field.name)} */}
                </>
            )}
        />
    )
}

export default ControlledInputText
