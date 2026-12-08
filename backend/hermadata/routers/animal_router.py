from datetime import date, datetime
from typing import Annotated
from uuid import uuid4

from fastapi import (
    APIRouter,
    Depends,
    HTTPException,
    Query,
    Response,
    UploadFile,
)
from pydantic import BaseModel
from sqlalchemy.exc import NoResultFound

from hermadata.constants import (
    EXCEL_MEDIA_TYPE,
    ApiErrorCode,
    Permission,
    StorageType,
)
from hermadata.errors import APIException
from hermadata.initializations import (
    get_animal_repository,
    get_animal_service,
    get_current_user,
    get_document_repository,
    get_image_storage,
)
from hermadata.models import ApiError, PaginationResult
from hermadata.permissions import (
    check_permission,
    require_permission,
    require_superuser,
)
from hermadata.repositories.adopter_repository import AdopterModel
from hermadata.repositories.animal.animal_repository import (
    DocumentEntryRequiredException,
    DocumentNotRerenderableException,
    EntryNotCompleteException,
    ExistingChipCodeException,
    InvalidAnimalFamily,
    NotAShelterStructureException,
    SQLAnimalRepository,
)
from hermadata.repositories.animal.models import (
    AnimalDaysQuery,
    AnimalDocumentModel,
    AnimalEntriesQuery,
    AnimalEntryModel,
    AnimalExit,
    AnimalExitsQuery,
    AnimalFamily,
    AnimalImageModel,
    AnimalListReportExtraField,
    AnimalLogModel,
    AnimalModel,
    AnimalOverviewQuery,
    AnimalQueryModel,
    AnimalSearchModel,
    AnimalSearchResult,
    AnimalStatsQuery,
    AnimalStatsResult,
    CompleteEntryModel,
    ExitCheckResult,
    FamilyAnimal,
    MoveToShelterRequest,
    NewAnimalDocument,
    NewAnimalLogModel,
    NewAnimalModel,
    NewEntryModel,
    UpdateAnimalEntryModel,
    UpdateAnimalFamily,
    UpdateAnimalModel,
)
from hermadata.repositories.document_repository import SQLDocumentRepository
from hermadata.services.animal_service import AnimalService
from hermadata.services.user_service import TokenData
from hermadata.storage.base import StorageInterface

router = APIRouter(prefix="/animal")


class ConfirmTemporaryAdoptionRequest(BaseModel):
    confirmation_date: date


@router.post("")
def new_animal_entry(
    data: NewAnimalModel,
    repo: Annotated[SQLAnimalRepository, Depends(get_animal_repository)],
    current_user: Annotated[
        TokenData, Depends(require_permission(Permission.CREATE_ANIMAL))
    ],
) -> str:
    animal_code = repo.new_animal(data, user_id=current_user.user_id)

    return animal_code


@router.get("")
def get_animal_list():
    pass


@router.get("/search", response_model=PaginationResult[AnimalSearchResult])
def search_animals(
    query: Annotated[AnimalSearchModel, Depends(use_cache=False)],
    repo: Annotated[SQLAnimalRepository, Depends(get_animal_repository)],
    current_user: Annotated[TokenData, Depends(get_current_user)],
    structure_ids: Annotated[list[int] | None, Query()] = None,
):
    if (
        query.present
        and check_permission(current_user, Permission.BROWSE_PRESENT_ANIMALS)
        is False
    ):
        raise HTTPException(
            status_code=403,
            detail="Insufficient permissions to browse present animals",
        )
    if (
        query.not_present
        and check_permission(
            current_user, Permission.BROWSE_NOT_PRESENT_ANIMALS
        )
        is False
    ):
        raise HTTPException(
            status_code=403,
            detail="Insufficient permissions to browse non-present animals",
        )
    if (
        query.deleted is not False
        and check_permission(current_user, Permission.BROWSE_DELETED_ANIMALS)
        is False
    ):
        raise HTTPException(
            status_code=403,
            detail="Insufficient permissions to browse deleted animals",
        )
    # Here `Depends`is used to use a pydantic model as query params.
    allowed_city_codes = None
    if current_user.city_codes:
        allowed_city_codes = current_user.city_codes

    query.structure_ids = structure_ids
    result = repo.search(query, allowed_city_codes=allowed_city_codes)

    return result


