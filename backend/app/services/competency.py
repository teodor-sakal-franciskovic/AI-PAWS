from sqlalchemy.orm import Session

from ..exceptions import ApiError
from ..repository.competency import retrieve_all
from ..schemas.competency import CompetencyResponse


def retrieve_competencies(db: Session) -> list[CompetencyResponse]:
    return [
        CompetencyResponse(code=competency.code, name=competency.name)
        for competency in retrieve_all(db)
    ]


def sort_competencies(db: Session, code_lists: list[list[str]]) -> list[list[str]]:
    """Each list in the order the competencies are stored in."""
    known = [competency.code for competency in retrieve_all(db)]
    unknown = sorted({code for codes in code_lists for code in codes} - set(known))
    if unknown:
        raise ApiError(
            400, "VALIDATION_ERROR", f"Unknown competencies: {', '.join(unknown)}."
        )
    return [[code for code in known if code in codes] for codes in code_lists]
