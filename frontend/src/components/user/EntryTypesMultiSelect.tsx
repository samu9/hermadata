import { MultiSelect } from "primereact/multiselect"
import { useEntryTypesQuery } from "../../queries"

/** Picker of the entry types a user is bound to (empty = all). */
const EntryTypesMultiSelect = (props: {
    id?: string
    value: string[]
    onChange: (value: string[]) => void
    className?: string
}) => {
    const entryTypesQuery = useEntryTypesQuery()

    return (
        <MultiSelect
            inputId={props.id}
            value={props.value}
            onChange={(event) => props.onChange(event.value)}
            options={entryTypesQuery.data}
            optionLabel="label"
            optionValue="id"
            placeholder="Tutti i tipi di ingresso"
            display="chip"
            className={props.className}
        />
    )
}

export default EntryTypesMultiSelect