@router.get("/stats", response_model=AnimalStatsResult)
def get_animal_stats(
    query: Annotated[AnimalStatsQuery, Depends(use_cache=False)],
    repo: Annotated[SQLAnimalRepository, Depends(get_animal_repository)],
    current_user: Annotated[TokenData, Depends(get_current_user)],
    structure_ids: Annotated[list[int] | None, Query()] = None,
):
    query.structure_ids = structure_ids
    return repo.get_stats(
        query, allowed_city_codes=current_user.city_codes or None
    )


@router.get("/search/report")
def serve_animal_list_report(
    query: Annotated[AnimalSearchModel, Depends(use_cache=False)],
    service: Annotated[AnimalService, Depends(get_animal_service)],
    current_user: Annotated[TokenData, Depends(get_current_user)],
    structure_ids: Annotated[list[int] | None, Query()] = None,
    extra_fields: Annotated[
        list[AnimalListReportExtraField] | None, Query()
    ] = None,
):
    if (
        query.present
        and check_permission(current_user, Permission.BROWSE_PRESENT_ANIMALS)
        is False
    ):
        raise HTTPException(
            status_code=403,
            detail="Insufficient permissions to browse present animals",
        )
    if (
        query.not_present
        and check_permission(
            current_user, Permission.BROWSE_NOT_PRESENT_ANIMALS
        )
        is False
    ):
        raise HTTPException(
            status_code=403,
            detail="Insufficient permissions to browse non-present animals",
        )

    allowed_city_codes = None
    if current_user.city_codes:
        allowed_city_codes = current_user.city_codes

    # Deleted animals are never included in the report
    query.deleted = False
    query.structure_ids = structure_ids
    filename, report = service.animal_list_report(
        query,
        allowed_city_codes=allowed_city_codes,
        extra_fields=extra_fields,
    )

    return Response(
        content=report,
        media_type="application/pdf",
        headers={"X-filename": filename},
    )


@router.get("/days/report")
def serve_animal_days_report(
    query: Annotated[AnimalDaysQuery, Query()],
    service: Annotated[AnimalService, Depends(get_animal_service)],
    current_user: Annotated[TokenData, Depends(get_current_user)],
):
    if (
        current_user.city_codes
        and query.city_code not in current_user.city_codes
    ):
        raise HTTPException(
            status_code=403, detail="Accesso negato per questo comune"
        )

    filename, report = service.days_report(query)

    return Response(
        content=report,
        media_type=EXCEL_MEDIA_TYPE,
        headers={"X-filename": filename},
    )


@router.get("/entries/report")
def serve_animal_entries_report(
    query: Annotated[AnimalEntriesQuery, Query()],
    service: Annotated[AnimalService, Depends(get_animal_service)],
):
    filename, report = service.entries_report(query)

    return Response(
        content=report,
        media_type=EXCEL_MEDIA_TYPE,
        headers={"X-filename": filename},
    )


@router.get("/exits/report")
def serve_animal_exits_report(
    query: Annotated[AnimalExitsQuery, Query()],
    service: Annotated[AnimalService, Depends(get_animal_service)],
):
    filename, report = service.exits_report(query)

    return Response(
        content=report,
        media_type=EXCEL_MEDIA_TYPE,
        headers={"X-filename": filename},
    )


