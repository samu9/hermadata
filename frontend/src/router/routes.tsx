import { Outlet, RouteObject, UIMatch } from "react-router-dom"
import App from "../App"
import AnimalDocs from "../components/animal/AnimalDocs"
import AnimalEditFormWrapper from "../components/animal/AnimalEditFormWrapper"
import AnimalEvents from "../components/animal/AnimalEvents"
import AnimalExitForm from "../components/animal/AnimalExitForm"
import AnimalGallery from "../components/animal/AnimalGallery"
import AnimalHealth from "../components/animal/AnimalHealth"
import AnimalOverview from "../components/animal/AnimalOverview"
import ProtectedRoute from "../components/ProtectedRoute"
import RoleProtectedRoute from "../components/RoleProtectedRoute"
import AdoptersPage from "../pages/AdoptersPage"
import AdopterProfilePage from "../pages/AdopterProfilePage"
import AdopterOverview from "../components/adopter/profile/AdopterOverview"
import AdopterAnimals from "../components/adopter/profile/AdopterAnimals"
import AdopterDocs from "../components/adopter/profile/AdopterDocs"
import AdopterActivityTimeline from "../components/adopter/profile/AdopterActivityTimeline"
import AdopterEdit from "../components/adopter/profile/AdopterEdit"
import AdminPage from "../pages/AdminPage"
import FavouriteComuniPage from "../pages/FavouriteComuniPage"
import AnimalAdoptionPage from "../pages/AnimalAdoptionPage"
import AnimalProfilePage from "../pages/AnimalProfilePage"
import AnimalsPage from "../pages/AnimalsPage"
import DataExtractionsPage from "../pages/DataExtractionsPage"
import HomePage from "../pages/HomePage"
import LoginPage from "../pages/LoginPage"
import NotFoundPage from "../pages/NotFoundPage"
import ProfilePage from "../pages/ProfilePage"
import UserManagementPage from "../pages/UserManagementPage"
import VetsPage from "../pages/VetsPage"
import VetProfilePage from "../pages/VetProfilePage"
import VetOverview from "../components/vet/profile/VetOverview"
import VetDocs from "../components/vet/profile/VetDocs"
import VetHealthEvents from "../components/vet/profile/VetHealthEvents"
import VetEdit from "../components/vet/profile/VetEdit"

const routes: RouteObject[] = [
    // Public routes
    {
        path: "/login",
        element: <LoginPage />,
    },
    // Protected routes
    {
        path: "/",
        element: (
            <ProtectedRoute>
                <App />
            </ProtectedRoute>
        ),
        children: [
            { path: "", element: <HomePage /> },
            {
                path: "animal",
                element: <Outlet />,
                children: [
                    {
                        element: <AnimalsPage />,
                        index: true,
                    },
                    {
                        path: ":id",
                        element: <AnimalProfilePage />,
                        handle: {
                            crumb: (data: UIMatch) => data.params["id"],
                        },
                        children: [
                            {
                                path: "overview",
                                index: true,
                                element: <AnimalOverview />,
                            },
                            { path: "docs", element: <AnimalDocs /> },
                            { path: "events", element: <AnimalEvents /> },
                            {
                                path: "edit",
                                element: <AnimalEditFormWrapper />,
                            },
                            {
                                path: "gallery",
                                element: <AnimalGallery />,
                            },
                            {
                                path: "health",
                                element: <AnimalHealth />,
                            },
                            {
                                path: "exit",
                                element: <AnimalExitForm />,
                            },
                        ],
                    },
                    {
                        path: ":id/adoption",
                        element: <AnimalAdoptionPage />,
                    },
                ],
                handle: {
                    crumb: () => "Animali",
                },
            },
            {
                path: "adopters",
                element: <Outlet />,
                children: [
                    { index: true, element: <AdoptersPage /> },
                    {
                        path: ":id",
                        element: <AdopterProfilePage />,
                        children: [
                            { index: true, element: <AdopterOverview /> },
                            { path: "animals", element: <AdopterAnimals /> },
                            { path: "docs", element: <AdopterDocs /> },
                            {
                                path: "activity",
                                element: <AdopterActivityTimeline />,
                            },
                            { path: "edit", element: <AdopterEdit /> },
                        ],
                    },
                ],
            },
            {
                path: "vets",
                element: <Outlet />,
                children: [
                    { index: true, element: <VetsPage /> },
                    {
                        path: ":id",
                        element: <VetProfilePage />,
                        children: [
                            { index: true, element: <VetOverview /> },
                            { path: "docs", element: <VetDocs /> },
                            { path: "health", element: <VetHealthEvents /> },
                            { path: "edit", element: <VetEdit /> },
                        ],
                    },
                ],
            },
            {
                path: "profile",
                element: <ProfilePage />,
            },
            {
                path: "exports",
                element: <DataExtractionsPage />,
            },
            // Super user only routes
            {
                path: "admin",
                element: (
                    <RoleProtectedRoute requiredRole="superuser">
                        <Outlet />
                    </RoleProtectedRoute>
                ),
                children: [
                    {
                        index: true,
                        element: <AdminPage />,
                    },
                    {
                        path: "users",
                        element: <UserManagementPage />,
                        handle: {
                            crumb: () => "Gestione Utenti",
                        },
                    },
                    {
                        path: "comuni",
                        element: <FavouriteComuniPage />,
                        handle: {
                            crumb: () => "Comuni Preferiti",
                        },
                    },
                ],
                handle: {
                    crumb: () => "Amministrazione",
                },
            },
            // Catch-all route for 404 - inside protected routes
            {
                path: "*",
                element: <NotFoundPage />,
            },
        ],
    },
]

export default routes
