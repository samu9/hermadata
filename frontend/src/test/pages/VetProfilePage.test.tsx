import { describe, it, expect, beforeEach, afterEach } from "vitest"
import { screen, waitFor, within } from "@testing-library/react"
import userEvent from "@testing-library/user-event"
import { Route, Routes } from "react-router-dom"
import { http, HttpResponse } from "msw"
import {
    renderWithProviders,
    setupAuthenticatedUser,
    clearAuthState,
} from "../utils"
import { server } from "../mocks/server"
import { Permission } from "../../constants"
import VetProfilePage from "../../pages/VetProfilePage"
import VetOverview from "../../components/vet/profile/VetOverview"
import VetDocs from "../../components/vet/profile/VetDocs"
import VetHealthEvents from "../../components/vet/profile/VetHealthEvents"
import VetsPage from "../../pages/VetsPage"

const BASE_URL = "http://localhost:8000"

const profile = {
    id: 3,
    business_name: "AMBULATORIO ZAMPE FELICI",
    fiscal_code: "01234567890",
    name: "Giulia",
    surname: "Neri",
    phone: "040 123456",
    email: "info@zampefelici.it",
    address: "Via Roma 1",
    city_code: "L424",
    city_name: "Trieste",
    province: "TS",
    notes: "Reperibile il sabato",
    documents_count: 2,
    invoices_count: 1,
    invoices_total: "120.50",
    created_at: "2026-01-01T10:00:00",
    updated_at: null,
}

const documents = [
    {
        id: 2,
        vet_id: 3,
        document_id: 12,
        kind: "F",
        document_date: "2026-03-01",
        amount: "120.50",
        causal: "Sterilizzazione Fido",
        description: null,
        filename: "fattura-12.pdf",
        mimetype: "application/pdf",
        created_at: "2026-03-02T10:00:00",
    },
    {
        id: 1,
        vet_id: 3,
        document_id: 11,
        kind: "A",
        document_date: "2025-12-01",
        amount: null,
        causal: null,
        description: "Convenzione 2026",
        filename: "convenzione.pdf",
        mimetype: "application/pdf",
        created_at: "2025-12-01T10:00:00",
    },
]

const renderProfile = (path: string) =>
    renderWithProviders(
        <Routes>
            <Route path="/vets" element={<VetsPage />} />
            <Route path="/vets/:id" element={<VetProfilePage />}>
                <Route index element={<VetOverview />} />
                <Route path="docs" element={<VetDocs />} />
                <Route path="health" element={<VetHealthEvents />} />
            </Route>
        </Routes>,
        { routerProps: { initialEntries: [path] } },
    )

