from hermadata.constants import HealthActivityCategory
from hermadata.reports.report_generator import (
    HealthBookletOther,
    HealthBookletTherapy,
    HealthBookletVaccine,
    HealthBookletVisit,
    ReportGenerator,
    ReportHealthBookletVariables,
)
from hermadata.repositories.animal.animal_repository import (
    SQLAnimalRepository,
)
from hermadata.repositories.health_activity_repository import (
    SQLHealthActivityRepository,
)
from hermadata.repositories.therapy_repository import SQLTherapyRepository


class HealthBookletService:
    """Renders an animal's libretto sanitario from its health register."""

    def __init__(
        self,
        animal_repository: SQLAnimalRepository,
        health_activity_repository: SQLHealthActivityRepository,
        therapy_repository: SQLTherapyRepository,
        report_generator: ReportGenerator,
    ) -> None:
        self.animal_repository = animal_repository
        self.health_activity_repository = health_activity_repository
        self.therapy_repository = therapy_repository
        self.report_generator = report_generator

    def get_variables(self, animal_id: int) -> ReportHealthBookletVariables:
        activities = self.health_activity_repository.list_activities(
            animal_id, oldest_first=True
        )
        animal, structure = self.animal_repository.get_health_booklet_header(
            animal_id
        )
        variables = ReportHealthBookletVariables(
            animal=animal, structure=structure
        )
        for a in activities:
            attachments = [d.filename for d in a.documents]
            if a.category == HealthActivityCategory.vaccine:
                variables.vaccines.append(
                    HealthBookletVaccine(
                        date=a.activity_date,
                        name=a.description,
                        batch=a.vaccine_batch,
                        vet=a.vet_name,
                        next_due_date=a.next_due_date,
                        attachments=attachments,
                    )
                )
            elif a.category == HealthActivityCategory.vet_visit:
                variables.visits.append(
                    HealthBookletVisit(
                        date=a.activity_date,
                        vet=a.vet_name,
                        description=a.description,
                        attachments=attachments,
                    )
                )
            else:
                variables.others.append(
                    HealthBookletOther(
                        date=a.activity_date,
                        description=a.description,
                        attachments=attachments,
                    )
                )
        therapies = self.therapy_repository.get_by_animal(animal_id)
        variables.therapies = [
            HealthBookletTherapy(
                start_date=t.start_date,
                end_date=t.end_date,
                description=t.description,
            )
            for t in sorted(therapies, key=lambda t: (t.start_date, t.id))
        ]
        return variables

    def render(self, animal_id: int) -> tuple[str, bytes]:
        variables = self.get_variables(animal_id)
        pdf = self.report_generator.build_health_booklet(variables)
        name = variables.animal.chip_code or variables.animal.name or animal_id
        filename = f"libretto_sanitario_{name}.pdf".replace(" ", "_")
        return filename, pdf
