from sqlalchemy.orm import Session, defer

from ..models.assignment import Assignment
from ..models.interactive import (
    CheckStatus,
    ContextVersion,
    InteractiveCheck,
    InteractiveDraft,
)
from ..models.submission import Submission


def fail_pending_checks(db: Session) -> int:
    return (
        db.query(InteractiveCheck)
        .filter(InteractiveCheck.status == CheckStatus.PENDING.value)
        .update({InteractiveCheck.status: CheckStatus.FAILED.value}, synchronize_session=False)
    )


def retrieve_draft(
    db: Session, student_id: int, assignment_id: int
) -> InteractiveDraft | None:
    return db.get(
        InteractiveDraft, {"student_id": student_id, "assignment_id": assignment_id}
    )


def retrieve_drafts(db: Session, student_id: int, assignment_ids: list[int]) -> dict:
    if not assignment_ids:
        return {}
    rows = (
        db.query(
            InteractiveDraft.assignment_id,
            InteractiveDraft.updated_at,
            InteractiveDraft.text,
        )
        .filter(
            InteractiveDraft.student_id == student_id,
            InteractiveDraft.assignment_id.in_(assignment_ids),
        )
        .all()
    )
    return {row.assignment_id: row for row in rows}


def _checks(db: Session, student_id: int, assignment_id: int):
    return db.query(InteractiveCheck).filter(
        InteractiveCheck.student_id == student_id,
        InteractiveCheck.assignment_id == assignment_id,
    )


def retrieve_check(
    db: Session, student_id: int, assignment_id: int, check_id: int
) -> InteractiveCheck | None:
    return (
        _checks(db, student_id, assignment_id)
        .filter(InteractiveCheck.id == check_id)
        .first()
    )


def retrieve_checks(
    db: Session, student_id: int, assignment_id: int
) -> list[InteractiveCheck]:
    """Oldest first, without the text and editor content."""
    return (
        _checks(db, student_id, assignment_id)
        .options(defer(InteractiveCheck.content), defer(InteractiveCheck.text))
        .order_by(InteractiveCheck.id)
        .all()
    )


def retrieve_checks_for_assignments(
    db: Session, student_id: int, assignment_ids: list[int]
) -> dict[int, list[InteractiveCheck]]:
    """Per assignment, oldest first, without the text and editor content."""
    result: dict[int, list[InteractiveCheck]] = {}
    if not assignment_ids:
        return result
    for check in (
        db.query(InteractiveCheck)
        .options(
            defer(InteractiveCheck.content),
            defer(InteractiveCheck.text),
            defer(InteractiveCheck.rule_groups),
        )
        .filter(
            InteractiveCheck.student_id == student_id,
            InteractiveCheck.assignment_id.in_(assignment_ids),
        )
        .order_by(InteractiveCheck.id)
    ):
        result.setdefault(check.assignment_id, []).append(check)
    return result


def retrieve_latest_check(
    db: Session, student_id: int, assignment_id: int, status: CheckStatus
) -> InteractiveCheck | None:
    return (
        _checks(db, student_id, assignment_id)
        .filter(InteractiveCheck.status == status.value)
        .order_by(InteractiveCheck.id.desc())
        .first()
    )


def count_checks_up_to(db: Session, check: InteractiveCheck) -> int:
    return (
        _checks(db, check.student_id, check.assignment_id)
        .filter(InteractiveCheck.id <= check.id)
        .count()
    )


def retrieve_assignment_ids_with_student_work(
    db: Session, assignment_ids: list[int]
) -> set[int]:
    if not assignment_ids:
        return set()
    result: set[int] = set()
    for model in (InteractiveDraft, InteractiveCheck):
        result.update(
            row[0]
            for row in db.query(model.assignment_id)
            .filter(model.assignment_id.in_(assignment_ids))
            .distinct()
            .all()
        )
    return result


def retrieve_latest_context_submission(
    db: Session, student_id: int, assignment: Assignment, evaluative_mode_id: int
) -> Submission | None:
    """The newest evaluative upload for an assignment that started before this one."""
    return (
        db.query(Submission)
        .join(Assignment, Assignment.id == Submission.assignment_id)
        .options(defer(Submission.file_bytes), defer(Submission.text))
        .filter(
            Submission.user_id == student_id,
            Assignment.course_id == assignment.course_id,
            Assignment.submission_mode_id == evaluative_mode_id,
            Assignment.start_date < assignment.start_date,
            Submission.text.isnot(None),
            Submission.text != "",
        )
        .order_by(Submission.submitted_at.desc(), Submission.id.desc())
        .first()
    )


def _context_versions(db: Session, student_id: int, course_id: int):
    return (
        db.query(ContextVersion)
        .options(defer(ContextVersion.file_bytes), defer(ContextVersion.text))
        .filter(
            ContextVersion.student_id == student_id,
            ContextVersion.course_id == course_id,
        )
        .order_by(ContextVersion.uploaded_at.desc(), ContextVersion.id.desc())
    )


def retrieve_latest_context_version(
    db: Session, student_id: int, course_id: int
) -> ContextVersion | None:
    return _context_versions(db, student_id, course_id).first()


def retrieve_context_versions(
    db: Session, student_id: int, course_id: int
) -> list[ContextVersion]:
    return _context_versions(db, student_id, course_id).all()


def retrieve_context_version(
    db: Session, student_id: int, course_id: int, version_id: int
) -> ContextVersion | None:
    return (
        db.query(ContextVersion)
        .filter(
            ContextVersion.id == version_id,
            ContextVersion.student_id == student_id,
            ContextVersion.course_id == course_id,
        )
        .first()
    )
