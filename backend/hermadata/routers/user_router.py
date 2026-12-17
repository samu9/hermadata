from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException
from fastapi.security import OAuth2PasswordRequestForm

from hermadata.constants import Permission
from hermadata.initializations import (
    get_activity_repository,
    get_current_user,
    get_user_repository,
    get_user_service,
)
from hermadata.models import PaginationResult
from hermadata.permissions import require_superuser
from hermadata.repositories.activity_repository import (
    ActivityFilterQuery,
    ActivityModel,
    SQLActivityRepository,
)
from hermadata.repositories.user_repository import (
    RESTRICTED_USER_FIELDS,
    PermissionModel,
    RoleModel,
    SetUserPermissionsModel,
    SQLUserRepository,
    UpdateUserModel,
    UserListQuery,
    UserPermissionDetailModel,
)
from hermadata.services.user_service import (
    ChangePasswordModel,
    RegisterUserModel,
    TokenData,
    UserModel,
    UserService,
)

router = APIRouter(prefix="/user", tags=["user"])


@router.post("/", response_model=UserModel)
def create_user(
    current_user: Annotated[TokenData, Depends(get_current_user)],
    data: RegisterUserModel,
    service: Annotated[UserService, Depends(get_user_service)],
):
    user = service.register(data)

    return user


@router.get("/", response_model=PaginationResult[UserModel])
def get_all_users(
    query: Annotated[UserListQuery, Depends()],
    current_user: Annotated[TokenData, Depends(get_current_user)],
    service: Annotated[UserService, Depends(get_user_service)],
):
    """Get all users with pagination. Requires authentication."""
    return service.get_all_users(query)


@router.get("/activity", response_model=PaginationResult[ActivityModel])
def get_user_activity(
    query: Annotated[ActivityFilterQuery, Depends()],
    repo: Annotated[SQLActivityRepository, Depends(get_activity_repository)],
    current_user: Annotated[TokenData, Depends(get_current_user)],
):
    """Get animal logs activity for all users."""
    return repo.get_activities(query)


@router.get("/me", response_model=UserModel)
def get_current_user_profile(
    current_user: Annotated[TokenData, Depends(get_current_user)],
    service: Annotated[UserService, Depends(get_user_service)],
):
    """Get current user's profile information"""
    return service.get_user_by_id(current_user.user_id)


@router.post("/register")
def register(
    data: RegisterUserModel,
    service: Annotated[UserService, Depends(get_user_service)],
):
    service.register(data)

    return True


@router.post("/login")
def login(
    form_data: Annotated[OAuth2PasswordRequestForm, Depends()],
    service: Annotated[UserService, Depends(get_user_service)],
):
    login_result = service.login(form_data.username, form_data.password)

    if not login_result:
        raise HTTPException(
            status_code=400, detail="Incorrect username or password"
        )

    # Get user details for the response
    user_details = service.get_user_details(form_data.username)

    return {
        "access_token": login_result,
        "token_type": "bearer",
        "username": user_details.email,
        "is_superuser": user_details.is_superuser,
        "permissions": user_details.permissions,
        "city_codes": user_details.city_codes,
        "entry_types": user_details.entry_types,
    }


@router.get("/roles", response_model=list[RoleModel])
def get_all_roles(
    current_user: Annotated[TokenData, Depends(get_current_user)],
    user_repository: Annotated[
        SQLUserRepository, Depends(get_user_repository)
    ],
):
    """Get all available user roles. Requires authentication."""
    return user_repository.get_all_roles()


@router.get("/permissions", response_model=list[PermissionModel])
def get_all_permissions(
    current_user: Annotated[TokenData, Depends(get_current_user)],
    user_repository: Annotated[
        SQLUserRepository, Depends(get_user_repository)
    ],
):
    """Get all available permissions. Requires authentication."""
    return user_repository.get_all_permissions()


@router.get(
    "/{user_id}/permissions",
    response_model=list[UserPermissionDetailModel],
)
def get_user_permission_details(
    user_id: int,
    current_user: Annotated[TokenData, Depends(require_superuser)],
    user_repository: Annotated[
        SQLUserRepository, Depends(get_user_repository)
    ],
):
    """Get all permissions with their role origin, user-specific override
    and effective state for the given user. Superuser only."""
    if not user_repository.user_exists(user_id):
        raise HTTPException(status_code=404, detail="User not found")
    return user_repository.get_user_permission_details(user_id)


@router.put("/{user_id}/permissions")
def set_user_permissions(
    user_id: int,
    data: SetUserPermissionsModel,
    current_user: Annotated[TokenData, Depends(require_superuser)],
    user_repository: Annotated[
        SQLUserRepository, Depends(get_user_repository)
    ],
):
    """Replace the user-specific permission overrides of a user.
    Superuser only. The user's issued tokens are invalidated, so the
    changes are effective at their next login."""
    if not user_repository.user_exists(user_id):
        raise HTTPException(status_code=404, detail="User not found")

    unknown = user_repository.get_unknown_permission_codes(
        [o.permission_code for o in data.overrides]
    )
    if unknown:
        raise HTTPException(
            status_code=400,
            detail=f"Unknown permission codes: {', '.join(unknown)}",
        )

    user_repository.set_user_permissions(user_id, data)
    return True


@router.put("/{user_id}")
def update(
    user_id: int,
    data: UpdateUserModel,
    current_user: Annotated[TokenData, Depends(get_current_user)],
    user_repository: Annotated[UserService, Depends(get_user_repository)],
):
    if not current_user.is_superuser and current_user.user_id != user_id:
        raise HTTPException(
            status_code=403, detail="Not authorized to update this user"
        )
    restricted = data.model_fields_set & RESTRICTED_USER_FIELDS
    if restricted and not current_user.is_superuser:
        # otherwise a bound user could unbind themselves
        raise HTTPException(
            status_code=403,
            detail=f"Not authorized to change {', '.join(sorted(restricted))}",
        )
    user_repository.update(user_id, data)


@router.post("/{user_id}/password")
def change_password(
    user_id: int,
    data: ChangePasswordModel,
    current_user: Annotated[TokenData, Depends(get_current_user)],
    service: Annotated[UserService, Depends(get_user_service)],
):
    """Change user password with current password verification"""
    # Users can only change their own password, unless they are superuser
    if not current_user.is_superuser and current_user.user_id != user_id:
        raise HTTPException(
            status_code=403, detail="Not authorized to change this password"
        )

    # If user is changing their own password, current_password is required
    if current_user.user_id == user_id and data.current_password is None:
        raise HTTPException(
            status_code=400,
            detail="Current password required when changing your own password",
        )

    # If superuser is changing another user's password, current_password not
    # needed but if provided, it should be verified
    success = service.change_password(
        user_id, data.current_password, data.new_password
    )

    if not success:
        raise HTTPException(
            status_code=400, detail="Current password is incorrect"
        )

    return {"message": "Password changed successfully"}


@router.delete("/{user_id}")
def delete_user(
    user_id: int,
    current_user: Annotated[TokenData, Depends(get_current_user)],
    service: Annotated[UserService, Depends(get_user_service)],
):
    """Delete a user (soft delete). Requires MANAGE_USERS permission."""
    if not current_user.is_superuser:
        if Permission.MANAGE_USERS not in current_user.permissions:
            raise HTTPException(
                status_code=403,
                detail="Not enough permissions",
            )

    # Prevent deleting yourself
    if user_id == current_user.user_id:
        raise HTTPException(
            status_code=400,
            detail="Cannot delete yourself",
        )

    service.delete_user(user_id)
    return True