@router.get("/overview/report")
def serve_animal_overview_report(
    query: Annotated[AnimalOverviewQuery, Query()],
    service: Annotated[AnimalService, Depends(get_animal_service)],
    current_user: Annotated[TokenData, Depends(get_current_user)],
):
    if current_user.city_codes:
        if not query.city_codes:
            # Users bound to some comuni only see those
            query.city_codes = list(current_user.city_codes)
        elif not set(query.city_codes) <= set(current_user.city_codes):
            raise HTTPException(
                status_code=403, detail="Accesso negato per questo comune"
            )

    filename, report = service.overview_report(query)

    return Response(
        content=report,
        media_type=EXCEL_MEDIA_TYPE,
        headers={"X-filename": filename},
    )


@router.get("/{animal_id}", response_model=AnimalModel)
def get_animal(
    animal_id: int,
    repo: Annotated[SQLAnimalRepository, Depends(get_animal_repository)],
    current_user: Annotated[TokenData, Depends(get_current_user)],
):
    try:
        allowed_city_codes = None
        if current_user.city_codes:
            allowed_city_codes = current_user.city_codes

        animal_data = repo.get(
            AnimalQueryModel(id=animal_id),
            allowed_city_codes=allowed_city_codes,
            include_deleted=check_permission(
                current_user, Permission.BROWSE_DELETED_ANIMALS
            ),
        )
    except NoResultFound as e:
        raise HTTPException(status_code=404, detail="No animal found") from e

    return animal_data


@router.get("/{animal_id}/family", response_model=AnimalFamily)
def get_animal_family(
    animal_id: int,
    repo: Annotated[SQLAnimalRepository, Depends(get_animal_repository)],
    current_user: Annotated[TokenData, Depends(get_current_user)],
):
    get_animal(animal_id, repo, current_user)
    return repo.get_family(animal_id, current_user.city_codes)


@router.get(
    "/{animal_id}/family/candidates", response_model=list[FamilyAnimal]
)
def search_animal_family_candidates(
    animal_id: int,
    repo: Annotated[SQLAnimalRepository, Depends(get_animal_repository)],
    current_user: Annotated[
        TokenData, Depends(require_permission(Permission.EDIT_ANIMAL))
    ],
    term: Annotated[str, Query(min_length=2, max_length=100)],
):
    animal = get_animal(animal_id, repo, current_user)
    if animal.deleted_at is not None or len(term.strip()) < 2:
        return []
    return repo.search_family_candidates(
        animal_id,
        animal.race_id,
        term.strip(),
        current_user.city_codes,
        present=check_permission(
            current_user, Permission.BROWSE_PRESENT_ANIMALS
        ),
        not_present=check_permission(
            current_user, Permission.BROWSE_NOT_PRESENT_ANIMALS
        ),
    )


@router.patch("/{animal_id}/family", status_code=204)
def update_animal_family(
    animal_id: int,
    data: UpdateAnimalFamily,
    repo: Annotated[SQLAnimalRepository, Depends(get_animal_repository)],
    current_user: Annotated[
        TokenData, Depends(require_permission(Permission.EDIT_ANIMAL))
    ],
):
    animal = get_animal(animal_id, repo, current_user)
    try:
        repo.update_family(
            animal_id, animal.race_id, data, current_user.city_codes
        )
    except NoResultFound as exc:
        raise HTTPException(
            status_code=404, detail="Animale non trovato"
        ) from exc
    except InvalidAnimalFamily as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    return Response(status_code=204)


@router.get("/{animal_id}/adopter", response_model=AdopterModel | None)
def get_animal_adopter(
    animal_id: int,
    repo: Annotated[SQLAnimalRepository, Depends(get_animal_repository)],
):
    return repo.get_animal_adopter(animal_id)


@router.post("/{animal_id}", response_model=int | ApiError)
def update_animal(
    animal_id: int,
    data: UpdateAnimalModel,
    service: Annotated[AnimalService, Depends(get_animal_service)],
    current_user: Annotated[
        TokenData, Depends(require_permission(Permission.EDIT_ANIMAL))
    ],
) -> int | ApiError:
    try:
        result = service.update(
            animal_id,
            data,
            user_id=current_user.user_id,
            allow_chip_override=current_user.is_superuser,
        )
    except ExistingChipCodeException as e:
        return ApiError(
            code=ApiErrorCode.existing_chip_code,
            content={"animal_id": e.animal_id},
        )
    return result


