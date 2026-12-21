import pandas as pd
from fastapi import HTTPException
from sqlalchemy.orm import Session

from ..models.faculty import Faculty
from ..repository.faculty import retrieve_all, retrieve_for_user
from ..schemas.faculty import FacultyResponse

BATCH_FACULTY_COLUMN = "Fakultet"


def get_faculties(db: Session) -> list[FacultyResponse]:
    return [FacultyResponse.model_validate(f) for f in retrieve_all(db)]


def get_instructor_faculties(db: Session, instructor_id: int) -> list[FacultyResponse]:
    return [
        FacultyResponse.model_validate(f) for f in retrieve_for_user(db, instructor_id)
    ]


def resolve_batch_faculties(
    db: Session, df: pd.DataFrame, instructor_id: int
) -> list[Faculty]:
    """The faculty of each CSV row: its "Fakultet" short name, or the instructor's only one."""
    allowed = retrieve_for_user(db, instructor_id)
    by_short_name = {f.short_name.lower(): f for f in allowed}
    only_faculty = allowed[0] if len(allowed) == 1 else None
    values = (
        df[BATCH_FACULTY_COLUMN]
        if BATCH_FACULTY_COLUMN in df.columns
        else [None] * len(df)
    )

    faculties = []
    for row_number, value in enumerate(values, start=1):
        short_name = str(value).strip() if pd.notna(value) else ""
        faculty = by_short_name.get(short_name.lower()) if short_name else only_faculty
        if faculty is None:
            raise HTTPException(
                status_code=400,
                detail=f"Row {row_number}: the '{BATCH_FACULTY_COLUMN}' column must "
                "name one of your faculties.",
            )
        faculties.append(faculty)
    return faculties
