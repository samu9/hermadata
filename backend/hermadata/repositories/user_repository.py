from datetime import datetime

from pydantic import BaseModel, ConfigDict, EmailStr
from sqlalchemy import delete, func, insert, select, update
from sqlalchemy.exc import NoResultFound

from hermadata.constants import EntryType, Permission
from hermadata.database.models import Permission as PermissionEntity
from hermadata.database.models import (
    User,
    UserPermission,
    UserRole,
    UserRolePermission,
)
from hermadata.models import PaginationQuery, PaginationResult
from hermadata.repositories import SQLBaseRepository

# Fields that change what a user can do: only a superuser sets them, and
# changing them invalidates the user's tokens, which carry them
RESTRICTED_USER_FIELDS = {
    "is_superuser",
    "is_active",
    "city_codes",
    "entry_types",
}


class CreateUserModel(BaseModel):
    email: EmailStr
    hashed_password: str
    role_name: str | None = None
    name: str | None = None
    surname: str | None = None
    city_codes: list[str] | None = None
    entry_types: list[EntryType] | None = None
    is_active: bool = True


class UpdateUserModel(BaseModel):
    name: str | None = None
    surname: str | None = None
    email: EmailStr | None = None
    city_codes: list[str] | None = None
    entry_types: list[EntryType] | None = None
    is_active: bool | None = None
    is_superuser: bool | None = None


class UserModel(BaseModel):
    id: int
    name: str | None = None
    surname: str | None = None
    email: str
    is_active: bool
    is_superuser: bool
    role_name: str | None = None
    city_codes: list[str] | None = None
    entry_types: list[EntryType] | None = None
    created_at: datetime
    updated_at: datetime | None = None
    permissions: list[Permission] = []
    model_config = ConfigDict(from_attributes=True)


class UserListQuery(PaginationQuery):
    pass


class RoleModel(BaseModel):
    id: int
    name: str

    model_config = ConfigDict(from_attributes=True)


class PermissionModel(BaseModel):
    code: str
    description: str | None = None

    model_config = ConfigDict(from_attributes=True)


class UserPermissionOverride(BaseModel):
    permission_code: str
    # True = explicitly granted, False = explicitly revoked
    granted: bool


class SetUserPermissionsModel(BaseModel):
    overrides: list[UserPermissionOverride] = []


class UserPermissionDetailModel(BaseModel):
    code: str
    description: str | None = None
    # permission granted by the user's role
    from_role: bool
    # None = inherit from role, True = granted, False = revoked
    override: bool | None = None
    effective: bool


