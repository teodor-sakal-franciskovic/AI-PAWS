from sqlalchemy.orm import Session

from ..exceptions import ApiError
from ..models.course import Course
from ..repository.course import (
    check_name_exists,
    create_and_populate_course,
    instructor_has_access,
    retrieve_all,
    retrieve_by_id,
    retrieve_course_detail,
    retrieve_course_details_for_instructor,
    retrieve_course_details_for_student,
    soft_delete,
)
from ..repository.course import (
    update_course as update_course_repo,
)
from ..repository.group import retrieve_group_ids_for_student
from ..repository.submission_mode import (
    retrieve_by_name as retrieve_submission_mode_by_name,
)
from ..schemas.course import CourseCreate, CourseUpdate
from .competency import sort_competencies
from .points import refresh_course_points

# Sent by the FE for "interactive + evaluative"; no stored assignment has it.
COMBINED_MODE_ID = 3


def require_course_access(db: Session, course_id: int, instructor_id: int) -> Course:
    course = retrieve_by_id(db, course_id)
    if not course:
        raise ApiError(404, "COURSE_NOT_FOUND", "Course not found.")
    if not instructor_has_access(db, course, instructor_id):
        raise ApiError(
            403, "COURSE_ACCESS_DENIED", "You do not have access to this course."
        )
    return course


def _prepare_assignments(db: Session, assignments: list) -> list:
    """An assignment sent as both interactive and evaluative becomes one of each."""
    result = []
    for assignment in assignments:
        assignment.competency_order = sort_competencies(
            db, assignment.competency_order
        )
        if assignment.submission_mode_id != COMBINED_MODE_ID:
            result.append(assignment)
            continue
        if getattr(assignment, "id", None) is not None:
            raise ApiError(
                400,
                "VALIDATION_ERROR",
                "Only a new assignment can be both interactive and evaluative.",
            )
        result += [
            assignment.model_copy(
                update={
                    "submission_mode_id": retrieve_submission_mode_by_name(db, name).id
                }
            )
            for name in ("Interactive mode", "Evaluative mode")
        ]
    return result


def create_course(db: Session, data: CourseCreate, user_id: int) -> int:
    if check_name_exists(db, data.name):
        raise ApiError(
            409, "COURSE_NAME_ALREADY_EXISTS", "A course with this name already exists."
        )
    data.assignments = _prepare_assignments(db, data.assignments)
    course = create_and_populate_course(db, data, user_id)
    return course.id


def update_course(
    db: Session, course_id: int, data: CourseUpdate, user_id: int
) -> None:
    course = retrieve_by_id(db, course_id)
    if not course:
        raise ApiError(404, "COURSE_NOT_FOUND", "Course not found.")
    if check_name_exists(db, data.name, exclude_id=course_id):
        raise ApiError(
            409, "COURSE_NAME_ALREADY_EXISTS", "A course with this name already exists."
        )
    data.assignments = _prepare_assignments(db, data.assignments)
    update_course_repo(db, course, data, user_id)
    refresh_course_points(db, course_id)


def get_courses_for_instructor(db: Session, user_id: int) -> list[dict]:
    return retrieve_course_details_for_instructor(db, user_id)


def get_courses_for_student(db: Session, student_id: int) -> list[dict]:
    group_ids = retrieve_group_ids_for_student(db, student_id)
    return retrieve_course_details_for_student(db, group_ids)


def get_all_courses(db: Session) -> list[dict]:
    return [retrieve_course_detail(db, course.id) for course in retrieve_all(db)]


def get_course_by_id(db: Session, course_id: int) -> dict | None:
    return retrieve_course_detail(db, course_id)


def is_course_name_available(
    db: Session, name: str, exclude_id: int | None = None
) -> bool:
    return not check_name_exists(db, name, exclude_id)


def delete_course(db: Session, course_id: int) -> None:
    course = retrieve_by_id(db, course_id)
    if not course:
        raise ApiError(404, "COURSE_NOT_FOUND", "Course not found.")
    soft_delete(db, course)
