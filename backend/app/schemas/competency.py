from typing import Annotated

from pydantic import AfterValidator, BaseModel


class CompetencyResponse(BaseModel):
    code: str
    name: str


def _without_duplicates(value: list[str]) -> list[str]:
    return list(dict.fromkeys(value))


Competencies = Annotated[list[str], AfterValidator(_without_duplicates)]


def _each_in_one_step(value: list[list[str]]) -> list[list[str]]:
    competencies = [competency for step in value for competency in step]
    if len(competencies) != len(set(competencies)):
        raise ValueError("a competency can be in only one step")
    return [step for step in value if step]


CompetencyOrder = Annotated[list[Competencies], AfterValidator(_each_in_one_step)]
