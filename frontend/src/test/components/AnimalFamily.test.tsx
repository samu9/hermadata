import { screen, waitFor } from "@testing-library/react"
import userEvent from "@testing-library/user-event"
import { Route, Routes } from "react-router-dom"
import { afterEach, expect, it, vi } from "vitest"
import AnimalFamily from "../../components/animal/AnimalFamily"
import { Permission } from "../../constants"
import { apiService } from "../../main"
import {
    clearAuthState,
    createTestQueryClient,
    renderWithProviders,
    setupAuthenticatedUser,
} from "../utils"

const mother = { id: 2, code: "C000000000002", name: "Luna", sex: 1 }
const sibling = { id: 3, code: "C000000000003", name: "Nina", sex: null }

function renderFamily(permissions: string[]) {
    setupAuthenticatedUser(false, permissions)
    const queryClient = createTestQueryClient()
    queryClient.setQueryData(["animal", "1"], { deleted_at: null })

    renderWithProviders(
        <Routes>
            <Route path="/animal/:id/family" element={<AnimalFamily />} />
        </Routes>,
        {
            queryClient,
            routerProps: { initialEntries: ["/animal/1/family"] },
        },
    )
}

afterEach(() => {
    clearAuthState()
    vi.restoreAllMocks()
})

it("shows related animals as links and hides editing for read-only users", async () => {
    vi.spyOn(apiService, "getAnimalFamily").mockResolvedValue({
        mother,
        father: null,
        mother_hidden: false,
        father_hidden: false,
        children: [],
        siblings: [sibling],
    })
    renderFamily([])

    expect(await screen.findByRole("link", { name: /Luna/ })).toHaveAttribute(
        "href",
        "/animal/2/family",
    )
    expect(screen.getByRole("link", { name: /Nina/ })).toHaveAttribute(
        "href",
        "/animal/3/family",
    )
    expect(screen.queryByRole("button", { name: "Aggiungi padre" })).toBeNull()
})

it("shows a hidden parent without letting the user replace or remove it", async () => {
    vi.spyOn(apiService, "getAnimalFamily").mockResolvedValue({
        mother: null,
        father: null,
        mother_hidden: true,
        father_hidden: false,
        children: [],
        siblings: [],
    })
    renderFamily([Permission.EDIT_ANIMAL])

    expect(await screen.findByText("Registrato (non visibile)")).toBeInTheDocument()
    expect(screen.queryByRole("button", { name: "Aggiungi madre" })).toBeNull()
    expect(screen.queryByRole("button", { name: "Rimuovi madre" })).toBeNull()
    expect(screen.getByRole("button", { name: "Aggiungi padre" })).toBeInTheDocument()
})

it("searches for a parent, then refreshes the family after saving", async () => {
    const family = vi.spyOn(apiService, "getAnimalFamily")
    const emptyFamily = {
        mother: null,
        father: null,
        mother_hidden: false,
        father_hidden: false,
        children: [],
        siblings: [],
    }
    family.mockResolvedValueOnce(emptyFamily)
    family.mockResolvedValue({ ...emptyFamily, mother })
    const search = vi.spyOn(apiService, "searchAnimalFamilyCandidates")
    search.mockResolvedValue([mother])
    const update = vi.spyOn(apiService, "updateAnimalFamily")
    update.mockResolvedValue(undefined)
    const user = userEvent.setup()
    renderFamily([Permission.EDIT_ANIMAL])

    await user.click(
        await screen.findByRole("button", { name: "Aggiungi madre" }),
    )
    await user.type(screen.getByLabelText("Nome o codice animale"), "Luna")
    await user.click(screen.getByRole("button", { name: "Cerca" }))
    await user.click(await screen.findByRole("button", { name: /Luna/ }))

    expect(search).toHaveBeenCalledWith("1", "Luna")
    expect(update).toHaveBeenCalledWith("1", { mother_id: 2 })
    expect(await screen.findByRole("link", { name: /Luna/ })).toBeInTheDocument()
    await waitFor(() => expect(screen.queryByRole("dialog")).toBeNull())
})


it.each([
    ["madre", 0, "Un maschio non può essere registrato come madre"],
    ["padre", 1, "Una femmina non può essere registrata come padre"],
])("shows an alert for an incompatible %s", async (role, sex, message) => {
    vi.spyOn(apiService, "getAnimalFamily").mockResolvedValue({
        mother: null, father: null, mother_hidden: false, father_hidden: false,
        children: [], siblings: [],
    })
    vi.spyOn(apiService, "searchAnimalFamilyCandidates").mockResolvedValue([
        { ...mother, sex },
    ])
    const update = vi.spyOn(apiService, "updateAnimalFamily")
    const user = userEvent.setup()
    renderFamily([Permission.EDIT_ANIMAL])

    await user.click(await screen.findByRole("button", { name: `Aggiungi ${role}` }))
    await user.type(screen.getByLabelText("Nome o codice animale"), "Luna")
    await user.click(screen.getByRole("button", { name: "Cerca" }))
    await user.click(await screen.findByRole("button", { name: /Luna/ }))

    expect(screen.getByRole("alert")).toHaveTextContent(message)
    expect(update).not.toHaveBeenCalled()
})
