from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException

from hermadata.constants import Permission
from hermadata.initializations import get_vet_repository
from hermadata.models import PaginationResult
from hermadata.permissions import require_permission
from hermadata.repositories.vet_repository import (
    NewVetDocument,
    SearchVetQuery,
    SQLVetRepository,
    VetDocumentModel,
    VetDocumentNotFoundException,
    VetModel,
    VetNotFoundException,
    VetProfile,
    VetSearchResult,
)
from hermadata.services.user_service import TokenData

router = APIRouter(prefix="/vet")

VetRepository = Annotated[SQLVetRepository, Depends(get_vet_repository)]
BrowseVetsUser = Annotated[
    TokenData, Depends(require_permission(Permission.BROWSE_VETS))
]
EditVetUser = Annotated[
    TokenData, Depends(require_permission(Permission.EDIT_VET))
]
UploadVetDocumentUser = Annotated[
    TokenData, Depends(require_permission(Permission.UPLOAD_VET_DOCUMENT))
]


def _vet_not_found() -> HTTPException:
    return HTTPException(status_code=404, detail="Vet not found")


@router.post("", response_model=VetModel)
def create_vet(data: VetModel, repo: VetRepository, _: EditVetUser):
    return repo.create(data)


@router.get("/search", response_model=PaginationResult[VetSearchResult])
def search_vet(
    query: Annotated[SearchVetQuery, Depends()],
    repo: VetRepository,
    _: BrowseVetsUser,
):
    return repo.search(query)


@router.get("/{vet_id}", response_model=VetModel)
def get_vet(vet_id: int, repo: VetRepository, _: BrowseVetsUser):
    try:
        return repo.get_by_id(vet_id)
    except VetNotFoundException:
        raise _vet_not_found() from None


@router.get("/{vet_id}/profile", response_model=VetProfile)
def get_vet_profile(vet_id: int, repo: VetRepository, _: BrowseVetsUser):
    """Vet details with the resolved city and document counters."""
    try:
        return repo.get_profile(vet_id)
    except VetNotFoundException:
        raise _vet_not_found() from None


@router.put("/{vet_id}", response_model=VetModel)
def update_vet(
    vet_id: int, data: VetModel, repo: VetRepository, _: EditVetUser
):
    try:
        return repo.update(vet_id, data)
    except VetNotFoundException:
        raise _vet_not_found() from None


@router.get("/{vet_id}/documents", response_model=list[VetDocumentModel])
def get_vet_documents(vet_id: int, repo: VetRepository, _: BrowseVetsUser):
    try:
        return repo.get_documents(vet_id)
    except VetNotFoundException:
        raise _vet_not_found() from None


@router.post("/{vet_id}/documents", response_model=VetDocumentModel)
def add_vet_document(
    vet_id: int,
    data: NewVetDocument,
    repo: VetRepository,
    _: UploadVetDocumentUser,
):
    """Link a file uploaded through POST /document to the vet."""
    try:
        return repo.add_document(vet_id, data)
    except VetNotFoundException:
        raise _vet_not_found() from None


@router.delete("/{vet_id}/documents/{vet_document_id}", response_model=None)
def delete_vet_document(
    vet_id: int,
    vet_document_id: int,
    repo: VetRepository,
    _: UploadVetDocumentUser,
):
    try:
        repo.soft_delete_document(vet_id, vet_document_id)
    except VetDocumentNotFoundException:
        raise HTTPException(
            status_code=404, detail="Vet document not found"
        ) from None
