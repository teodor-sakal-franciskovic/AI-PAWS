from sqlalchemy.orm import Session, defer

from ..models.assignment import Assignment
from ..models.course import Course
from ..models.course_student_instructor import CourseStudentInstructor
from ..models.group_student import GroupStudent
from ..models.submission import Submission
from ..models.submission_mode import SubmissionMode
from ..models.user import User
from .submission import UNICODE_COLLATION


def retrieve_enrolled_courses(db: Session, student_id: int) -> list[Course]:
    return (
        db.query(Course)
        .join(GroupStudent, GroupStudent.course_id == Course.id)
        .filter(GroupStudent.student_id == student_id, Course.is_active.is_(True))
        .order_by(Course.name.collate(UNICODE_COLLATION), Course.id)
        .all()
    )


def retrieve_assignments_for_courses(
    db: Session, course_ids: list[int]
) -> list[Assignment]:
    if not course_ids:
        return []
    return (
        db.query(Assignment)
        .filter(Assignment.course_id.in_(course_ids))
        .order_by(
            Assignment.end_date,
            Assignment.name.collate(UNICODE_COLLATION),
            Assignment.id,
        )
        .all()
    )


def retrieve_submissions_for_student(
    db: Session, student_id: int, assignment_ids: list[int]
) -> list[Submission]:
    """The student's submissions without their file and text, oldest first."""
    if not assignment_ids:
        return []
    return (
        db.query(Submission)
        .options(defer(Submission.file_bytes), defer(Submission.text))
        .filter(
            Submission.user_id == student_id,
            Submission.assignment_id.in_(assignment_ids),
        )
        .order_by(Submission.submitted_at, Submission.id)
        .all()
    )


def retrieve_submission_ids_with_file(
    db: Session, student_id: int, assignment_ids: list[int]
) -> set[int]:
    if not assignment_ids:
        return set()
    rows = db.query(Submission.id).filter(
        Submission.user_id == student_id,
        Submission.assignment_id.in_(assignment_ids),
        Submission.file_bytes.isnot(None),
    )
    return {row[0] for row in rows}


def retrieve_assigned_instructors(db: Session, student_id: int) -> dict[int, User]:
    """The student's instructor on each course that has one assigned."""
    rows = (
        db.query(CourseStudentInstructor.course_id, User)
        .join(User, User.id == CourseStudentInstructor.instructor_id)
        .filter(CourseStudentInstructor.student_id == student_id)
        .all()
    )
    return {course_id: instructor for course_id, instructor in rows}


def retrieve_submission_mode_names(db: Session) -> dict[int, str]:
    return {mode.id: mode.name for mode in db.query(SubmissionMode).all()}
