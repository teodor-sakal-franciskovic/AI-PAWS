import enum
from typing import Annotated

from pydantic import AfterValidator


class Competency(str, enum.Enum):
    CONTENT = "CON"
    ORGANISATION = "ORG"
    MECHANICS = "MCH"
    GRAMMAR = "GRM"
    VOCABULARY = "VOC"


def _unique_in_order(value: list[Competency]) -> list[Competency]:
    return [competency for competency in Competency if competency in value]


Competencies = Annotated[list[Competency], AfterValidator(_unique_in_order)]


def _each_in_one_step(value: list[list[Competency]]) -> list[list[Competency]]:
    competencies = [competency for step in value for competency in step]
    if len(competencies) != len(set(competencies)):
        raise ValueError("a competency can be in only one step")
    return [step for step in value if step]


CompetencyOrder = Annotated[list[Competencies], AfterValidator(_each_in_one_step)]