describe("VetProfilePage", () => {
    beforeEach(() => {
        setupAuthenticatedUser(false, [Permission.BROWSE_VETS])
        server.use(
            http.get(`${BASE_URL}/vet/3/profile`, () =>
                HttpResponse.json(profile),
            ),
            http.get(`${BASE_URL}/vet/3/documents`, () =>
                HttpResponse.json(documents),
            ),
        )
    })

    afterEach(() => {
        clearAuthState()
    })

    it("shows the header, the details and the latest documents", async () => {
        renderProfile("/vets/3")

        expect(
            await screen.findByRole("heading", {
                name: "AMBULATORIO ZAMPE FELICI",
            }),
        ).toBeInTheDocument()
        expect(screen.getByText("Totale fatture")).toBeInTheDocument()
        expect(screen.getAllByText(/120,50/).length).toBeGreaterThan(0)
        expect(screen.getByText("Reperibile il sabato")).toBeInTheDocument()
        expect(
            await screen.findByText("Sterilizzazione Fido"),
        ).toBeInTheDocument()
        expect(screen.getByText("Convenzione 2026")).toBeInTheDocument()
    })

    it("hides edit and upload without the permissions", async () => {
        renderProfile("/vets/3/docs")

        expect(
            await screen.findByText("Sterilizzazione Fido"),
        ).toBeInTheDocument()
        expect(
            screen.queryByRole("link", { name: /Modifica/ }),
        ).not.toBeInTheDocument()
        expect(screen.queryByText("Carica documento")).not.toBeInTheDocument()
        expect(
            screen.queryByRole("button", { name: "Elimina documento" }),
        ).not.toBeInTheDocument()
    })

    it("filters the documents by type", async () => {
        renderProfile("/vets/3/docs")

        expect(await screen.findByText("Convenzione 2026")).toBeInTheDocument()
        await userEvent.click(screen.getByRole("button", { name: "Fatture" }))

        await waitFor(() =>
            expect(
                screen.queryByText("Convenzione 2026"),
            ).not.toBeInTheDocument(),
        )
        expect(screen.getByText("Sterilizzazione Fido")).toBeInTheDocument()
        expect(screen.getByText("1 documento")).toBeInTheDocument()
    })

    it("asks amount and causale only for invoices", async () => {
        setupAuthenticatedUser(false, [
            Permission.BROWSE_VETS,
            Permission.UPLOAD_VET_DOCUMENT,
        ])
        renderProfile("/vets/3/docs")

        await userEvent.click(await screen.findByText("Carica documento"))
        const dialog = await screen.findByRole("dialog")

        expect(within(dialog).getByText("Importo")).toBeInTheDocument()
        expect(within(dialog).getByText("Causale")).toBeInTheDocument()
        expect(within(dialog).getByText("Data fattura")).toBeInTheDocument()

        await userEvent.click(
            within(dialog).getByRole("button", { name: "Altro" }),
        )

        await waitFor(() =>
            expect(within(dialog).queryByText("Importo")).not.toBeInTheDocument(),
        )
        expect(within(dialog).queryByText("Causale")).not.toBeInTheDocument()
        expect(within(dialog).getByText("Data")).toBeInTheDocument()
        expect(
            within(dialog).getByText("Descrizione (facoltativa)"),
        ).toBeInTheDocument()
    })

    it("requires a file and the invoice fields before saving", async () => {
        setupAuthenticatedUser(false, [
            Permission.BROWSE_VETS,
            Permission.UPLOAD_VET_DOCUMENT,
        ])
        renderProfile("/vets/3/docs")

        await userEvent.click(await screen.findByText("Carica documento"))
        await userEvent.click(
            await screen.findByRole("button", { name: "Salva documento" }),
        )

        expect(await screen.findByText("Carica un file")).toBeInTheDocument()
        expect(screen.getByText("Importo obbligatorio")).toBeInTheDocument()
        expect(screen.getByText("Causale obbligatoria")).toBeInTheDocument()
    })

    it("shows a message when the vet does not exist", async () => {
        server.use(
            http.get(`${BASE_URL}/vet/3/profile`, () =>
                HttpResponse.json({ detail: "not found" }, { status: 404 }),
            ),
        )
        renderProfile("/vets/3")

        expect(
            await screen.findByText("Veterinario non trovato"),
        ).toBeInTheDocument()
    })
})

describe("VetList", () => {
    beforeEach(() => {
        setupAuthenticatedUser(false, [Permission.BROWSE_VETS])
        server.use(
            http.get(`${BASE_URL}/vet/search`, ({ request }) => {
                const q = new URL(request.url).searchParams.get("q")
                const items =
                    !q || "zampe".startsWith(q.toLowerCase())
                        ? [
                              {
                                  ...profile,
                                  city: "Trieste",
                                  documents_count: 2,
                              },
                          ]
                        : []
                return HttpResponse.json({ total: items.length, items })
            }),
            http.get(`${BASE_URL}/vet/3/profile`, () =>
                HttpResponse.json(profile),
            ),
            http.get(`${BASE_URL}/vet/3/documents`, () =>
                HttpResponse.json(documents),
            ),
        )
    })

    afterEach(() => {
        clearAuthState()
    })

    it("searches vets and opens the profile on row click", async () => {
        renderProfile("/vets")

        expect(
            await screen.findByText("AMBULATORIO ZAMPE FELICI"),
        ).toBeInTheDocument()
        expect(screen.getByText("Neri Giulia")).toBeInTheDocument()

        await userEvent.type(
            screen.getByLabelText("Cerca veterinari"),
            "nessuno",
        )
        expect(
            await screen.findByText(
                "Nessun veterinario corrisponde alla ricerca",
            ),
        ).toBeInTheDocument()

        await userEvent.clear(screen.getByLabelText("Cerca veterinari"))
        await userEvent.click(
            await screen.findByText("AMBULATORIO ZAMPE FELICI"),
        )
        expect(
            await screen.findByRole("heading", {
                name: "AMBULATORIO ZAMPE FELICI",
            }),
        ).toBeInTheDocument()
    })
})

