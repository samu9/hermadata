from datetime import date
from typing import Annotated

from fastapi import Depends
from sqlalchemy.exc import NoResultFound
from sqlalchemy.orm import Session

from hermadata.constants import (
    RERENDERABLE_DOC_KIND_CODES,
    AnimalEvent,
    DocKindCode,
    ExitType,
)
from hermadata.dependancies import get_db_session
from hermadata.reports.report_generator import (
    AnimalListReportRow,
    ReportAnimalEntryVariables,
    ReportAnimalListVariables,
    ReportGenerator,
)
from hermadata.repositories.animal.animal_repository import (
    DocumentNotRerenderableException,
    SQLAnimalRepository,
)
from hermadata.repositories.animal.models import (
    AnimalDaysQuery,
    AnimalEntriesQuery,
    AnimalExit,
    AnimalExitsQuery,
    AnimalListReportExtraField,
    AnimalLogModel,
    AnimalOverviewQuery,
    AnimalSearchModel,
    CompleteEntryModel,
    NewAnimalDocument,
    NewAnimalLogModel,
    UpdateAnimalModel,
)
from hermadata.repositories.document_repository import (
    NewDocument,
    SQLDocumentRepository,
)
from hermadata.storage.base import StorageInterface


class AnimalService:
    def __init__(
        self,
        animal_repository: SQLAnimalRepository,
        document_repository: SQLDocumentRepository,
        report_generator: ReportGenerator,
        storage: StorageInterface,
    ) -> None:
        self.animal_repository = animal_repository
        self.document_repository = document_repository
        self.report_generator = report_generator
        self.storage = storage

        self.document_kind_ids: dict[DocKindCode, int] = {}

    def __call__(self, session: Annotated[Session, Depends(get_db_session)]):
        self.animal_repository(session)
        self.document_repository(session)
        return self

    def _init_document_kind_ids_map(self):
        data = self.document_repository.get_document_kinds()
        for d in data:
            if d.code in DocKindCode:
                self.document_kind_ids[DocKindCode(d.code)] = d.id

    def update(
        self,
        animal_id: int,
        data: UpdateAnimalModel,
        user_id: int | None = None,
        allow_chip_override: bool = False,
    ):
        affected = self.animal_repository.update(
            animal_id, data, user_id, allow_chip_override=allow_chip_override
        )

        if not affected:
            raise Exception(f"no animals affected by update, {animal_id=}")

        return affected

    def add_log(
        self, animal_id: int, data: NewAnimalLogModel
    ) -> AnimalLogModel:
        return self.animal_repository.add_log(animal_id, data)

    def get_logs(self, animal_id: int) -> list[AnimalLogModel]:
        return self.animal_repository.get_logs(animal_id)

    def soft_delete(self, animal_id: int):
        self.animal_repository.soft_delete_animal(animal_id)

    def restore(self, animal_id: int) -> int:
        return self.animal_repository.restore_animal(animal_id)

    def complete_entry(
        self,
        animal_id: int,
        data: CompleteEntryModel,
        user_id: int | None = None,
    ):
        self.animal_repository.complete_entry(animal_id, data, user_id)

    def generate_entry_report(self, entry_id: int):
        entry = self.animal_repository.get_animal_entry(entry_id)

        report = self.report_generator.build_animal_entry_report(
            ReportAnimalEntryVariables(
                city=entry.origin_city_name,
                animal_name=entry.animal_name,
                animal_type=entry.animal_race,
                entry_date=entry.entry_date,
            )
        )

        filename = (
            f"ingresso_{entry.animal_name}_"
            f"{entry.entry_date.strftime('%Y-%m-%d')}.pdf"
        )

        document_id = self.document_repository.new_document(
            NewDocument(
                filename=filename,
                data=report,
                mimetype="application/pdf",
                is_uploaded=False,
            )
        )

        self.animal_repository.new_document(
            entry.animal_id,
            NewAnimalDocument(
                document_id=document_id,
                document_kind_code=DocKindCode.comunicazione_ingresso,
                title="ingresso",
                animal_entry_id=entry.id,
            ),
        )

    def exit(
        self, animal_id: int, data: AnimalExit, user_id: int | None = None
    ):
        # The exited entry, not the current one: exiting a back-filled
        # past stay moves the current flag back to the latest stay.
        animal_entry_id = self.animal_repository.exit(
            animal_id, data, user_id
        )

        if data.exit_type == ExitType.temporary_adoption:
            self.generate_adoption_report(
                animal_id, animal_entry_id, temporary=True
            )
        elif data.exit_type in (ExitType.adoption, ExitType.custody):
            self.generate_adoption_report(animal_id, animal_entry_id)

        self.generate_variation_report(animal_id, animal_entry_id)

    def delete_exit(self, animal_id: int, user_id: int | None = None):
        self.animal_repository.delete_exit(animal_id, user_id)

    def days_report(
        self,
        query: AnimalDaysQuery,
        allowed_entry_types: list[str] | None = None,
    ):
        animal_days = self.animal_repository.count_animal_days(
            query, allowed_entry_types
        )
        filename, report = (
            self.report_generator.generate_animal_days_count_report(
                query, animal_days
            )
        )
        return filename, report

    def animal_list_report(
        self,
        query: AnimalSearchModel,
        allowed_city_codes: list[str] | None = None,
        extra_fields: list[AnimalListReportExtraField] | None = None,
        allowed_entry_types: list[str] | None = None,
    ):
        items = self.animal_repository.search_for_list_report(
            query, allowed_city_codes, allowed_entry_types
        )
        variables = ReportAnimalListVariables(
            items=[AnimalListReportRow(**i.model_dump()) for i in items],
            total=len(items),
            extra_fields=extra_fields or [],
        )
        pdf = self.report_generator.build_animal_list_report(variables)
        return "elenco_animali.pdf", pdf

    def entries_report(
        self,
        query: AnimalEntriesQuery,
        allowed_entry_types: list[str] | None = None,
    ):
        entries = self.animal_repository.count_animal_entries(
            query, allowed_entry_types
        )

        filename, report = (
            self.report_generator.generate_animal_entries_report(
                query, entries
            )
        )

        return filename, report

    def exits_report(
        self,
        query: AnimalExitsQuery,
        allowed_entry_types: list[str] | None = None,
    ):
        entries = self.animal_repository.count_animal_exits(
            query, allowed_entry_types
        )

        filename, report = self.report_generator.generate_animal_exits_report(
            query, entries
        )

        return filename, report

    def overview_report(
        self,
        query: AnimalOverviewQuery,
        allowed_entry_types: list[str] | None = None,
    ):
        data = self.animal_repository.get_animal_overview(
            query, allowed_entry_types
        )

        return self.report_generator.generate_animal_overview_report(
            query, data
        )

    def generate_adoption_report(
        self,
        animal_id: int,
        animal_entry_id: int,
        temporary: bool = False,
    ):
        variables = self.animal_repository.get_adoption_report_variables(
            animal_id, animal_entry_id
        )

        if temporary:
            variables.title = "DOCUMENTO DI ADOZIONE TEMPORANEA"

        pdf = self.report_generator.build_adoption_report(variables)

        doc_title = (
            f"Adozione Temporanea {variables.animal.chip_code}"
            if temporary
            else f"Adozione {variables.animal.chip_code}"
        )

        new_document_id = self.document_repository.new_document(
            data=NewDocument(
                storage_service=self.document_repository.selected_storage,
                filename=f"adozione_{variables.animal.chip_code}.pdf",
                data=pdf,
                mimetype="application/pdf",
                is_uploaded=False,
            )
        )

        self.animal_repository.new_document(
            animal_id=animal_id,
            data=NewAnimalDocument(
                document_id=new_document_id,
                document_kind_code=DocKindCode.adozione,
                title=doc_title,
                animal_entry_id=animal_entry_id,
            ),
        )

    def confirm_temporary_adoption(
        self,
        animal_id: int,
        confirmation_date: date,
        user_id: int | None = None,
    ):
        """Confirm a temporary adoption: update exit_type to adoption
        and generate final document."""
        variables = self.animal_repository.confirm_temporary_adoption(
            animal_id, confirmation_date, user_id
        )

        animal_entry_id = self.animal_repository.get_current_entry_id(
            animal_id
        )

        pdf = self.report_generator.build_adoption_report(variables)

        new_document_id = self.document_repository.new_document(
            data=NewDocument(
                storage_service=self.document_repository.selected_storage,
                filename=f"adozione_{variables.animal.chip_code}.pdf",
                data=pdf,
                mimetype="application/pdf",
                is_uploaded=False,
            )
        )

        self.animal_repository.new_document(
            animal_id=animal_id,
            data=NewAnimalDocument(
                document_id=new_document_id,
                document_kind_code=DocKindCode.adozione,
                title=f"Adozione {variables.animal.chip_code}",
                animal_entry_id=animal_entry_id,
            ),
        )

        self.generate_variation_report(animal_id, animal_entry_id)

    def undo_temporary_adoption(
        self, animal_id: int, user_id: int | None = None
    ):
        """Undo a temporary adoption: add rientro entry for the animal."""
        self.animal_repository.undo_temporary_adoption(animal_id, user_id)

    def generate_variation_report(self, animal_id: int, animal_entry_id: int):
        variables = self.animal_repository.get_variation_report_variables(
            animal_id=animal_id, animal_entry_id=animal_entry_id
        )

        pdf = self.report_generator.build_variation_report(variables)

        new_document_id = self.document_repository.new_document(
            data=NewDocument(
                storage_service=self.document_repository.selected_storage,
                filename=f"variazione_{variables.animal.chip_code}.pdf",
                data=pdf,
                mimetype="application/pdf",
                is_uploaded=False,
            )
        )

        self.animal_repository.new_document(
            animal_id=animal_id,
            data=NewAnimalDocument(
                document_id=new_document_id,
                document_kind_code=DocKindCode.variazione,
                title="Variazione",
                animal_entry_id=animal_entry_id,
            ),
        )

    def rerender_document(
        self, animal_id: int, document_id: int, user_id: int | None = None
    ):
        """Regenerate an entry-tied rendered document from current data.

        Soft-deletes the stale document and produces a fresh one tied to the
        same entry. Only CI / AD / VA kinds have generators.
        """
        info = self.animal_repository.get_document_rerender_info(
            animal_id, document_id
        )
        if info is None:
            raise NoResultFound("document not found")

        kind_code, animal_entry_id, entry_exit_type = info
        if (
            kind_code not in RERENDERABLE_DOC_KIND_CODES
            or animal_entry_id is None
        ):
            raise DocumentNotRerenderableException(
                f"document kind {kind_code} cannot be re-rendered"
            )

        # Soft-delete the stale document before producing the fresh one.
        self.animal_repository.soft_delete_document(animal_id, document_id)

        if kind_code == DocKindCode.comunicazione_ingresso.value:
            self.generate_entry_report(animal_entry_id)
        elif kind_code == DocKindCode.adozione.value:
            self.generate_adoption_report(
                animal_id,
                animal_entry_id,
                temporary=entry_exit_type == ExitType.temporary_adoption.value,
            )
        elif kind_code == DocKindCode.variazione.value:
            self.generate_variation_report(animal_id, animal_entry_id)

        self.animal_repository.add_log(
            animal_id,
            NewAnimalLogModel(
                event=AnimalEvent.document_rerendered.value,
                data={
                    "document_id": document_id,
                    "document_kind_code": kind_code,
                    "animal_entry_id": animal_entry_id,
                },
                user_id=user_id,
            ),
        )
