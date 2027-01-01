import { useMutation, useQuery, useQueryClient } from "react-query"
import { apiService } from "./main"
import ApiService, { AnimalStatsParams } from "./services/api"
import { AdopterSearch } from "./models/adopter.schema"
import { AnimalSearchQuery } from "./models/animal.schema"
import { UserPermissionOverride } from "./models/permission.schema"
import { HealthActivityFilters, HealthActivityWrite, HealthCategory } from "./models/healthActivity.schema"
import { NewTherapy, TherapyUpdate } from "./models/therapy.schema"
import { VetSearch } from "./models/vet.schema"

export const useAnimalSearchQuery = (queryData: AnimalSearchQuery) =>
    useQuery(["animal-search", queryData], {
        queryFn: () => apiService.searchAnimals(queryData),
        staleTime: Infinity,
    })

export const useAnimalQuery = (id: string) =>
    useQuery(["animal", id], {
        queryFn: () => apiService.getAnimal(id),
        staleTime: Infinity,
    })

export const useAnimalAdopterQuery = (
    animalId: string | number,
    enabled = true,
) =>
    useQuery(["animal-adopter", animalId], {
        queryFn: () => apiService.getAnimalAdopter(animalId),
        enabled: enabled && !!animalId,
        staleTime: Infinity,
    })

export const useAnimalEntriesQuery = (animalId: string) =>
    useQuery(["animal-entries", animalId], {
        queryFn: () => apiService.getAnimalEntries(animalId),
        staleTime: 0, // Always fetch fresh data for entries
    })

export const useRacesQuery = () =>
    useQuery("races", () => apiService.getRaces(), {
        placeholderData: [],
        staleTime: Infinity,
    })

export const useBreedsQuery = (raceId?: string) =>
    useQuery(["breeds", raceId], () => apiService.getBreeds(raceId!), {
        placeholderData: [],
        staleTime: Infinity,
        enabled: !!raceId,
    })

export const useProvinceQuery = () =>
    useQuery("province", () => apiService.getProvince(), {
        placeholderData: [],
        staleTime: Infinity,
    })

// All the comuni of Italy (~8k), fetched once per session and searched
// client side by the city autocompletes
export const useAllComuniQuery = () =>
    useQuery("comuni", () => apiService.getComuni(), {
        staleTime: Infinity,
    })

export const useSetComuneFavouriteMutation = () => {
    const queryClient = useQueryClient()
    return useMutation(
        (args: { code: string; favourite: boolean }) =>
            apiService.setComuneFavourite(args.code, args.favourite),
        {
            onSuccess: (comune) => {
                queryClient.invalidateQueries("comuni")
                queryClient.setQueryData(["comune", comune.id], comune)
            },
        },
    )
}

export const useComuneQuery = (code?: string) =>
    useQuery(
        ["comune", code],
        () => (code ? apiService.getComune(code) : null),
        {
            enabled: !!code,
            staleTime: Infinity,
        },
    )

export const useDocKindsQuery = () =>
    useQuery("doc-kinds", () => apiService.getAllDocKinds(), {
        staleTime: Infinity,
    })

export const useAnimalSizesQuery = () =>
    useQuery("animal-sizes", () => apiService.getAnimalSizes(), {
        staleTime: Infinity,
    })

export const useAnimalFurTypesQuery = () =>
    useQuery("animal-fur-types", () => apiService.getAnimalFurTypes(), {
        staleTime: Infinity,
    })

export const useAnimalFurColorsQuery = () =>
    useQuery("fur-color", () => apiService.getAnimalFurColors(), {
        staleTime: Infinity,
    })

export const useAnimalDocumentsQuery = (animal_id: number) =>
    useQuery(["animal-documents", animal_id], {
        queryFn: () => apiService.getAnimalDocuments(animal_id),
        placeholderData: [],
    })
// export const useNewEntryMutation = useMutation({
//     mutationFn: (args: { id: string; data: AnimalEdit }) =>
//         apiService.updateAnimal(args.id, args.data),
//     onSuccess: (
//         result: boolean,
//         variables: { id: string; data: AnimalEdit },
//         context
//     ) => {
//         queryClient.setQueryData(["animal", variables.id], variables.data)
//         toast.current?.show({
//             severity: "success",
//             summary: "Scheda aggiornata",
//         })
//     },
//     onError: () =>
//         toast.current?.show({
//             severity: "error",
//             summary: "Qualcosa è andato storto",
//         }),
//     mutationKey: "updateAnimal",
// })

