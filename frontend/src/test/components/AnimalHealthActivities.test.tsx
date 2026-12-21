import { beforeEach, describe, expect, it, vi } from "vitest"
import { fireEvent, screen, waitFor, render, within } from "@testing-library/react"
import { QueryClient, QueryClientProvider } from "react-query"
import { ConfirmDialog } from "primereact/confirmdialog"
import { http, HttpResponse } from "msw"
import { server } from "../mocks/server"
import AnimalHealthActivities from "../../components/animal/AnimalHealthActivities"
import { apiService } from "../../main"
import { HealthActivity } from "../../models/healthActivity.schema"

const auth = vi.hoisted(() => ({ permissions: ["BHA", "CHA", "EHA", "DHA"] }))
vi.mock("../../contexts/AuthContext", () => ({
    useAuth: () => ({ can: (permission: string) => auth.permissions.includes(permission) }),
}))

let rows: HealthActivity[]
let searches: URLSearchParams[]
const endpoint = "http://localhost:8000/animal/1/health-activities"

function renderRegister() {
    const client = new QueryClient({ defaultOptions: { queries: { retry: false } } })
    return render(<QueryClientProvider client={client}>
        <ConfirmDialog />
        <AnimalHealthActivities animalId={1} />
    </QueryClientProvider>)
}

beforeEach(() => {
    auth.permissions = ["BHA", "CHA", "EHA", "DHA"]
    rows = [{ id: 1, animal_id: 1, category: "ALT", activity_date: "2026-01-15", description: "Vaccinazione", documents: [] }]
    searches = []
    server.use(
        http.get(endpoint, ({ request }) => {
            const params = new URL(request.url).searchParams
            searches.push(params)
            return HttpResponse.json(rows.filter((row) =>
                (!params.get("description") || row.description.toLowerCase().includes(params.get("description")!.toLowerCase()))
                && (!params.get("from_date") || row.activity_date >= params.get("from_date")!)
                && (!params.get("to_date") || row.activity_date <= params.get("to_date")!)
                && (!params.getAll("category").length || params.getAll("category").includes(row.category))))
        }),
        http.post(endpoint, async ({ request }) => {
            const row = { ...await request.json() as object, id: 2, animal_id: 1, documents: [] } as unknown as HealthActivity
            rows.push(row)
            return HttpResponse.json(row, { status: 201 })
        }),
        http.put(`${endpoint}/:id`, async ({ request, params }) => {
            const row = { ...await request.json() as object, id: Number(params.id), animal_id: 1, documents: [] } as unknown as HealthActivity
            rows = rows.map((old) => old.id === row.id ? row : old)
            return HttpResponse.json(row)
        }),
        http.delete(`${endpoint}/:id`, ({ params }) => {
            rows = rows.filter((row) => row.id !== Number(params.id))
            return new HttpResponse(null, { status: 204 })
        }),
    )
})

