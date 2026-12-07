from datetime import date
from typing import Annotated

from codicefiscale import codicefiscale
from fastapi import Depends
from pydantic import BaseModel, StringConstraints
from sqlalchemy.orm import Session

from hermadata.dependancies import get_db_session
from hermadata.errors import InvalidFiscalCodeException
from hermadata.models import PaginationResult
from hermadata.repositories.adopter_repository import (
    AdopterModel,
    AdopterSearchQuery,
    IDDocumentType,
    NewAdopter,
    SQLAdopterRepository,
)
from hermadata.repositories.city_repository import SQLCityRepository


class NewAdopterRequest(BaseModel):
    """Model for adopter data coming from frontend (without birth fields)."""

    name: Annotated[str, StringConstraints(to_upper=True)]
    surname: Annotated[str, StringConstraints(to_upper=True)]
    residence_city_code: str
    fiscal_code: Annotated[str, StringConstraints(to_upper=True)]
    phone: Annotated[str, StringConstraints(pattern=r"[\d\+\. ]+")]
    document_type: IDDocumentType
    document_number: str
    document_release_date: date | None = None
    document_issuer: (
        Annotated[
            str, StringConstraints(strip_whitespace=True, max_length=255)
        ]
        | None
    ) = None


class CompleteNewAdopter(NewAdopterRequest):
    """Complete adopter model with birth fields for database storage."""

    birth_date: date
    birth_city_code: str


class AdopterService:
    FOREIGN_PROVINCE_CODE = "EE"
    FOREIGN_CITY_NAME = "STATO ESTERO"

    def __init__(
        self,
        adopter_repository: SQLAdopterRepository,
        city_repository: SQLCityRepository,
    ) -> None:
        self.adopter_repository = adopter_repository
        self.city_repository = city_repository

    def __call__(self, session: Annotated[Session, Depends(get_db_session)]):
        self.adopter_repository(session)
        self.city_repository(session)
        return self

    def _validate_birth_city_code(
        self,
        city_code: str,
        city_name: str | None = None,
        province_code: str | None = None,
    ) -> str:
        """Validate that the birth city code exists in the database.

        For foreign-born individuals, the codice fiscale encodes the country
        with a code starting with 'Z'. If the code is not yet in the database,
        it is automatically created under province 'EE' (STATO ESTERO).

        For individuals born in historical/suppressed Italian municipalities
        decoded by codicefiscale, the missing comune is automatically created
        using the decoded name and province.

        Args:
            city_code: The city code to validate
            city_name: Optional decoded municipality name
            province_code: Optional decoded two-letter province code

        Returns:
            The validated city code

        Raises:
            ValueError: If the city code doesn't exist in the database and
                cannot be created
        """
        if not city_code:
            raise ValueError("Birth city code cannot be empty")

        if not self.city_repository.city_exists(city_code):
            if city_code.startswith("Z"):
                self.city_repository.create_comune(
                    code=city_code,
                    name=self.FOREIGN_CITY_NAME,
                    provincia=self.FOREIGN_PROVINCE_CODE,
                )
            elif city_name and province_code:
                self.city_repository.create_comune(
                    code=city_code,
                    name=city_name,
                    provincia=province_code,
                )
            else:
                raise ValueError(
                    f"Birth city code '{city_code}' not found in database"
                )

        return city_code

    def _build_repo_adopter(self, data: NewAdopterRequest) -> NewAdopter:
        """Validate a request and derive the full repository adopter model.

        Birth date and birth city are decoded from the fiscal code; both the
        birth and residence city codes are validated against the database.
        """
        if not codicefiscale.is_valid(data.fiscal_code):
            raise InvalidFiscalCodeException()

        decoded = codicefiscale.decode(data.fiscal_code)
        birth_date = decoded.get("birthdate")
        birth_place = decoded.get("birthplace") or {}
        birth_place_code = birth_place.get("code")

        # Validate that both city codes exist in the database
        validated_birth_city_code = self._validate_birth_city_code(
            birth_place_code,
            city_name=birth_place.get("name"),
            province_code=birth_place.get("province"),
        )

        # Also validate residence city code
        if not self.city_repository.city_exists(data.residence_city_code):
            raise ValueError(
                f"Residence city code '{data.residence_city_code}' "
                f"not found in database"
            )

        return NewAdopter(
            **data.model_dump(exclude_unset=True),
            birth_city_code=validated_birth_city_code,
            birth_date=birth_date,
        )

    def create(self, data: NewAdopterRequest) -> AdopterModel:
        """Create a new adopter."""
        repo_data = self._build_repo_adopter(data)

        return self.adopter_repository.create(repo_data)

    def update(self, adopter_id: int, data: NewAdopterRequest) -> AdopterModel:
        """Update an adopter and flag its rendered documents as stale."""
        repo_data = self._build_repo_adopter(data)

        self.adopter_repository.update(adopter_id, repo_data)
        self.adopter_repository.mark_adopter_documents_dirty(adopter_id)

        return self.adopter_repository.get_by_id(adopter_id)

    def search(
        self, query: AdopterSearchQuery
    ) -> PaginationResult[AdopterModel]:
        """Search for adopters based on query parameters."""
        return self.adopter_repository.search(query)
