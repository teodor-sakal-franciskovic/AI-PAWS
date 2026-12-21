from io import BytesIO

from openpyxl import Workbook
from openpyxl.cell.cell import ILLEGAL_CHARACTERS_RE
from openpyxl.styles import Alignment, Font
from openpyxl.utils import get_column_letter
from sqlalchemy.orm import Session

from ..repository.assignment import retrieve_course_assignments
from ..repository.group import retrieve_students_in_course_groups
from ..repository.submission import retrieve_completed_evaluative_submissions
from ..repository.submission_mode import (
    retrieve_by_name as retrieve_submission_mode_by_name,
)
from .course import require_course_access
from .points import assignment_max_points

STUDENT_HEADERS = ["Index", "Name", "Surname"]
STUDENT_COLUMN_WIDTHS = [16, 18, 22]
MIN_POINTS_COLUMN_WIDTH = 14
MAX_POINTS_COLUMN_WIDTH = 32


def _header(title: str, max_points: float | None) -> str:
    return title if max_points is None else f"{title} (max {max_points:g})"


def _write_row(sheet, row_number: int, values: list) -> None:
    for column, value in enumerate(values, start=1):
        if isinstance(value, str):
            value = ILLEGAL_CHARACTERS_RE.sub("", value)
        cell = sheet.cell(row=row_number, column=column, value=value)
        if isinstance(value, str):
            # Text typed by users must never be run as a formula (e.g. "=1+1").
            cell.data_type = "s"


def build_course_points_workbook(
    db: Session, course_id: int, instructor_id: int
) -> tuple[bytes, str]:
    """One row per student in the course's groups, one column per evaluative assignment."""
    course = require_course_access(db, course_id, instructor_id)
    evaluative_mode = retrieve_submission_mode_by_name(db, "Evaluative mode")
    assignments = [
        assignment
        for assignment in retrieve_course_assignments(db, course_id)
        if assignment.submission_mode_id == evaluative_mode.id
    ]
    students = retrieve_students_in_course_groups(db, course_id)

    # Rows are ordered oldest first, so the latest completed submission wins.
    latest = {
        (row.user_id, row.assignment_id): row
        for row in retrieve_completed_evaluative_submissions(
            db, course_id, [student.id for student in students], evaluative_mode.id
        )
    }

    max_points = [
        assignment_max_points(
            course.max_amount_of_points, assignment.percentage_of_points_in_course
        )
        for assignment in assignments
    ]
    known_max_points = [value for value in max_points if value is not None]
    total_max = (
        round(sum(known_max_points), 2)
        if known_max_points and len(known_max_points) == len(max_points)
        else None
    )

    headers = [
        *STUDENT_HEADERS,
        *(_header(a.name, value) for a, value in zip(assignments, max_points)),
        _header("Total", total_max),
    ]

    workbook = Workbook()
    sheet = workbook.active
    sheet.title = "Points"
    _write_row(sheet, 1, headers)

    for row_number, student in enumerate(students, start=2):
        points = []
        for assignment in assignments:
            row = latest.get((student.id, assignment.id))
            points.append(row.final_points if row and row.graded else None)
        # Without any points set up there is nothing to add up, so 0 would mislead.
        total = (
            round(sum(value for value in points if value is not None), 2)
            if known_max_points
            else None
        )
        _write_row(
            sheet,
            row_number,
            [student.index, student.name, student.surname, *points, total],
        )

    for column, header in enumerate(headers, start=1):
        cell = sheet.cell(row=1, column=column)
        cell.font = Font(bold=True)
        cell.alignment = Alignment(wrap_text=True, vertical="top")
        sheet.column_dimensions[get_column_letter(column)].width = (
            STUDENT_COLUMN_WIDTHS[column - 1]
            if column <= len(STUDENT_HEADERS)
            else min(
                max(len(header) + 2, MIN_POINTS_COLUMN_WIDTH), MAX_POINTS_COLUMN_WIDTH
            )
        )
    # The header row and the student columns stay visible while scrolling.
    sheet.freeze_panes = sheet.cell(row=2, column=len(STUDENT_HEADERS) + 1)

    buffer = BytesIO()
    workbook.save(buffer)
    return buffer.getvalue(), f"course-{course_id}-points.xlsx"
