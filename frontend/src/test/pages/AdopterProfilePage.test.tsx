import { describe, it, expect, beforeEach, afterEach } from "vitest"
import { screen, waitFor } from "@testing-library/react"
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
import AdopterProfilePage from "../../pages/AdopterProfilePage"
import AdopterOverview from "../../components/adopter/profile/AdopterOverview"
import AdopterAnimals from "../../components/adopter/profile/AdopterAnimals"
import AdopterDocs from "../../components/adopter/profile/AdopterDocs"
import AdopterActivityTimeline from "../../components/adopter/profile/AdopterActivityTimeline"

const BASE_URL = "http://localhost:8000"

const profile = {
    id: 7,
    name: "MARIO",
    surname: "ROSSI",
    fiscal_code: "RSSMRA80A01H501U",
    phone: "3331234567",
    birth_date: "1980-01-01",
    birth_city_code: "H501",
    birth_city_name: "Roma",
    birth_province: "RM",
    residence_city_code: "H501",
    residence_city_name: "Roma",
    residence_province: "RM",
    document_type: "id",
    document_number: "AA12345BB",
    document_release_date: "2022-01-09",
    document_issuer: "Comune di Roma",
    created_at: "2024-01-01T10:00:00",
    updated_at: null,
    adoptions_count: 2,
    active_adoptions_count: 1,
}

const adoption = (overrides: Record<string, unknown>) => ({
    adoption_id: 1,
    animal_id: 11,
    animal_code: "C0012345678AB",
    animal_name: "Fido",
    race_id: "C",
    breed_name: null,
    sex: 0,
    chip_code: null,
    animal_deleted: false,
    animal_entry_id: 21,
    entry_date: "2023-12-01",
    exit_date: "2024-01-02",
    exit_type: "A",
    location_address: "VIA ROMA 1",
    location_city_name: "Roma",
    created_at: "2024-01-02T10:00:00",
    completed_at: "2024-01-02T10:00:00",
    returned_at: null,
    deleted_at: null,
    status: "active",
    ...overrides,
})

const renderProfile = (path: string) =>
    renderWithProviders(
        <Routes>
            <Route path="/adopters/:id" element={<AdopterProfilePage />}>
                <Route index element={<AdopterOverview />} />
                <Route path="animals" element={<AdopterAnimals />} />
                <Route path="docs" element={<AdopterDocs />} />
                <Route
                    path="activity"
                    element={<AdopterActivityTimeline />}
                />
            </Route>
        </Routes>,
        { routerProps: { initialEntries: [path] } },
    )

describe("AdopterProfilePage", () => {
    beforeEach(() => {
        setupAuthenticatedUser(false, [
            Permission.BROWSE_ADOPTERS,
            Permission.DOWNLOAD_DOCUMENT,
            Permission.BROWSE_ANIMAL_EVENTS,
        ])
        server.use(
            http.get(`${BASE_URL}/adopter/7/profile`, () =>
                HttpResponse.json(profile),
            ),
            http.get(`${BASE_URL}/adopter/7/adoptions`, () =>
                HttpResponse.json([
                    adoption({}),
                    adoption({
                        adoption_id: 2,
                        animal_id: 12,
                        animal_name: "Micio",
                        race_id: "G",
                        status: "returned",
                        returned_at: "2024-03-01T00:00:00",
                    }),
                ]),
            ),
            http.get(`${BASE_URL}/adopter/7/documents`, () =>
                HttpResponse.json([
                    {
                        document_id: 5,
                        animal_id: 11,
                        animal_code: "C0012345678AB",
                        animal_name: "Fido",
                        animal_entry_id: 21,
                        document_kind_code: "AD",
                        document_kind_name: "Adozione",
                        title: "Adozione",
                        dirty: true,
                        created_at: "2024-01-02T10:00:00",
                    },
                ]),
            ),
            http.get(`${BASE_URL}/adopter/7/activity`, () =>
                HttpResponse.json([
                    {
                        kind: "animal_event",
                        created_at: "2024-01-02T10:00:00",
                        event_code: "EX",
                        description: "Uscita",
                        animal_id: 11,
                        animal_code: "C0012345678AB",
                        animal_name: "Fido",
                        user_name: "Anna Bianchi",
                        data: { exit_type: "A", exit_date: "2024-01-02" },
                    },
                    {
                        kind: "adopter_created",
                        created_at: "2024-01-01T10:00:00",
                        description: "Anagrafica creata",
                    },
                ]),
            ),
        )
    })

    afterEach(() => {
        clearAuthState()
    })

    it("shows the header, the details and the current adoptions", async () => {
        renderProfile("/adopters/7")

        expect(
            await screen.findByRole("heading", { name: "ROSSI MARIO" }),
        ).toBeInTheDocument()
        expect(screen.getByText("Adozioni in corso")).toBeInTheDocument()
        expect(screen.getByText("Comune di Roma")).toBeInTheDocument()
        expect(screen.getByText("Carta di identità")).toBeInTheDocument()
        // only the active adoption is previewed in the overview
        expect(await screen.findByText("Fido")).toBeInTheDocument()
        expect(screen.queryByText("Micio")).not.toBeInTheDocument()
    })

    it("hides the edit tab without the edit permission", async () => {
        renderProfile("/adopters/7")

        await screen.findByRole("heading", { name: "ROSSI MARIO" })
        expect(
            screen.getByRole("link", { name: /Documenti/ }),
        ).toBeInTheDocument()
        expect(
            screen.queryByRole("link", { name: /Modifica/ }),
        ).not.toBeInTheDocument()
    })

    it("lists every linked animal and filters the past ones", async () => {
        renderProfile("/adopters/7/animals")

        expect(await screen.findByText("Micio")).toBeInTheDocument()
        expect(screen.getByText("Fido")).toBeInTheDocument()

        await userEvent.click(screen.getByText("Conclusi"))

        await waitFor(() =>
            expect(screen.queryByText("Fido")).not.toBeInTheDocument(),
        )
        expect(screen.getByText("Micio")).toBeInTheDocument()
        expect(screen.getByText("Rientrato")).toBeInTheDocument()
    })

    it("lists the adopter documents", async () => {
        renderProfile("/adopters/7/docs")

        expect(await screen.findByText("Da rigenerare")).toBeInTheDocument()
        expect(screen.getByText("Adozione")).toBeInTheDocument()
    })

    it("shows the activity timeline", async () => {
        renderProfile("/adopters/7/activity")

        expect(await screen.findByText("Anagrafica creata")).toBeInTheDocument()
        expect(screen.getByText("da Anna Bianchi")).toBeInTheDocument()
    })

    it("shows a message when the adopter does not exist", async () => {
        server.use(
            http.get(`${BASE_URL}/adopter/7/profile`, () =>
                HttpResponse.json({ detail: "not found" }, { status: 404 }),
            ),
        )
        renderProfile("/adopters/7")

        expect(
            await screen.findByText("Adottante non trovato"),
        ).toBeInTheDocument()
    })
})
