export type QuickAction = {
    label: string
    onClick: () => void
    disabled?: boolean
    title?: string
}

/** Field label with quick selection links on the right. */
const LabelWithActions = (props: {
    htmlFor: string
    label: string
    actions: QuickAction[]
}) => (
    <div className="flex items-end justify-between gap-3 mb-1">
        <label
            className="text-sm font-medium text-surface-700"
            htmlFor={props.htmlFor}
        >
            {props.label}
        </label>
        <div className="flex gap-3 text-xs">
            {props.actions.map((action) => (
                <button
                    key={action.label}
                    type="button"
                    onClick={action.onClick}
                    disabled={action.disabled}
                    title={action.title}
                    className="text-primary-600 hover:underline disabled:text-surface-400 disabled:no-underline disabled:cursor-not-allowed"
                >
                    {action.label}
                </button>
            ))}
        </div>
    </div>
)

export default LabelWithActions
