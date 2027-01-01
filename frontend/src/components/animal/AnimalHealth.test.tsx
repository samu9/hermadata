import { fireEvent, render, screen, waitFor } from "@testing-library/react"
import { addLocale, localeOptions } from "primereact/api"
import { expect, it, vi } from "vitest"
import { apiService } from "../../main"
import AnimalHealth from "./AnimalHealth"

vi.mock("./AnimalHealthActivities", () => ({ default: () => null }))
const save = vi.hoisted(() => vi.fn())
vi.mock("react-router-dom", () => ({ useParams: () => ({ id: "2" }) }))
vi.mock("../../contexts/AuthContext", () => ({ useAuth: () => ({ user: {}, can: () => true }) }))
vi.mock("../../queries", () => ({
    useCreateTherapyMutation: () => ({}),
    useEndTherapyMutation: () => ({}),
    useDeleteTherapyMutation: () => ({}),
    useUpdateTherapyMutation: () => ({ mutateAsync: save }),
    useTherapiesQuery: () => ({
        data: [{
            id: 8,
            start_date: "2020-05-01",
            end_date: "2020-05-10",
            description: "Original notes",
            prescription_document_id: 3,
            transport_document_id: 4,
        }],
    }),
}))

it("edits a past therapy and applies attachment changes only on save", async () => {
    addLocale("it", localeOptions("en"))
    const upload = vi.spyOn(apiService, "uploadDoc").mockResolvedValue(7)
    render(<AnimalHealth />)
    fireEvent.click(screen.getByText("Modifica"))
    fireEvent.change(await screen.findByDisplayValue("Original notes"), {
        target: { value: "Updated notes" },
    })
    fireEvent.click(screen.getAllByText("Rimuovi")[0])
    const file = new File(["test"], "test.pdf", { type: "application/pdf" })
    fireEvent.change(screen.getByLabelText("Documento di trasporto"), {
        target: { files: [file] },
    })
    expect(upload).not.toHaveBeenCalled()
    fireEvent.click(screen.getByText("Salva terapia"))
    await waitFor(() => expect(save).toHaveBeenCalledWith({
        id: 8,
        data: {
            start_date: "2020-05-01",
            end_date: "2020-05-10",
            description: "Updated notes",
            reminder_value: null,
            reminder_unit: null,
            prescription_document_id: null,
            transport_document_id: 7,
        },
    }))
    expect(upload).toHaveBeenCalledWith(file)
    upload.mockRestore()
})

it("links a vet selected from autocomplete and allows clearing the selection", async () => {
    addLocale("it", localeOptions("en"))
    const vet = {
        id: 12, business_name: "Clinica Verde", name: "Anna", surname: "Rossi",
        fiscal_code: "12345678901", phone: null, documents_count: 0,
    }
    const search = vi.spyOn(apiService, "searchVet").mockResolvedValue({
        items: [vet], total: 1,
    })
    render(<AnimalHealth />)
    fireEvent.click(screen.getByText("Modifica"))
    const selectVet = async () => {
        fireEvent.change(await screen.findByPlaceholderText(/Cerca per nome/), {
            target: { value: "rossi" },
        })
        fireEvent.click(await screen.findByText("Anna Rossi · Clinica Verde"))
    }
    await selectVet()
    expect(search).toHaveBeenCalledWith({ q: "rossi", to_index: 10 })
    fireEvent.click(screen.getByText("Rimuovi veterinario"))
    await selectVet()
    fireEvent.click(screen.getByText("Salva terapia"))
    await waitFor(() => expect(save).toHaveBeenCalledWith({
        id: 8, data: expect.objectContaining({ vet_id: 12 }),
    }))
    search.mockRestore()
})