describe("Animal health activity register", () => {
    it("shows dates, searches by date and description, and resets", async () => {
        renderRegister()
        expect(await screen.findByText("Vaccinazione")).toBeInTheDocument()
        expect(screen.getByText("15/01/2026")).toBeInTheDocument()
        fireEvent.change(screen.getByLabelText("Descrizione"), { target: { value: "controllo" } })
        fireEvent.change(screen.getByLabelText("Dal"), { target: { value: "2026-01-01" } })
        fireEvent.change(screen.getByLabelText("Al"), { target: { value: "2026-01-31" } })
        fireEvent.click(screen.getByRole("button", { name: "Cerca" }))
        expect(await screen.findByText("Nessun evento corrisponde ai filtri")).toBeInTheDocument()
        expect(searches[searches.length - 1].get("from_date")).toBe("2026-01-01")
        expect(searches[searches.length - 1].get("to_date")).toBe("2026-01-31")
        fireEvent.click(screen.getByRole("button", { name: "Reimposta" }))
        expect(await screen.findByText("Vaccinazione")).toBeInTheDocument()
    })

    it("creates and edits activities and refreshes the table", async () => {
        renderRegister()
        await screen.findByText("Vaccinazione")
        fireEvent.click(screen.getByRole("button", { name: "Nuovo evento" }))
        fireEvent.click(within(screen.getByRole("dialog")).getByText("Altro"))
        fireEvent.change(screen.getByLabelText("Data", { exact: true }), { target: { value: "2026-02-01" } })
        fireEvent.change(screen.getByLabelText("Descrizione", { selector: "textarea" }), { target: { value: " Controllo medico " } })
        fireEvent.click(screen.getByRole("button", { name: "Salva" }))
        expect(await screen.findByText("Controllo medico")).toBeInTheDocument()
        expect(rows[1].description).toBe("Controllo medico")
        fireEvent.click(screen.getAllByRole("button", { name: "Modifica evento" })[0])
        fireEvent.change(screen.getByLabelText("Descrizione", { selector: "textarea" }), { target: { value: "Vaccino aggiornato" } })
        fireEvent.click(screen.getByRole("button", { name: "Salva" }))
        expect(await screen.findByText("Vaccino aggiornato")).toBeInTheDocument()
    })

    it("confirms deletion before removing an activity", async () => {
        renderRegister()
        await screen.findByText("Vaccinazione")
        fireEvent.click(screen.getByRole("button", { name: "Elimina evento" }))
        expect(rows).toHaveLength(1)
        fireEvent.click(await screen.findByRole("button", { name: "Elimina" }))
        expect(await screen.findByText("Nessun evento sanitario registrato")).toBeInTheDocument()
        expect(rows).toHaveLength(0)
    })

    it("hides the register and skips fetching without browse permission", async () => {
        auth.permissions = ["CHA", "EHA", "DHA"]
        renderRegister()
        expect(screen.queryByText("Registro sanitario")).not.toBeInTheDocument()
        await waitFor(() => expect(searches).toHaveLength(0))
    })

    it("shows a read-only register with browse permission alone", async () => {
        auth.permissions = ["BHA"]
        renderRegister()
        await screen.findByText("Vaccinazione")
        expect(screen.queryByRole("button", { name: "Nuovo evento" })).not.toBeInTheDocument()
        expect(screen.queryByRole("button", { name: "Modifica evento" })).not.toBeInTheDocument()
        expect(screen.queryByRole("button", { name: "Elimina evento" })).not.toBeInTheDocument()
    })

    it("blocks reversed date ranges", async () => {
        renderRegister()
        await screen.findByText("Vaccinazione")
        fireEvent.change(screen.getByLabelText("Dal"), { target: { value: "2026-02-01" } })
        fireEvent.change(screen.getByLabelText("Al"), { target: { value: "2026-01-01" } })
        expect(screen.getByRole("button", { name: "Cerca" })).toBeDisabled()
        expect(screen.getByRole("alert")).toHaveTextContent("La data iniziale")
    })

    it("filters by category", async () => {
        rows.push({ id: 3, animal_id: 1, category: "VAC", activity_date: "2026-02-01", description: "Antirabbica", documents: [] })
        renderRegister()
        await screen.findByText("Antirabbica")
        fireEvent.click(screen.getByText("Vaccinazioni"))
        await waitFor(() => expect(screen.queryByText("Vaccinazione")).not.toBeInTheDocument())
        expect(screen.getByText("Antirabbica")).toBeInTheDocument()
        expect(searches[searches.length - 1].getAll("category")).toEqual(["VAC"])
    })

    it("records a vaccine with batch and booster and sends only its fields", async () => {
        renderRegister()
        await screen.findByText("Vaccinazione")
        fireEvent.click(screen.getByRole("button", { name: "Nuovo evento" }))
        fireEvent.change(screen.getByLabelText("Data", { exact: true }), { target: { value: "2026-03-01" } })
        fireEvent.change(screen.getByLabelText("Vaccino"), { target: { value: "Polivalente" } })
        fireEvent.change(screen.getByLabelText("Lotto"), { target: { value: "L1" } })
        fireEvent.change(screen.getByLabelText("Richiamo"), { target: { value: "2027-03-01" } })
        fireEvent.click(screen.getByRole("button", { name: "Salva" }))
        expect(await screen.findByText("Polivalente")).toBeInTheDocument()
        expect(rows[1]).toMatchObject({
            category: "VAC", vaccine_batch: "L1", next_due_date: "2027-03-01", vet_id: null,
        })
        expect(screen.getByText(/Lotto L1/)).toHaveTextContent("Richiamo 01/03/2027")

        // Switching to "other" drops the vaccine-only fields
        const vaccineRow = screen.getByText("Polivalente").closest("tr")!
        fireEvent.click(within(vaccineRow).getByRole("button", { name: "Modifica evento" }))
        expect(screen.getByLabelText("Lotto")).toHaveValue("L1")
        fireEvent.click(within(screen.getByRole("dialog")).getByText("Altro"))
        expect(screen.queryByLabelText("Lotto")).not.toBeInTheDocument()
        expect(screen.queryByLabelText("Veterinario")).not.toBeInTheDocument()
        fireEvent.click(screen.getByRole("button", { name: "Salva" }))
        await waitFor(() => expect(rows[1]).toMatchObject({
            category: "ALT", vaccine_batch: null, next_due_date: null,
        }))
    })

    it("rejects a booster before the vaccine", async () => {
        renderRegister()
        await screen.findByText("Vaccinazione")
        fireEvent.click(screen.getByRole("button", { name: "Nuovo evento" }))
        fireEvent.change(screen.getByLabelText("Data", { exact: true }), { target: { value: "2026-03-01" } })
        fireEvent.change(screen.getByLabelText("Vaccino"), { target: { value: "Polivalente" } })
        fireEvent.change(screen.getByLabelText("Richiamo"), { target: { value: "2026-01-01" } })
        fireEvent.click(screen.getByRole("button", { name: "Salva" }))
        expect(await screen.findByRole("alert")).toHaveTextContent("Il richiamo non può precedere")
        expect(rows).toHaveLength(1)
    })

    it("shows the vet and the attached documents of a visit", async () => {
        rows = [{
            id: 1, animal_id: 1, category: "VIS", activity_date: "2026-01-15", description: "Controllo",
            vet_id: 4, vet_name: "Clinica San Marco",
            documents: [{ id: 9, document_id: 30, filename: "referto.pdf", mimetype: "application/pdf" }],
        }]
        renderRegister()
        expect(await screen.findByText("Clinica San Marco")).toBeInTheDocument()
        expect(screen.getByText("Visita veterinaria")).toBeInTheDocument()
        expect(screen.getByRole("button", { name: "referto.pdf" })).toBeInTheDocument()
        expect(screen.getByRole("button", { name: "Rimuovi referto.pdf" })).toBeInTheDocument()
    })

    it("lets readers open documents but not change them", async () => {
        auth.permissions = ["BHA"]
        rows[0].documents = [{ id: 9, document_id: 30, filename: "referto.pdf", mimetype: "application/pdf" }]
        renderRegister()
        expect(await screen.findByRole("button", { name: "referto.pdf" })).toBeInTheDocument()
        expect(screen.queryByRole("button", { name: "Rimuovi referto.pdf" })).not.toBeInTheDocument()
        expect(screen.queryByRole("button", { name: "Allega" })).not.toBeInTheDocument()
    })

    it("downloads the libretto sanitario", async () => {
        const booklet = vi.spyOn(apiService, "healthBooklet")
            .mockResolvedValue({ url: "blob:libretto", filename: "libretto.pdf" })
        const click = vi.spyOn(HTMLAnchorElement.prototype, "click").mockImplementation(() => {})
        renderRegister()
        await screen.findByText("Vaccinazione")
        fireEvent.click(screen.getByRole("button", { name: "Libretto sanitario" }))
        await waitFor(() => expect(click).toHaveBeenCalled())
        expect(booklet).toHaveBeenCalledWith(1)
        booklet.mockRestore()
        click.mockRestore()
    })
})