@router.delete("/{animal_id}")
def delete_animal(
    animal_id: int,
    service: Annotated[AnimalService, Depends(get_animal_service)],
    current_user: Annotated[TokenData, Depends(require_superuser)],
):
    service.soft_delete(animal_id)
    return Response(content=None, status_code=204)


@router.post("/{animal_id}/restore")
def restore_animal(
    animal_id: int,
    service: Annotated[AnimalService, Depends(get_animal_service)],
    current_user: Annotated[TokenData, Depends(require_superuser)],
):
    if service.restore(animal_id) == 0:
        raise HTTPException(status_code=404, detail="No deleted animal found")
    return Response(content=None, status_code=204)


@router.get("/{animal_id}/logs", response_model=list[AnimalLogModel])
def get_animal_logs(
    animal_id: int,
    service: Annotated[AnimalService, Depends(get_animal_service)],
    current_user: Annotated[TokenData, Depends(get_current_user)],
):
    if not check_permission(current_user, Permission.BROWSE_ANIMAL_EVENTS):
        raise HTTPException(
            status_code=403,
            detail="Insufficient permissions to view animal logs",
        )
    return service.get_logs(animal_id)


@router.post("/{animal_id}/logs", response_model=AnimalLogModel)
def add_animal_log(
    animal_id: int,
    data: NewAnimalLogModel,
    service: Annotated[AnimalService, Depends(get_animal_service)],
    current_user: Annotated[TokenData, Depends(get_current_user)],
):
    if not check_permission(current_user, Permission.ADD_ANIMAL_EVENT):
        raise HTTPException(
            status_code=403,
            detail="Insufficient permissions to add animal logs",
        )

    # Force the user_id to be the current user
    data.user_id = current_user.user_id
    return service.add_log(animal_id, data)


@router.get("/{animal_id}/document", response_model=list[AnimalDocumentModel])
def get_animal_documents(
    animal_id: int,
    repo: Annotated[SQLAnimalRepository, Depends(get_animal_repository)],
    current_user: Annotated[TokenData, Depends(get_current_user)],
):
    docs = repo.get_documents(
        animal_id,
        include_deleted=check_permission(
            current_user, Permission.BROWSE_DELETED_ANIMALS
        ),
    )

    return docs


@router.post("/{animal_id}/document", response_model=AnimalDocumentModel)
def upload_animal_document(
    animal_id: int,
    data: NewAnimalDocument,
    animal_repo: Annotated[
        SQLAnimalRepository, Depends(get_animal_repository)
    ],
    doc_repo: Annotated[
        SQLDocumentRepository, Depends(get_document_repository)
    ],
    current_user: Annotated[
        TokenData, Depends(require_permission(Permission.UPLOAD_DOCUMENT))
    ],
):
    doc_kind = doc_repo.get_document_kind_by_code(data.document_kind_code)

    if not doc_kind.uploadable:
        raise HTTPException(
            status_code=400,
            detail={"message": "This document kind cannot be uploaded"},
        )
    try:
        result = animal_repo.new_document(animal_id, data)
    except DocumentEntryRequiredException as e:
        raise HTTPException(
            status_code=422,
            detail=(
                "Questo tipo di documento deve essere associato a un "
                "ingresso/uscita dell'animale."
            ),
        ) from e
    return result


