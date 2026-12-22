import { fireEvent, render, screen, waitFor } from "@testing-library/react"
import { http, HttpResponse } from "msw"
import { QueryClientProvider } from "react-query"
import { MemoryRouter, Route, Routes } from "react-router-dom"
import { afterEach, beforeEach, expect, it } from "vitest"
import { AuthProvider } from "../../contexts/AuthContext"
import AnimalsPage from "../../pages/AnimalsPage"
import { server } from "../mocks/server"
import { createTestQueryClient, setupAuthenticatedUser } from "../utils"

const animal = {
    id: 1,
    code: "C0012345678AB",
    name: "Luna",
    race_id: "C",
    chip_code: "380260001254801",
    chip_code_set: true,
    entry_date: "2026-03-01",
    entry_type: "R",
    structure_id: 1,
    rescue_city: "Pistoia",
    rescue_province: "PT",
    rescue_city_code: "G713",
    profile_image_id: 12,
    sex: 1,
}

function showList() {
    return render(
        <QueryClientProvider client={createTestQueryClient()}>
            <MemoryRouter initialEntries={["/animal"]}>
                <AuthProvider>
                    <Routes>
                        <Route path="/animal" element={<AnimalsPage />} />
                    </Routes>
                </AuthProvider>
            </MemoryRouter>
        </QueryClientProvider>,
    )
}

beforeEach(() => {
    setupAuthenticatedUser(true)
    server.use(
        http.get("http://localhost:8000/animal/search", () =>
            HttpResponse.json({ total: 1, items: [animal] }),
        ),
        http.get("http://localhost:8000/animal/1", () => HttpResponse.json(animal)),
    )
})

afterEach(() => {
    sessionStorage.clear()
    localStorage.clear()
})

it("keeps classic until accepted and remembers the choice per account", async () => {
    const first = showList()
    expect(await screen.findByText("Data ingresso")).toBeVisible()
    fireEvent.click(await screen.findByText("Mantieni la vista classica"))
    first.unmount()
    const next = showList()
    fireEvent.click(await screen.findByText("Passa alla vista compatta"))
    next.unmount()
    const saved = showList()
    fireEvent.click(await screen.findByText("Torna alla vista classica"))
    expect(screen.getByText("Data ingresso")).toBeVisible()
    saved.unmount()
    localStorage.setItem("userData", JSON.stringify({ username: "other", is_superuser: true }))
    showList()
    expect(await screen.findByText("Prova la vista compatta")).toBeVisible()
})

it("keeps identifiers visible and opens a closable preview", async () => {
    showList()
    fireEvent.click(await screen.findByText("Prova la vista compatta"))
    const chip = await screen.findByText(animal.chip_code)
    expect(screen.getByText(animal.code)).toBeVisible()
    const identity = screen.getByText(animal.code).closest("td")
    expect(identity?.querySelector("img")?.src).toContain("thumbnail=true")
    expect(identity).toHaveTextContent("Luna")
    fireEvent.click(chip)
    expect(await screen.findByText("Apri scheda")).toHaveAttribute("href", "/animal/1")
    fireEvent.keyDown(document, { key: "Escape", code: "Escape", keyCode: 27 })
    await waitFor(() => expect(screen.queryByText("Apri scheda")).toBeNull())
})

it("keeps the species and presence filters when switching views", async () => {
    showList()
    fireEvent.click(await screen.findByText("Prova la vista compatta"))
    const species = await screen.findByLabelText("Filtra per tipo")
    await waitFor(() => expect(species.querySelector('option[value="C"]')).toBeTruthy())
    fireEvent.change(species, { target: { value: "C" } })
    fireEvent.click(screen.getByRole("button", { name: "Non presenti" }))
    expect(await screen.findByText("Uscita")).toBeVisible()
    fireEvent.click(screen.getByText("Torna alla vista classica"))
    expect(screen.getByText("Data uscita")).toBeVisible()
    fireEvent.click(screen.getByText("Passa alla vista compatta"))
    expect(screen.getByLabelText("Filtra per tipo")).toHaveValue("C")
    fireEvent.click(screen.getByText("Azzera filtri"))
    expect(screen.getByLabelText("Filtra per tipo")).toHaveValue("")
})
