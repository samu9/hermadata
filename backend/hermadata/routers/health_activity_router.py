from datetime import date
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response
from pydantic import BaseModel

from hermadata.constants import HealthActivityCategory, Permission
from hermadata.initializations import (
    get_document_repository,
    get_health_activity_repository,
    get_health_booklet_service,
)
from hermadata.permissions import require_any_permission, require_permission
from hermadata.repositories.document_repository import SQLDocumentRepository
from hermadata.repositories.health_activity_repository import (
    HealthActivityRead,
    HealthActivityWrite,
    HealthVetOption,
    SQLHealthActivityRepository,
    VetHealthActivityRead,
)
from hermadata.routers.document_router import DocumentUrlResponse, document_url
from hermadata.services.health_booklet_service import HealthBookletService

router = APIRouter(
    prefix="/animal/{animal_id}/health-activities", tags=["health-activities"]
)
# Endpoints of the health register not tied to one animal
common_router = APIRouter(
    prefix="/health-activities", tags=["health-activities"]
)
booklet_router = APIRouter(tags=["health-activities"])
vet_router = APIRouter(prefix="/vet/{vet_id}", tags=["health-activities"])

Repository = Annotated[
    SQLHealthActivityRepository, Depends(get_health_activity_repository)
]
CanWrite = Depends(
    require_any_permission(
        Permission.CREATE_HEALTH_ACTIVITY, Permission.EDIT_HEALTH_ACTIVITY
    )
)


class AttachHealthDocument(BaseModel):
    document_id: int


@router.get(
    "",
    response_model=list[HealthActivityRead],
    dependencies=[
        Depends(require_permission(Permission.BROWSE_HEALTH_ACTIVITY))
    ],
)
def list_activities(
    animal_id: int,
    repo: Repository,
    description: str | None = None,
    from_date: date | None = None,
    to_date: date | None = None,
    category: Annotated[list[HealthActivityCategory] | None, Query()] = None,
):
    return repo.list_activities(
        animal_id, description, from_date, to_date, categories=category
    )


@router.post(
    "",
    response_model=HealthActivityRead,
    status_code=201,
    dependencies=[
        Depends(require_permission(Permission.CREATE_HEALTH_ACTIVITY))
    ],
)
def create_activity(
    animal_id: int,
    data: HealthActivityWrite,
    repo: Repository,
):
    return repo.create(animal_id, data)


@router.put(
    "/{activity_id}",
    response_model=HealthActivityRead,
    dependencies=[
        Depends(require_permission(Permission.EDIT_HEALTH_ACTIVITY))
    ],
)
def update_activity(
    animal_id: int,
    activity_id: int,
    data: HealthActivityWrite,
    repo: Repository,
):
    return repo.update(animal_id, activity_id, data)


@router.delete(
    "/{activity_id}",
    status_code=204,
    dependencies=[
        Depends(require_permission(Permission.DELETE_HEALTH_ACTIVITY))
    ],
)
def delete_activity(animal_id: int, activity_id: int, repo: Repository):
    repo.delete(animal_id, activity_id)


@router.post(
    "/{activity_id}/documents",
    response_model=HealthActivityRead,
    status_code=201,
    # Attaching right after creating the event is part of creating it
    dependencies=[CanWrite],
)
def attach_document(
    animal_id: int,
    activity_id: int,
    data: AttachHealthDocument,
    repo: Repository,
):
    return repo.attach_document(animal_id, activity_id, data.document_id)


@router.delete(
    "/{activity_id}/documents/{link_id}",
    response_model=HealthActivityRead,
    dependencies=[
        Depends(require_permission(Permission.EDIT_HEALTH_ACTIVITY))
    ],
)
def detach_document(
    animal_id: int, activity_id: int, link_id: int, repo: Repository
):
    return repo.detach_document(animal_id, activity_id, link_id)


@router.get(
    "/{activity_id}/documents/{link_id}",
    response_model=DocumentUrlResponse,
    # Whoever reads the register can open its documents, without the
    # generic download permission
    dependencies=[
        Depends(require_permission(Permission.BROWSE_HEALTH_ACTIVITY))
    ],
)
def open_document(
    animal_id: int,
    activity_id: int,
    link_id: int,
    request: Request,
    repo: Repository,
    doc_repo: Annotated[
        SQLDocumentRepository, Depends(get_document_repository)
    ],
):
    document_id = repo.get_document_id(animal_id, activity_id, link_id)
    doc = doc_repo.get_document_download_data(document_id)
    if doc is None:
        raise HTTPException(404, "Documento non trovato")
    return document_url(document_id, doc, doc_repo, request)


@common_router.get(
    "/vets", response_model=list[HealthVetOption], dependencies=[CanWrite]
)
def vet_options(repo: Repository, q: str | None = None):
    """Vets to link to a vaccine or visit, without the vet registry
    permission."""
    return repo.vet_options(q)


@vet_router.get(
    "/health-activities",
    response_model=list[VetHealthActivityRead],
    dependencies=[
        Depends(require_permission(Permission.BROWSE_VETS)),
        Depends(require_permission(Permission.BROWSE_HEALTH_ACTIVITY)),
    ],
)
def list_vet_activities(
    vet_id: int,
    repo: Repository,
    category: Annotated[list[HealthActivityCategory] | None, Query()] = None,
):
    """Health events of every animal the vet vaccinated or visited."""
    return repo.list_by_vet(vet_id, categories=category)


@booklet_router.get(
    "/animal/{animal_id}/health-booklet",
    dependencies=[
        Depends(require_permission(Permission.BROWSE_HEALTH_ACTIVITY))
    ],
)
def health_booklet(
    animal_id: int,
    service: Annotated[
        HealthBookletService, Depends(get_health_booklet_service)
    ],
):
    filename, pdf = service.render(animal_id)
    return Response(
        content=pdf,
        media_type="application/pdf",
        headers={"X-filename": filename},
    )