@router.delete("/{animal_id}/document/{document_id}", response_model=None)
def delete_animal_document(
    animal_id: int,
    document_id: int,
    animal_repo: Annotated[
        SQLAnimalRepository, Depends(get_animal_repository)
    ],
    doc_repo: Annotated[
        SQLDocumentRepository, Depends(get_document_repository)
    ],
    current_user: Annotated[TokenData, Depends(get_current_user)],
    permanent: bool = False,
):
    """Delete a document attached to an animal.

    By default the animal-document link is soft-deleted, gated by the per-kind
    document delete permission. Superusers may pass ``permanent=true`` to
    permanently remove the document, also deleting it from storage (S3/disk).
    """
    try:
        animal_document = animal_repo.get_animal_document(
            animal_id, document_id
        )
    except NoResultFound as e:
        raise HTTPException(
            status_code=404, detail="Document not found"
        ) from e

    if permanent:
        if not current_user.is_superuser:
            raise HTTPException(
                status_code=403,
                detail="Only superusers can permanently delete documents",
            )
        key, storage_service = animal_repo.hard_delete_document(
            animal_id, document_id
        )
        storage_backend = doc_repo.storage.get(StorageType(storage_service))
        if storage_backend is not None:
            storage_backend.delete_file(key)
        return Response(status_code=204)

    if not current_user.is_superuser and not doc_repo.can_delete_document(
        animal_document.document_kind_id,
        current_user.user_id,
        current_user.role,
    ):
        raise HTTPException(
            status_code=403,
            detail="Insufficient permissions to delete this document",
        )

    animal_repo.soft_delete_document(animal_id, document_id)
    return Response(status_code=204)


@router.post(
    "/{animal_id}/document/{document_id}/rerender",
    response_model=list[AnimalDocumentModel],
)
def rerender_animal_document(
    animal_id: int,
    document_id: int,
    service: Annotated[AnimalService, Depends(get_animal_service)],
    animal_repo: Annotated[
        SQLAnimalRepository, Depends(get_animal_repository)
    ],
    current_user: Annotated[
        TokenData, Depends(require_permission(Permission.UPLOAD_DOCUMENT))
    ],
):
    """Re-render a stale entry-tied document (CI/AD/VA).

    Soft-deletes the existing document and generates a fresh one from current
    data, tied to the same entry. Returns the updated document list.
    """
    try:
        service.rerender_document(
            animal_id, document_id, user_id=current_user.user_id
        )
    except NoResultFound as e:
        raise HTTPException(
            status_code=404, detail="Document not found"
        ) from e
    except DocumentNotRerenderableException as e:
        raise HTTPException(status_code=400, detail=str(e)) from e

    return animal_repo.get_documents(animal_id)


@router.post("/{animal_id}/exit")
def animal_exit(
    animal_id: int,
    data: AnimalExit,
    service: Annotated[AnimalService, Depends(get_animal_service)],
    current_user: Annotated[
        TokenData, Depends(require_permission(Permission.MAKE_ADOPTION))
    ],
):
    service.exit(animal_id, data, user_id=current_user.user_id)

    return True


@router.delete("/{animal_id}/exit", response_model=None)
def delete_animal_exit(
    animal_id: int,
    service: Annotated[AnimalService, Depends(get_animal_service)],
    current_user: Annotated[TokenData, Depends(require_superuser)],
):
    """Delete an animal's exit (superuser only).

    Clears the exit columns of the current entry and soft-deletes any adoption
    tied to it, reverting the animal to a present/in-shelter state.
    """
    try:
        service.delete_exit(animal_id, user_id=current_user.user_id)
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e)) from e
    return Response(status_code=204)


@router.get("/{animal_id}/exit-check")
def check_animal_exit(
    animal_id: int,
    repo: Annotated[SQLAnimalRepository, Depends(get_animal_repository)],
    current_user: Annotated[TokenData, Depends(get_current_user)],
) -> ExitCheckResult:
    return repo.check_exit_requirements(animal_id)