export const useEntryTypesQuery = () =>
    useQuery(["entry-types"], () => apiService.getEntryTypes(), {
        placeholderData: [],
        staleTime: Infinity,
    })

export const useExitTypesQuery = () =>
    useQuery({
        queryKey: ["exit-types"],
        queryFn: () => apiService.getExitTypes(),
        placeholderData: [],
        staleTime: Infinity,
    })

export const useAdopterSearchQuery = (queryData: AdopterSearch) =>
    useQuery(["adopter-search", queryData], {
        queryFn: () => apiService.searchAdopter(queryData),
        keepPreviousData: true,
        staleTime: 30_000,
    })

export const useAdopterProfileQuery = (id: number) =>
    useQuery(["adopter-profile", id], {
        queryFn: () => apiService.getAdopterProfile(id),
        enabled: Number.isFinite(id),
        retry: false,
    })

export const useAdopterAdoptionsQuery = (id: number) =>
    useQuery(["adopter-adoptions", id], {
        queryFn: () => apiService.getAdopterAdoptions(id),
        enabled: Number.isFinite(id),
    })

export const useAdopterDocumentsQuery = (id: number, enabled = true) =>
    useQuery(["adopter-documents", id], {
        queryFn: () => apiService.getAdopterDocuments(id),
        enabled: enabled && Number.isFinite(id),
    })

export const useAdopterActivityQuery = (id: number, enabled = true) =>
    useQuery(["adopter-activity", id], {
        queryFn: () => apiService.getAdopterActivity(id),
        enabled: enabled && Number.isFinite(id),
    })

export const useAdopterQuery = (id: number | null | undefined) =>
    useQuery(["adopter", id], {
        queryFn: () => (id ? apiService.getAdopter(id) : null),
        enabled: !!id,
        staleTime: Infinity,
    })

export const useVetSearchQuery = (queryData: VetSearch) =>
    useQuery(["vet-search", queryData], {
        queryFn: () => apiService.searchVet(queryData),
        keepPreviousData: true,
        staleTime: 30_000,
    })

export const useVetQuery = (id: number) =>
    useQuery(["vet", id], {
        queryFn: () => apiService.getVet(id),
        enabled: Number.isFinite(id),
    })

export const useVetProfileQuery = (id: number) =>
    useQuery(["vet-profile", id], {
        queryFn: () => apiService.getVetProfile(id),
        enabled: Number.isFinite(id),
        retry: false,
    })

export const useVetHealthActivitiesQuery = (
    vetId: number,
    category: HealthCategory[] | undefined,
    enabled: boolean,
) =>
    useQuery(["vet-health-activities", vetId, category], {
        queryFn: () => apiService.getVetHealthActivities(vetId, category),
        enabled: enabled && Number.isFinite(vetId),
        keepPreviousData: true,
    })

export const useVetDocumentsQuery = (id: number) =>
    useQuery(["vet-documents", id], {
        queryFn: () => apiService.getVetDocuments(id),
        enabled: Number.isFinite(id),
    })

export const useRolesQuery = () =>
    useQuery("roles", () => apiService.getRoles(), {
        placeholderData: [],
        staleTime: Infinity,
    })

// Dashboard queries: always refetched when the dashboard is opened, so that
// entries/exits registered meanwhile are reflected
export const useAnimalStatsQuery = (params: AnimalStatsParams) =>
    useQuery(
        ["animal-stats", params],
        () => apiService.getAnimalStats(params),
        {
            staleTime: 0,
            keepPreviousData: true,
            refetchOnWindowFocus: false,
            enabled: !!params.from_date && !!params.to_date,
        },
    )

export const useRecentAnimalsQuery = (
    query: Parameters<ApiService["getRecentAnimals"]>[0],
    limit: number = 5,
    enabled: boolean = true,
) =>
    useQuery(
        ["recent-animals", query, limit],
        () => apiService.getRecentAnimals(query, limit),
        {
            staleTime: 0,
            keepPreviousData: true,
            refetchOnWindowFocus: false,
            enabled,
        },
    )

export const useStructuresQuery = (enabled: boolean = true) =>
    useQuery("structures", () => apiService.getStructures(), {
        placeholderData: [],
        staleTime: Infinity,
        enabled,
    })

export const useTherapiesQuery = (animalId: number) =>
    useQuery(["therapies", animalId], () => apiService.getTherapies(animalId), {
        staleTime: 0,
    })

