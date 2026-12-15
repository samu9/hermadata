from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException

from hermadata.constants import Permission
from hermadata.initializations import (
    get_adopter_repository,
    get_adopter_service,
)
from hermadata.models import PaginationResult
from hermadata.permissions import check_permission, require_permission
from hermadata.repositories.adopter_repository import (
    AdopterActivity,
    AdopterAdoption,
    AdopterDocument,
    AdopterModel,
    AdopterNotFoundException,
    AdopterProfile,
    AdopterSearchQuery,
    AdopterSearchResult,
    SQLAdopterRepository,
)
from hermadata.services.adopter_service import (
    AdopterService,
    NewAdopterRequest,
)
from hermadata.services.user_service import TokenData

router = APIRouter(prefix="/adopter")

BrowseAdoptersUser = Annotated[
    TokenData, Depends(require_permission(Permission.BROWSE_ADOPTERS))
]
AdopterRepository = Annotated[
    SQLAdopterRepository, Depends(get_adopter_repository)
]


def _adopter_not_found() -> HTTPException:
    return HTTPException(status_code=404, detail="Adopter not found")


@router.post("", response_model=AdopterModel)
def create_adopter(
    data: NewAdopterRequest,
    service: Annotated[AdopterService, Depends(get_adopter_service)],
):
    adopter = service.create(data)
    return adopter


@router.get("", response_model=PaginationResult[AdopterSearchResult])
def get_adopter(
    query: Annotated[AdopterSearchQuery, Depends()],
    repo: AdopterRepository,
):
    result = repo.search(query)

    return result


@router.get("/search", response_model=PaginationResult[AdopterSearchResult])
def search_adopter(
    query: Annotated[AdopterSearchQuery, Depends()],
    repo: AdopterRepository,
):
    result = repo.search(query)

    return result


@router.get("/{adopter_id}", response_model=AdopterModel)
def get_adopter_by_id(adopter_id: int, repo: AdopterRepository):
    try:
        return repo.get_by_id(adopter_id)
    except AdopterNotFoundException:
        raise _adopter_not_found() from None


@router.get("/{adopter_id}/profile", response_model=AdopterProfile)
def get_adopter_profile(
    adopter_id: int, repo: AdopterRepository, _: BrowseAdoptersUser
):
    """Adopter details with resolved cities and adoption counters."""
    try:
        return repo.get_profile(adopter_id)
    except AdopterNotFoundException:
        raise _adopter_not_found() from None


@router.get("/{adopter_id}/adoptions", response_model=list[AdopterAdoption])
def get_adopter_adoptions(
    adopter_id: int, repo: AdopterRepository, current_user: BrowseAdoptersUser
):
    """Animals linked to the adopter, active adoptions and past ones."""
    return repo.get_adoptions(
        adopter_id,
        include_deleted_animals=check_permission(
            current_user, Permission.BROWSE_DELETED_ANIMALS
        ),
    )


@router.get("/{adopter_id}/documents", response_model=list[AdopterDocument])
def get_adopter_documents(
    adopter_id: int, repo: AdopterRepository, current_user: BrowseAdoptersUser
):
    """Exit documents (adoption, affido, variation...) of the adopter."""
    return repo.get_documents(
        adopter_id,
        include_deleted_animals=check_permission(
            current_user, Permission.BROWSE_DELETED_ANIMALS
        ),
    )


@router.get("/{adopter_id}/activity", response_model=list[AdopterActivity])
def get_adopter_activity(
    adopter_id: int, repo: AdopterRepository, current_user: BrowseAdoptersUser
):
    """Timeline of the adopter and of their adoptions."""
    try:
        return repo.get_activity(
            adopter_id,
            include_deleted_animals=check_permission(
                current_user, Permission.BROWSE_DELETED_ANIMALS
            ),
        )
    except AdopterNotFoundException:
        raise _adopter_not_found() from None


@router.put("/{adopter_id}", response_model=AdopterModel)
def update_adopter(
    adopter_id: int,
    data: NewAdopterRequest,
    service: Annotated[AdopterService, Depends(get_adopter_service)],
):
    adopter = service.update(adopter_id, data)
    return adopter