class SQLUserRepository(SQLBaseRepository):
    def _get_role_id_by_name(self, role_name: str | None) -> int | None:
        """Get role ID by role name"""
        if role_name is None:
            return None
        try:
            result = self.session.execute(
                select(UserRole.id).where(UserRole.name == role_name)
            ).scalar_one()
            return result
        except NoResultFound:
            return None

    def create(self, data: CreateUserModel) -> int:
        # Get role_id from role_name
        role_id = self._get_role_id_by_name(data.role_name)

        # Create user data without role_name but with role_id
        user_data = data.model_dump(mode="json", exclude={"role_name"})
        user_data["role_id"] = role_id

        result = self.add_entity(User, **user_data)
        return result.id

    def get_for_login(self, email: EmailStr) -> str:
        return self.session.execute(
            select(User.hashed_password).where(
                User.email == email, User.deleted_at.is_(None)
            )
        ).scalar_one()

    def get_by_email(self, email: EmailStr) -> UserModel:
        result = self.session.execute(
            select(User, UserRole.name.label("role_name"))
            .outerjoin(UserRole, User.role_id == UserRole.id)
            .where(User.email == email, User.deleted_at.is_(None))
        ).first()

        if result is None:
            raise NoResultFound("User not found")

        user_data, role_name = result

        permissions = self.get_user_permissions(
            user_data.id, user_data.role_id
        )

        user = UserModel(
            id=user_data.id,
            name=user_data.name,
            surname=user_data.surname,
            email=user_data.email,
            permissions=permissions,
            role_name=role_name,
            city_codes=user_data.city_codes,
            entry_types=user_data.entry_types,
            is_active=user_data.is_active,
            is_superuser=user_data.is_superuser,
            created_at=user_data.created_at,
            updated_at=user_data.updated_at,
        )

        return user

    def get_by_id(self, id: int) -> User:
        result = self.session.execute(
            select(User, UserRole.name.label("role_name"))
            .outerjoin(UserRole, User.role_id == UserRole.id)
            .where(User.id == id, User.deleted_at.is_(None))
        ).first()

        if result is None:
            raise NoResultFound("User not found")

        user, role_name = result
        # Add role_name as attribute to user object
        user.role_name = role_name
        # user.city_codes is already populated by SQLAlchemy
        # because it's in the model

        # Get effective permissions (role + user-specific overrides)
        permissions = self.get_user_permissions(user.id, user.role_id)
        user.permissions = permissions

        return user

    def _get_role_permission_codes(self, role_id: int | None) -> set[str]:
        """Get all permission codes granted by a given role"""
        if role_id is None:
            return set()

        result = (
            self.session.execute(
                select(UserRolePermission.permission_code).where(
                    UserRolePermission.role_id == role_id
                )
            )
            .scalars()
            .all()
        )

        return set(result)

    def _get_user_overrides(self, user_id: int) -> dict[str, bool]:
        """Get the user-specific permission overrides as code -> granted"""
        result = self.session.execute(
            select(UserPermission.permission_code, UserPermission.granted)
            .where(UserPermission.user_id == user_id)
            .order_by(UserPermission.id)
        ).all()

        return {row.permission_code: row.granted for row in result}

    def get_user_permissions(
        self, user_id: int, role_id: int | None
    ) -> list[str]:
        """Get the effective permission codes for a user.

        effective = (role permissions | granted overrides) - revoked overrides
        """
        effective = self._get_role_permission_codes(role_id)
        for code, granted in self._get_user_overrides(user_id).items():
            if granted:
                effective.add(code)
            else:
                effective.discard(code)

        return sorted(effective)

    def get_user_permission_details(
        self, user_id: int
    ) -> list[UserPermissionDetailModel]:
        """Get all permissions, with role origin, override and effective
        state for the given user"""
        role_id = self.session.execute(
            select(User.role_id).where(
                User.id == user_id, User.deleted_at.is_(None)
            )
        ).one()[0]

        role_codes = self._get_role_permission_codes(role_id)
        overrides = self._get_user_overrides(user_id)

        permissions = (
            self.session.execute(
                select(PermissionEntity).order_by(PermissionEntity.code)
            )
            .scalars()
            .all()
        )

        details = []
        for permission in permissions:
            from_role = permission.code in role_codes
            override = overrides.get(permission.code)
            details.append(
                UserPermissionDetailModel(
                    code=permission.code,
                    description=permission.description,
                    from_role=from_role,
                    override=override,
                    effective=from_role if override is None else override,
                )
            )

        return details

    def set_user_permissions(
        self, user_id: int, data: SetUserPermissionsModel
    ):
        """Replace all the permission overrides of a user"""
        # last occurrence wins on duplicated codes
        overrides = {o.permission_code: o.granted for o in data.overrides}

        self.session.execute(
            delete(UserPermission).where(UserPermission.user_id == user_id)
        )
        if overrides:
            self.session.execute(
                insert(UserPermission),
                [
                    {
                        "user_id": user_id,
                        "permission_code": code,
                        "granted": granted,
                    }
                    for code, granted in overrides.items()
                ],
            )
        # force the user to log in again to pick up the new permissions
        self.session.execute(
            update(User)
            .values(token_version=User.token_version + 1)
            .where(User.id == user_id)
        )
        self.session.flush()

    def get_token_version(self, user_id: int) -> int | None:
        """Return the current token version of a non-deleted user, or None
        if the user doesn't exist"""
        return self.session.execute(
            select(User.token_version).where(
                User.id == user_id, User.deleted_at.is_(None)
            )
        ).scalar_one_or_none()

    def user_exists(self, user_id: int) -> bool:
        """Return True if a non-deleted user with the given id exists"""
        result = self.session.execute(
            select(func.count())
            .select_from(User)
            .where(User.id == user_id, User.deleted_at.is_(None))
        ).scalar_one()

        return result > 0

    def get_unknown_permission_codes(self, codes: list[str]) -> list[str]:
        """Return the codes that don't exist in the permissions table"""
        if not codes:
            return []
        existing = set(
            self.session.execute(
                select(PermissionEntity.code).where(
                    PermissionEntity.code.in_(codes)
                )
            )
            .scalars()
            .all()
        )
        return sorted(set(codes) - existing)

    def get_all_roles(self) -> list[RoleModel]:
        """Get all roles"""
        result = self.session.execute(select(UserRole)).scalars().all()

        return [
            RoleModel.model_validate(role, from_attributes=True)
            for role in result
        ]

    def update(self, user_id: int, data: UpdateUserModel):
        values = data.model_dump(mode="json", exclude_none=True)
        restricted = values.keys() & RESTRICTED_USER_FIELDS
        if restricted:
            current = self.session.execute(
                select(*(getattr(User, f) for f in restricted)).where(
                    User.id == user_id
                )
            ).one_or_none()
            if current is not None and any(
                current._mapping[f] != values[f] for f in restricted
            ):
                # the token carries them: force a new login to apply them
                values["token_version"] = User.token_version + 1
        self.session.execute(
            update(User)
            .values(values)
            .where(User.id == user_id, User.deleted_at.is_(None))
        )

    def update_password(self, user_id: int, hashed_password: str):
        """Update user password with hashed password"""
        self.session.execute(
            update(User)
            .values(hashed_password=hashed_password)
            .where(User.id == user_id, User.deleted_at.is_(None))
        )

    def delete(self, user_id: int):
        """Soft delete user by setting deleted_at"""
        self.session.execute(
            update(User)
            .values(deleted_at=datetime.now())
            .where(User.id == user_id)
        )

    def get_all(self, query: UserListQuery) -> PaginationResult[UserModel]:
        """Get all users with pagination"""
        # Base query for users with role information
        base_query = (
            select(User, UserRole.name.label("role_name"))
            .outerjoin(UserRole, User.role_id == UserRole.id)
            .where(User.deleted_at.is_(None))
        )

        # Count total users
        count_query = (
            select(func.count())
            .select_from(User)
            .where(User.deleted_at.is_(None))
        )
        total = self.session.execute(count_query).scalar_one()

        # Apply pagination
        if query.from_index is not None and query.to_index is not None:
            limit = query.to_index - query.from_index + 1
            base_query = base_query.offset(query.from_index).limit(limit)

        # Apply sorting if specified
        if query.sort_field and hasattr(User, query.sort_field):
            sort_column = getattr(User, query.sort_field)
            if query.sort_order == -1:
                sort_column = sort_column.desc()
            base_query = base_query.order_by(sort_column)
        else:
            # Default sort by id
            base_query = base_query.order_by(User.id)

        # Execute query
        result = self.session.execute(base_query).all()

        # Convert to UserModel instances
        user_models = []
        for user, role_name in result:
            permissions = self.get_user_permissions(user.id, user.role_id)

            user_data = UserModel(
                id=user.id,
                name=user.name,
                surname=user.surname,
                email=user.email,
                permissions=permissions,
                role_name=role_name,
                city_codes=user.city_codes,
                entry_types=user.entry_types,
                is_active=user.is_active,
                is_superuser=user.is_superuser,
                created_at=user.created_at,
                updated_at=user.updated_at,
            )

            user_models.append(user_data)

        return PaginationResult(items=user_models, total=total)

    def get_all_permissions(self) -> list[PermissionModel]:
        """Get all available permissions with their codes and descriptions"""
        query = select(PermissionEntity)
        result = self.session.execute(query).scalars().all()

        return [
            PermissionModel(
                code=permission.code, description=permission.description
            )
            for permission in result
        ]

    def email_exists(self, email: EmailStr) -> bool:
        """Return True if a user with the given email already exists"""
        result = self.session.execute(
            select(func.count()).select_from(User).where(User.email == email)
        ).scalar_one()

        return result > 0