export const useCreateTherapyMutation = (animalId: number) => {
    const queryClient = useQueryClient()
    return useMutation(
        (data: NewTherapy) => apiService.createTherapy(animalId, data),
        {
            onSuccess: () => {
                queryClient.invalidateQueries(["therapies", animalId])
                queryClient.invalidateQueries(["animalLogs", String(animalId)])
            },
        },
    )
}

export const useTherapyRemindersQuery = (
    structureIds: number[],
    days = 30,
) =>
    useQuery(
        ["therapy-reminders", structureIds, days],
        () => apiService.getTherapyReminders(structureIds, days),
        { enabled: structureIds.length > 0, staleTime: 0 },
    )

export const useUpdateTherapyMutation = (animalId: number) => {
    const queryClient = useQueryClient()
    return useMutation(
        ({ id, data }: { id: number; data: TherapyUpdate }) =>
            apiService.updateTherapy(animalId, id, data),
        {
            onSuccess: () => {
                queryClient.invalidateQueries(["therapies", animalId])
                queryClient.invalidateQueries(["therapy-reminders"])
            },
        },
    )
}

export const useEndTherapyMutation = (animalId: number) => {
    const queryClient = useQueryClient()
    return useMutation(
        (therapyId: number) => apiService.endTherapy(animalId, therapyId),
        {
            onSuccess: () => {
                queryClient.invalidateQueries(["therapies", animalId])
            },
        },
    )
}

export const useDeleteTherapyMutation = (animalId: number) => {
    const queryClient = useQueryClient()
    return useMutation(
        (therapyId: number) => apiService.deleteTherapy(animalId, therapyId),
        {
            onSuccess: () => {
                queryClient.invalidateQueries(["therapies", animalId])
            },
        },
    )
}

export const useUserPermissionsQuery = (userId: number) =>
    useQuery(["user-permissions", userId], () =>
        apiService.getUserPermissions(userId),
    )

export const useSetUserPermissionsMutation = (userId: number) => {
    const queryClient = useQueryClient()
    return useMutation(
        (overrides: UserPermissionOverride[]) =>
            apiService.setUserPermissions(userId, overrides),
        {
            onSuccess: () => {
                queryClient.invalidateQueries(["user-permissions", userId])
                queryClient.invalidateQueries("users")
            },
        },
    )
}

export const useHealthActivitiesQuery = (
    animalId: number, filters: HealthActivityFilters, enabled: boolean,
) => useQuery(
    ["health-activities", animalId, filters],
    () => apiService.getHealthActivities(animalId, filters),
    { enabled: enabled && animalId > 0 },
)

export const useSaveHealthActivityMutation = (animalId: number) => {
    const queryClient = useQueryClient()
    return useMutation(
        ({ id, data }: { id?: number; data: HealthActivityWrite }) => id
            ? apiService.updateHealthActivity(animalId, id, data)
            : apiService.createHealthActivity(animalId, data),
        {
            onSuccess: () => {
                queryClient.invalidateQueries(["health-activities", animalId])
                // The same events are listed on their vet's profile
                queryClient.invalidateQueries("vet-health-activities")
            },
        },
    )
}

/**
 * Uploads the files and attaches them to a health event, one at a time.
 */
export const useAttachHealthDocumentsMutation = (animalId: number) => {
    const queryClient = useQueryClient()
    return useMutation(
        async ({ activityId, files }: { activityId: number; files: File[] }) => {
            for (const file of files) {
                const documentId = await apiService.uploadDoc(file)
                await apiService.attachHealthDocument(animalId, activityId, documentId)
            }
        },
        {
            onSettled: () => {
                queryClient.invalidateQueries(["health-activities", animalId])
                // The same events are listed on their vet's profile
                queryClient.invalidateQueries("vet-health-activities")
            },
        },
    )
}

export const useDetachHealthDocumentMutation = (animalId: number) => {
    const queryClient = useQueryClient()
    return useMutation(
        ({ activityId, linkId }: { activityId: number; linkId: number }) =>
            apiService.detachHealthDocument(animalId, activityId, linkId),
        {
            onSuccess: () => {
                queryClient.invalidateQueries(["health-activities", animalId])
                // The same events are listed on their vet's profile
                queryClient.invalidateQueries("vet-health-activities")
            },
        },
    )
}

export const useDeleteHealthActivityMutation = (animalId: number) => {
    const queryClient = useQueryClient()
    return useMutation(
        (id: number) => apiService.deleteHealthActivity(animalId, id),
        {
            onSuccess: () => {
                queryClient.invalidateQueries(["health-activities", animalId])
                // The same events are listed on their vet's profile
                queryClient.invalidateQueries("vet-health-activities")
            },
        },
    )
}