@router.post("/{animal_id}/entry/complete")
def complete_entry(
    animal_id: int,
    data: CompleteEntryModel,
    service: Annotated[AnimalService, Depends(get_animal_service)],
    current_user: Annotated[TokenData, Depends(get_current_user)],
):
    service.complete_entry(animal_id, data, user_id=current_user.user_id)

    return True


@router.post("/{animal_id}/entry")
def add_entry(
    animal_id: int,
    data: NewEntryModel,
    repo: Annotated[SQLAnimalRepository, Depends(get_animal_repository)],
    current_user: Annotated[TokenData, Depends(get_current_user)],
):
    result = repo.add_entry(animal_id, data, user_id=current_user.user_id)

    return result


@router.get("/{animal_id}/entries", response_model=list[AnimalEntryModel])
def get_animal_entries(
    animal_id: int,
    repo: Annotated[SQLAnimalRepository, Depends(get_animal_repository)],
    current_user: Annotated[TokenData, Depends(get_current_user)],
):
    result = repo.get_animal_entries(
        animal_id,
        include_deleted=check_permission(
            current_user, Permission.BROWSE_DELETED_ANIMALS
        ),
    )

    return result


@router.put("/{animal_id}/entries/{entry_id}")
def update_animal_entry(
    animal_id: int,
    entry_id: int,
    data: UpdateAnimalEntryModel,
    repo: Annotated[SQLAnimalRepository, Depends(get_animal_repository)],
):
    """Update an animal entry"""
    try:
        # Verify the entry belongs to the animal
        entries = repo.get_animal_entries(animal_id)
        if not any(entry.id == entry_id for entry in entries):
            raise HTTPException(
                status_code=404,
                detail=f"Entry {entry_id} not found for animal {animal_id}",
            )

        updated_rows = repo.update_animal_entry(entry_id, data)
        if updated_rows == 0:
            raise HTTPException(
                status_code=404, detail=f"Entry {entry_id} not found"
            )

        return {
            "message": "Entry updated successfully",
            "updated_rows": updated_rows,
        }
    except APIException:
        raise
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e)) from e


@router.get("/{animal_id}/warning")
def get_warnings(
    animal_id: int,
    repo: Annotated[SQLAnimalRepository, Depends(get_animal_repository)],
):
    return


@router.post("/{animal_id}/move_to_shelter")
def move_to_shelter(
    animal_id: int,
    data: MoveToShelterRequest,
    repo: Annotated[SQLAnimalRepository, Depends(get_animal_repository)],
    current_user: Annotated[
        TokenData, Depends(require_permission(Permission.EDIT_ANIMAL))
    ],
):
    try:
        if data.date > datetime.now(data.date.tzinfo):
            raise HTTPException(
                status_code=400, detail="La data non può essere nel futuro"
            )

        repo.move_to_shelter(
            animal_id,
            data.date,
            data.structure_id,
            user_id=current_user.user_id,
        )
        return True
    except EntryNotCompleteException as e:
        raise HTTPException(
            status_code=400,
            detail="Ingresso non completato. Imposta una data di uscita.",
        ) from e
    except NotAShelterStructureException as e:
        raise HTTPException(
            status_code=400,
            detail="La struttura selezionata non è un rifugio.",
        ) from e
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e)) from e


@router.post("/{animal_id}/confirm-temporary-adoption")
def confirm_temporary_adoption(
    animal_id: int,
    data: ConfirmTemporaryAdoptionRequest,
    service: Annotated[AnimalService, Depends(get_animal_service)],
    current_user: Annotated[
        TokenData, Depends(require_permission(Permission.MAKE_ADOPTION))
    ],
):
    """Confirm a temporary adoption, updating exit type to final adoption."""
    try:
        service.confirm_temporary_adoption(
            animal_id, data.confirmation_date, user_id=current_user.user_id
        )
        return True
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e)) from e