const healthEvents = [
    {
        id: 7,
        animal_id: 21,
        animal_code: "C0021",
        animal_name: "Fido",
        category: "VIS",
        activity_date: "2026-03-10",
        description: "Controllo post operatorio",
        vet_id: 3,
        vet_name: "AMBULATORIO ZAMPE FELICI",
        vaccine_batch: null,
        next_due_date: null,
        documents: [
            { id: 4, document_id: 40, filename: "referto.pdf", mimetype: "application/pdf" },
        ],
    },
    {
        id: 5,
        animal_id: 22,
        animal_code: "G0022",
        animal_name: null,
        category: "VAC",
        activity_date: "2026-02-01",
        description: "Trivalente felina",
        vet_id: 3,
        vet_name: "AMBULATORIO ZAMPE FELICI",
        vaccine_batch: "T55",
        next_due_date: "2027-02-01",
        documents: [],
    },
]

describe("VetProfilePage health events", () => {
    let categories: string[][]

    beforeEach(() => {
        categories = []
        setupAuthenticatedUser(false, [
            Permission.BROWSE_VETS,
            Permission.BROWSE_HEALTH_ACTIVITY,
        ])
        server.use(
            http.get(`${BASE_URL}/vet/3/profile`, () =>
                HttpResponse.json(profile),
            ),
            http.get(`${BASE_URL}/vet/3/documents`, () =>
                HttpResponse.json(documents),
            ),
            http.get(`${BASE_URL}/vet/3/health-activities`, ({ request }) => {
                const category = new URL(request.url).searchParams.getAll(
                    "category",
                )
                categories.push(category)
                return HttpResponse.json(
                    healthEvents.filter(
                        (e) => !category.length || category.includes(e.category),
                    ),
                )
            }),
        )
    })

    afterEach(() => {
        clearAuthState()
    })

    it("lists the events of the vet's animals with links and documents", async () => {
        renderProfile("/vets/3/health")

        expect(
            await screen.findByText("Controllo post operatorio"),
        ).toBeInTheDocument()
        expect(screen.getByRole("link", { name: "Eventi sanitari" })).toBeInTheDocument()
        expect(screen.getByText("2 eventi su 2 animali")).toBeInTheDocument()
        expect(screen.getByRole("link", { name: /Fido/ })).toHaveAttribute(
            "href",
            "/animal/21/health",
        )
        expect(screen.getByText("Senza nome")).toBeInTheDocument()
        expect(screen.getByText(/Lotto T55/)).toHaveTextContent(
            "Richiamo 01/02/2027",
        )
        expect(
            screen.getByRole("button", { name: "referto.pdf" }),
        ).toBeInTheDocument()
        // Read only: no upload or removal from the vet profile
        expect(screen.queryByRole("button", { name: "Allega" })).not.toBeInTheDocument()
        expect(
            screen.queryByRole("button", { name: "Rimuovi referto.pdf" }),
        ).not.toBeInTheDocument()
    })

    it("filters by category", async () => {
        renderProfile("/vets/3/health")

        await screen.findByText("Controllo post operatorio")
        await userEvent.click(screen.getByRole("button", { name: "Vaccinazioni" }))

        await waitFor(() =>
            expect(
                screen.queryByText("Controllo post operatorio"),
            ).not.toBeInTheDocument(),
        )
        expect(screen.getByText("Trivalente felina")).toBeInTheDocument()
        expect(categories[categories.length - 1]).toEqual(["VAC"])
    })

    it("hides the tab without the health register permission", async () => {
        setupAuthenticatedUser(false, [Permission.BROWSE_VETS])
        renderProfile("/vets/3")

        expect(
            await screen.findByRole("heading", {
                name: "AMBULATORIO ZAMPE FELICI",
            }),
        ).toBeInTheDocument()
        expect(
            screen.queryByRole("link", { name: "Eventi sanitari" }),
        ).not.toBeInTheDocument()
    })
})

