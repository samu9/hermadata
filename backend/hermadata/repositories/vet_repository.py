from datetime import date

from pydantic import BaseModel, constr
from sqlalchemy import func, insert, or_, select

from hermadata.database.models import Vet, VetServiceRecord
from hermadata.models import PaginationResult, SearchQuery
from hermadata.repositories import SQLBaseRepository


class VetModel(BaseModel):
    id: int | None = None
    business_name: str = constr(max_length=100)
    fiscal_code: str = constr(
        pattern=r"\d{11}|[A-Z]{6}\d{2}[A-Z]\d{2}[A-Z]\d{3}[A-Z]"
    )
    name: str | None = None
    surname: str | None = None


class SearchVetQuery(SearchQuery):
    term: str | None = None
    fiscal_code: str | None = None
    business_name: str | None = None


class AddMedicalRecordModel(BaseModel):
    causal: str
    price: int
    animal_id: int
    performed_at: date


class SQLVetRepository(SQLBaseRepository):
    def create(self, data: VetModel) -> VetModel:
        dump = data.model_dump(exclude_none=True)
        result = self.session.execute(insert(Vet).values(**dump))

        self.session.flush()

        adopter_id = result.lastrowid

        return VetModel(**dump, id=adopter_id)

    def search(self, query: SearchVetQuery) -> PaginationResult[VetModel]:
        where = []
        if query.fiscal_code is not None:
            where.append(Vet.fiscal_code.like(f"{query.fiscal_code}%"))

        for word in (query.term or "").split():
            where.append(or_(*(
                column.icontains(word, autoescape=True)
                for column in (Vet.business_name, Vet.name, Vet.surname, Vet.fiscal_code)
            )))

        total = self.session.scalar(select(func.count()).select_from(Vet).where(*where))
        stmt = select(Vet).where(*where).order_by(Vet.business_name, Vet.id)
        start = query.from_index or 0
        if query.to_index is not None:
            stmt = stmt.limit(max(0, query.to_index - start))
        result = self.session.scalars(stmt.offset(start))
        return PaginationResult(
            items=[VetModel.model_validate(v, from_attributes=True) for v in result],
            total=total,
        )

    def add_vet_service_record(self, vet_id: int, data: AddMedicalRecordModel):
        record = VetServiceRecord(**data.model_dump(), vet_id=vet_id)
        self.session.add(record)
        self.session.flush()