@router.post("/{animal_id}/undo-temporary-adoption")
def undo_temporary_adoption(
    animal_id: int,
    service: Annotated[AnimalService, Depends(get_animal_service)],
    current_user: Annotated[
        TokenData, Depends(require_permission(Permission.MAKE_ADOPTION))
    ],
):
    """Undo a temporary adoption, adding a rientro entry for the animal."""
    try:
        service.undo_temporary_adoption(
            animal_id, user_id=current_user.user_id
        )
        return True
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e)) from e


class MoveStructureRequest(BaseModel):
    structure_id: int


@router.post("/{animal_id}/move-structure")
def move_animal_to_structure(
    animal_id: int,
    data: MoveStructureRequest,
    repo: Annotated[SQLAnimalRepository, Depends(get_animal_repository)],
    current_user: Annotated[
        TokenData, Depends(require_permission(Permission.EDIT_ANIMAL))
    ],
):
    """Move an animal to another structure. Generates a movement event."""
    try:
        repo.move_to_structure(
            animal_id, data.structure_id, user_id=current_user.user_id
        )
        return True
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e)) from e


@router.post("/{animal_id}/image", response_model=AnimalImageModel)
def upload_animal_image(
    animal_id: int,
    image: UploadFile,
    repo: Annotated[SQLAnimalRepository, Depends(get_animal_repository)],
    storage: Annotated[StorageInterface, Depends(get_image_storage)],
    current_user: Annotated[
        TokenData, Depends(require_permission(Permission.UPLOAD_ANIMAL_IMAGE))
    ],
):
    key = str(uuid4())
    storage.store_file(key, image.file.read())
    result = repo.add_image(
        animal_id=animal_id,
        key=key,
        filename=image.filename or key,
        mimetype=image.content_type or "application/octet-stream",
    )
    return result


@router.get("/{animal_id}/images", response_model=list[AnimalImageModel])
def list_animal_images(
    animal_id: int,
    repo: Annotated[SQLAnimalRepository, Depends(get_animal_repository)],
    current_user: Annotated[TokenData, Depends(get_current_user)],
):
    return repo.get_images(animal_id)


@router.get("/{animal_id}/image/{image_id}", response_class=Response)
def serve_animal_image(
    animal_id: int,
    image_id: int,
    repo: Annotated[SQLAnimalRepository, Depends(get_animal_repository)],
    storage: Annotated[StorageInterface, Depends(get_image_storage)],
):
    try:
        image = repo.get_image(animal_id, image_id)
    except Exception as e:
        raise HTTPException(status_code=404, detail="Image not found") from e
    data = storage.retrieve_file(image.key)
    if data is None:
        raise HTTPException(status_code=404, detail="Image data not found")
    return Response(
        content=data,
        media_type=image.mimetype,
        headers={
            "Content-Disposition": f'inline; filename="{image.filename}"'
        },
    )


@router.put("/{animal_id}/image/{image_id}/profile", response_model=None)
def set_profile_image(
    animal_id: int,
    image_id: int,
    repo: Annotated[SQLAnimalRepository, Depends(get_animal_repository)],
    current_user: Annotated[
        TokenData, Depends(require_permission(Permission.UPLOAD_ANIMAL_IMAGE))
    ],
):
    try:
        repo.set_profile_image(animal_id, image_id)
    except Exception as e:
        raise HTTPException(status_code=404, detail="Image not found") from e
    return Response(status_code=204)


@router.delete("/{animal_id}/image/{image_id}", response_model=None)
def delete_animal_image(
    animal_id: int,
    image_id: int,
    repo: Annotated[SQLAnimalRepository, Depends(get_animal_repository)],
    storage: Annotated[StorageInterface, Depends(get_image_storage)],
    current_user: Annotated[
        TokenData, Depends(require_permission(Permission.UPLOAD_ANIMAL_IMAGE))
    ],
):
    try:
        image = repo.delete_image(animal_id, image_id)
    except Exception as e:
        raise HTTPException(status_code=404, detail="Image not found") from e
    storage.delete_file(image.key)
    return Response(status_code=204)
