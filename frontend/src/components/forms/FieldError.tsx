import { FieldError as RHFFieldError } from "react-hook-form"

/** Validation message shown under a controlled input. */
const FieldError = ({ error }: { error?: RHFFieldError | string }) => {
    const message = typeof error === "string" ? error : error?.message
    if (!message) return null
    return <span className="text-xs text-red-500">{message}</span>
}

export default FieldError
