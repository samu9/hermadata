const ApiEndpoints = {
    doc: {
        open: (id: number) => `/document/${id}`,
        getAllKinds: "/document/kind",
        createKind: "/document/kind",
        upload: "/document",
    },
    race: {
        getAll: "/race",
        getByCode: (code: string) => `/race/${code}`,
        create: "/race",
    },
    breed: {
        create: "/breed",
        getAll: "/breed",
    },
    healthActivity: {
        list: (animalId: number) => `/animal/${animalId}/health-activities`,
        item: (animalId: number, activityId: number) =>
            `/animal/${animalId}/health-activities/${activityId}`,
        documents: (animalId: number, activityId: number) =>
            `/animal/${animalId}/health-activities/${activityId}/documents`,
        document: (animalId: number, activityId: number, linkId: number) =>
            `/animal/${animalId}/health-activities/${activityId}/documents/${linkId}`,
        vets: "/health-activities/vets",
        byVet: (vetId: number) => `/vet/${vetId}/health-activities`,
        booklet: (animalId: number) => `/animal/${animalId}/health-booklet`,
    },
    animal: {
        getById: (code: string) => `/animal/${code}`,
        adopter: (id: string | number) => `/animal/${id}/adopter`,
        create: "/animal",
        search: "/animal/search",
        update: (id: string) => `/animal/${id}`,
        delete: (id: number) => `/animal/${id}`,
        restore: (id: number) => `/animal/${id}/restore`,
        addEntry: (id: string) => `/animal/${id}/entry`,
        completeEntry: (id: string) => `/animal/${id}/entry/complete`,
        getEntries: (id: string) => `/animal/${id}/entries`,
        updateEntry: (animalId: string, entryId: number) =>
            `/animal/${animalId}/entries/${entryId}`,
        documents: (id: number) => `/animal/${id}/document`,
        newDocument: (id: number) => `/animal/${id}/document`,
        deleteDocument: (animalId: number, documentId: number) =>
            `/animal/${animalId}/document/${documentId}`,
        rerenderDocument: (animalId: number, documentId: number) =>
            `/animal/${animalId}/document/${documentId}/rerender`,
        uploadImage: (id: number) => `/animal/${id}/image`,
        listImages: (id: number) => `/animal/${id}/images`,
        serveImage: (animalId: number, imageId: number) =>
            `/animal/${animalId}/image/${imageId}`,
        setProfileImage: (animalId: number, imageId: number) =>
            `/animal/${animalId}/image/${imageId}/profile`,
        deleteImage: (animalId: number, imageId: number) =>
            `/animal/${animalId}/image/${imageId}`,
        exit: (id: number) => `/animal/${id}/exit`,
        checkExit: (id: number) => `/animal/${id}/exit-check`,
        moveToShelter: (id: string) => `/animal/${id}/move_to_shelter`,
        confirmTemporaryAdoption: (id: number) =>
            `/animal/${id}/confirm-temporary-adoption`,
        undoTemporaryAdoption: (id: number) =>
            `/animal/${id}/undo-temporary-adoption`,
        getLogs: (id: string | number) => `/animal/${id}/logs`,
        daysReport: `/animal/days/report`,
        entriesReport: `/animal/entries/report`,
        exitsReport: `/animal/exits/report`,
        overviewReport: `/animal/overview/report`,
        searchReport: `/animal/search/report`,
        stats: `/animal/stats`,
    },
    adopter: {
        create: "/adopter",
        get: "/adopter",
        getById: (id: number) => `/adopter/${id}`,
        update: (id: number) => `/adopter/${id}`,
        search: "/adopter/search",
        profile: (id: number) => `/adopter/${id}/profile`,
        adoptions: (id: number) => `/adopter/${id}/adoptions`,
        documents: (id: number) => `/adopter/${id}/documents`,
        activity: (id: number) => `/adopter/${id}/activity`,
    },
    adoption: {
        create: "/adoption",
    },
    user: {
        login: "/user/login",
        register: "/user/register",
        getAll: "/user/",
        create: "/user/",
        update: (id: number) => `/user/${id}`,
        delete: (id: number) => `/user/${id}`,
        changePassword: (id: number) => `/user/${id}/password`,
        getCurrentUser: "/user/me",
        activity: "/user/activity",
        roles: "/user/roles",
        permissions: "/user/permissions",
        userPermissions: (id: number) => `/user/${id}/permissions`,
    },
    util: {
        getProvince: "/util/province",
        getComuni: "/util/comuni",
        getComune: (code: string) => `/util/comune/${code}`,
        setComuneFavourite: (code: string) =>
            `/util/comune/${code}/favourite`,
        getEntryTypes: "/util/entry-types",
        getExitTypes: "/util/exit-types",
        getAnimalSizes: "/util/animal-size",
        getAnimalFurTypes: "/util/animal-fur",
        furColor: "/util/fur-color",
        events: "/util/events",
    },
    therapy: {
        list: (animalId: number) => `/animal/${animalId}/therapies`,
        create: (animalId: number) => `/animal/${animalId}/therapies`,
        update: (animalId: number, therapyId: number) =>
            `/animal/${animalId}/therapies/${therapyId}`,
        delete: (animalId: number, therapyId: number) =>
            `/animal/${animalId}/therapies/${therapyId}`,
        end: (animalId: number, therapyId: number) =>
            `/animal/${animalId}/therapies/${therapyId}/end`,
        attachDocument: (animalId: number, therapyId: number, docType: string) =>
            `/animal/${animalId}/therapies/${therapyId}/document/${docType}`,
        reminders: "/therapies/reminders",
    },
    vet: {
        create: "/vet",
        search: "/vet/search",
        getById: (id: number) => `/vet/${id}`,
        update: (id: number) => `/vet/${id}`,
        profile: (id: number) => `/vet/${id}/profile`,
        documents: (id: number) => `/vet/${id}/documents`,
        deleteDocument: (id: number, vetDocumentId: number) =>
            `/vet/${id}/documents/${vetDocumentId}`,
    },
    structure: {
        getAll: "/structure",
        moveAnimal: (animalId: number) =>
            `/animal/${animalId}/move-structure`,
    },
}
export default ApiEndpoints
