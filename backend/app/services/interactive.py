"""The student's side of interactive mode: assignments, draft, checks and history."""

from collections import Counter
from datetime import timedelta

from fastapi import HTTPException
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from ..exceptions import ApiError
from ..models.assignment import Assignment
from ..models.course import Course
from ..models.interactive import (
    CheckStatus,
    ContextVersion,
    InteractiveCheck,
    InteractiveDraft,
)
from ..models.submission import Submission
from ..repository.assignment import retrieve_assignment_rules
from ..repository.assignment import retrieve_by_id as retrieve_assignment_by_id
from ..repository.course import retrieve_by_id as retrieve_course_by_id
from ..repository.group import retrieve_student_ids_in_course_groups
from ..repository.interactive import (
    count_checks_up_to,
    retrieve_check,
    retrieve_checks,
    retrieve_checks_for_assignments,
    retrieve_context_version,
    retrieve_context_versions,
    retrieve_draft,
    retrieve_drafts,
    retrieve_latest_check,
    retrieve_latest_context_submission,
    retrieve_latest_context_version,
)
from ..repository.student_pages import (
    retrieve_assigned_instructors,
    retrieve_assignments_for_courses,
    retrieve_submission_mode_names,
)
from ..schemas.interactive import DraftRequest
from ..utils.words import check_pdf_word_limits, count_words
from .chapter import extract_pdf
from .interactive_check import rule_steps
from .student_pages import _full_name, _latest_course_first, _now, _student_courses
from .submission import PDF_CONTENT_TYPE

INTERACTIVE_MODE = "Interactive mode"
EVALUATIVE_MODE = "Evaluative mode"
# A check still pending after this long was lost, e.g. in a server restart.
STALE_CHECK_AFTER = timedelta(minutes=15)

NOT_CHECKED = "NOT_CHECKED"
SUMMARY_KEYS = {
    "FULFILLED": "fulfilled",
    "PARTIALLY_FULFILLED": "partially_fulfilled",
    "NOT_FULFILLED": "not_fulfilled",
    NOT_CHECKED: "not_checked",
}


def _mode_id(db: Session, name: str) -> int:
    return next(
        mode_id
        for mode_id, mode_name in retrieve_submission_mode_names(db).items()
        if mode_name == name
    )


def _require_assignment(
    db: Session, assignment_id: int, student_id: int
) -> tuple[Assignment, Course]:
    assignment = retrieve_assignment_by_id(db, assignment_id)
    course = (
        retrieve_course_by_id(db, assignment.course_id)
        if assignment and assignment.submission_mode_id == _mode_id(db, INTERACTIVE_MODE)
        else None
    )
    if not course:
        raise ApiError(404, "ASSIGNMENT_NOT_FOUND", "Interactive assignment not found.")
    if not retrieve_student_ids_in_course_groups(db, course.id, [student_id]):
        raise ApiError(
            403,
            "ASSIGNMENT_ACCESS_DENIED",
            "You are not enrolled in this assignment's course.",
        )
    return assignment, course


def _require_open(assignment: Assignment, course: Course) -> None:
    now = _now()
    if not assignment.start_date <= now <= min(assignment.end_date, course.end_date):
        raise ApiError(409, "ASSIGNMENT_NOT_OPEN", "The assignment isn't open.")


def _rule_groups(rows) -> list[dict]:
    groups: dict[int, dict] = {}
    for row in rows:
        group = groups.setdefault(
            row.rule_group_id,
            {"id": row.rule_group_id, "name": row.rule_group_name, "rules": []},
        )
        group["rules"].append(
            {
                "id": row.rule_id,
                "name": row.rule_name,
                "user_description": row.user_description,
                "generated_description": row.generated_description,
                "competencies": row.competencies,
            }
        )
    return list(groups.values())


def _unchecked_rule_groups(db: Session, assignment_id: int) -> list[dict]:
    """The rules the AI checks, none of them checked yet."""
    groups = _rule_groups(
        row for row in retrieve_assignment_rules(db, assignment_id) if row.include_in_prompt
    )
    for group in groups:
        for rule in group["rules"]:
            rule.update(state=NOT_CHECKED, explanation=None, anchors=[])
    return groups


def _rules_signature(rule_groups: list[dict], order: list[list[str]]) -> list[tuple]:
    """What has to stay the same for an old result to still apply."""
    steps = rule_steps(rule_groups, order)
    return sorted(
        (
            rule["id"],
            rule["name"],
            rule["user_description"] or "",
            steps[rule["id"]],
        )
        for group in rule_groups
        for rule in group["rules"]
    )


def _expire_stale_check(db: Session, student_id: int, assignment_id: int) -> None:
    pending = retrieve_latest_check(db, student_id, assignment_id, CheckStatus.PENDING)
    if pending and pending.created_at < _now() - STALE_CHECK_AFTER:
        pending.status = CheckStatus.FAILED.value
        db.commit()


# --- the earlier parts of the paper


def _find_context(
    db: Session, student_id: int, assignment: Assignment
) -> tuple[Submission | None, ContextVersion | None]:
    """The latest evaluative upload and the latest version the student uploaded."""
    submission = retrieve_latest_context_submission(
        db, student_id, assignment, _mode_id(db, EVALUATIVE_MODE)
    )
    version = retrieve_latest_context_version(db, student_id, assignment.course_id)
    return submission, version


def _newest_context(
    submission: Submission | None, version: ContextVersion | None
) -> tuple[Submission | None, ContextVersion | None]:
    """Only one of the two is used: whichever is newer."""
    if submission and version:
        if version.uploaded_at >= submission.submitted_at:
            return None, version
        return submission, None
    return submission, version


def _context_source(
    submission: Submission | None, version: ContextVersion | None
) -> dict:
    if version:
        return {"source": "UPLOADED_VERSION", "uploaded_at": version.uploaded_at}
    if submission:
        return {"source": "EVALUATIVE_SUBMISSION", "uploaded_at": submission.submitted_at}
    return {"source": None, "uploaded_at": None}


def _previous_paper(
    db: Session, student_id: int, assignment: Assignment
) -> tuple[dict, Submission | ContextVersion] | None:
    """The latest PDF of the earlier parts, for the student to read while writing.

    It doesn't depend on builds_on_previous, which is only about the AI.
    """
    submission, version = _newest_context(*_find_context(db, student_id, assignment))
    source = version or submission
    if not source:
        return None
    info = _context_source(submission, version)
    info["file_name"] = source.file_name or "previous-paper.pdf"
    return info, source


def get_previous_paper_file(
    db: Session, assignment_id: int, student_id: int
) -> tuple[bytes, str]:
    assignment, _ = _require_assignment(db, assignment_id, student_id)
    paper = _previous_paper(db, student_id, assignment)
    if not paper or paper[1].file_bytes is None:
        raise ApiError(
            404, "PREVIOUS_PAPER_NOT_FOUND", "There is no earlier paper to show."
        )
    info, source = paper
    return source.file_bytes, info["file_name"]


def _workspace_context(
    db: Session, student_id: int, assignment: Assignment
) -> dict | None:
    if not assignment.builds_on_previous:
        return None
    submission, version = _find_context(db, student_id, assignment)
    update_reminder = bool(
        submission
        and submission.graded
        and submission.graded_at
        and (not version or version.uploaded_at < submission.graded_at)
    )
    return {
        **_context_source(*_newest_context(submission, version)),
        "update_reminder": update_reminder,
    }


def _previous_word_limits(
    db: Session, assignment: Assignment
) -> tuple[int | None, int]:
    """Limits for a version of the earlier parts: the cumulative ones of the last
    evaluative assignment before this one, otherwise the sum of the earlier
    interactive maximums."""
    earlier = [
        other
        for other in retrieve_assignments_for_courses(db, [assignment.course_id])
        if other.start_date < assignment.start_date and other.max_words is not None
    ]
    evaluative_mode_id = _mode_id(db, EVALUATIVE_MODE)
    evaluative = [a for a in earlier if a.submission_mode_id == evaluative_mode_id]
    if evaluative:
        last = max(evaluative, key=lambda a: (a.start_date, a.id))
        return last.min_words, last.max_words
    if earlier:
        return None, sum(a.max_words for a in earlier)
    raise ApiError(
        409, "NO_PREVIOUS_ASSIGNMENT", "There is no assignment before this one."
    )


def create_context_version(
    db: Session,
    assignment_id: int,
    student_id: int,
    file_bytes: bytes,
    file_name: str | None,
    content_type: str | None,
) -> dict:
    assignment, course = _require_assignment(db, assignment_id, student_id)
    _require_open(assignment, course)
    if not assignment.builds_on_previous:
        raise ApiError(
            409,
            "CONTEXT_NOT_USED",
            "This assignment doesn't build on the previous ones.",
        )
    min_words, max_words = _previous_word_limits(db, assignment)

    if content_type != PDF_CONTENT_TYPE:
        raise ApiError(400, "VALIDATION_ERROR", "The file must be a PDF.")
    try:
        paper = extract_pdf(file_bytes)
    except HTTPException:
        raise ApiError(400, "VALIDATION_ERROR", "The PDF couldn't be read.")
    word_count = check_pdf_word_limits(paper.countable, min_words, max_words)

    version = ContextVersion(
        student_id=student_id,
        course_id=course.id,
        uploaded_at=_now(),
        file_name=file_name,
        file_bytes=file_bytes,
        text=paper.markdown,
        word_count=word_count,
    )
    db.add(version)
    db.commit()
    return _version_response(version)


def _version_response(version: ContextVersion) -> dict:
    return {
        "id": version.id,
        "uploaded_at": version.uploaded_at,
        "file_name": version.file_name,
        "word_count": version.word_count,
    }


def get_context_versions(db: Session, assignment_id: int, student_id: int) -> list[dict]:
    _, course = _require_assignment(db, assignment_id, student_id)
    return [
        _version_response(version)
        for version in retrieve_context_versions(db, student_id, course.id)
    ]


def get_context_version_file(
    db: Session, assignment_id: int, student_id: int, version_id: int
) -> ContextVersion:
    _, course = _require_assignment(db, assignment_id, student_id)
    version = retrieve_context_version(db, student_id, course.id, version_id)
    if not version:
        raise ApiError(404, "CONTEXT_VERSION_NOT_FOUND", "Version not found.")
    return version


# --- assignments and the writing page


def _last_check_fields(checks: list[InteractiveCheck]) -> dict:
    completed = [
        (number, check)
        for number, check in enumerate(checks, start=1)
        if check.status == CheckStatus.COMPLETED.value
    ]
    number, last = completed[-1] if completed else (None, None)
    return {
        "checks_count": len(completed),
        "last_check": {
            "id": last.id,
            "check_number": number,
            "created_at": last.created_at,
            "summary": _summary(last.rule_groups),
        }
        if last
        else None,
    }


def get_interactive_assignments(db: Session, student_id: int, ended: bool) -> dict:
    """All interactive assignments of the student's running courses, or of those
    that have ended."""
    now = _now()
    courses = _student_courses(db, student_id, now, ended)
    interactive_mode_id = _mode_id(db, INTERACTIVE_MODE)
    assignments = [
        assignment
        for assignment in retrieve_assignments_for_courses(db, list(courses))
        if assignment.submission_mode_id == interactive_mode_id
    ]
    if ended:
        assignments = _latest_course_first(assignments, courses)
    assignment_ids = [assignment.id for assignment in assignments]
    drafts = retrieve_drafts(db, student_id, assignment_ids)
    checks = retrieve_checks_for_assignments(db, student_id, assignment_ids)
    instructors = retrieve_assigned_instructors(db, student_id)

    return {
        "server_time": now,
        "assignments": [
            {
                "id": assignment.id,
                "name": assignment.name,
                "description": assignment.description,
                "course": {
                    "id": assignment.course_id,
                    "name": courses[assignment.course_id].name,
                    "start_date": courses[assignment.course_id].start_date,
                    "end_date": courses[assignment.course_id].end_date,
                    "instructor_name": _full_name(
                        instructors.get(assignment.course_id)
                    ),
                },
                "start_date": assignment.start_date,
                "end_date": assignment.end_date,
                "min_words": assignment.min_words,
                "max_words": assignment.max_words,
                "builds_on_previous": assignment.builds_on_previous,
                "submission_mode_name": INTERACTIVE_MODE,
                "last_edited_at": drafts[assignment.id].updated_at
                if assignment.id in drafts
                else None,
                "word_count": count_words(drafts[assignment.id].text)
                if assignment.id in drafts
                else None,
                **_last_check_fields(checks.get(assignment.id, [])),
                "rule_groups": _rule_groups(
                    retrieve_assignment_rules(db, assignment.id)
                ),
            }
            for assignment in assignments
        ],
    }


def get_workspace(db: Session, assignment_id: int, student_id: int) -> dict:
    assignment, course = _require_assignment(db, assignment_id, student_id)
    _expire_stale_check(db, student_id, assignment_id)
    draft = retrieve_draft(db, student_id, assignment_id)
    last = retrieve_latest_check(db, student_id, assignment_id, CheckStatus.COMPLETED)
    pending = retrieve_latest_check(db, student_id, assignment_id, CheckStatus.PENDING)
    paper = _previous_paper(db, student_id, assignment)

    # The rules as they are now, with the results of the last finished check.
    rule_groups = _unchecked_rule_groups(db, assignment_id)
    if last:
        results = {
            rule["id"]: rule for group in last.rule_groups for rule in group["rules"]
        }
        for group in rule_groups:
            for rule in group["rules"]:
                result = results.get(rule["id"])
                if result:
                    rule.update(
                        state=result["state"],
                        explanation=result["explanation"],
                        anchors=result["anchors"],
                    )

    return {
        "server_time": _now(),
        "assignment": {
            "id": assignment.id,
            "name": assignment.name,
            "description": assignment.description,
            "course": {"id": course.id, "name": course.name},
            "start_date": assignment.start_date,
            "end_date": assignment.end_date,
            "min_words": assignment.min_words,
            "max_words": assignment.max_words,
            "builds_on_previous": assignment.builds_on_previous,
            "initial_text": assignment.initial_text,
            "competency_order": assignment.competency_order,
        },
        "draft": {
            "content": draft.content,
            "text": draft.text,
            "updated_at": draft.updated_at,
            "word_count": count_words(draft.text),
            "check_id": draft.check_id,
            "highlights": draft.highlights,
            "hidden_rule_ids": draft.hidden_rule_ids,
        }
        if draft
        else None,
        "last_check": {
            "id": last.id,
            "check_number": count_checks_up_to(db, last),
            "created_at": last.created_at,
            "text_changed_since": bool(draft) and draft.text != last.text,
        }
        if last
        else None,
        "pending_check_id": pending.id if pending else None,
        "context": _workspace_context(db, student_id, assignment),
        "previous_paper": paper[0] if paper else None,
        "rule_groups": rule_groups,
    }


def _store_draft(
    db: Session, student_id: int, assignment_id: int, content: str, text: str
) -> InteractiveDraft:
    draft = retrieve_draft(db, student_id, assignment_id)
    if not draft:
        draft = InteractiveDraft(
            student_id=student_id,
            assignment_id=assignment_id,
            highlights=[],
            hidden_rule_ids=[],
        )
        db.add(draft)
    draft.content = content
    draft.text = text
    draft.updated_at = _now()
    return draft


def save_draft(
    db: Session, assignment_id: int, student_id: int, body: DraftRequest
) -> dict:
    """The word limit doesn't apply here, so that no typed text gets lost."""
    assignment, course = _require_assignment(db, assignment_id, student_id)
    _require_open(assignment, course)
    if body.check_id is not None and not retrieve_check(
        db, student_id, assignment_id, body.check_id
    ):
        raise ApiError(400, "VALIDATION_ERROR", "Unknown check_id.")
    draft = _store_draft(db, student_id, assignment_id, body.content, body.text)
    draft.check_id = body.check_id
    draft.highlights = [highlight.model_dump(mode="json") for highlight in body.highlights]
    draft.hidden_rule_ids = body.hidden_rule_ids
    db.commit()
    return {"updated_at": draft.updated_at}


# --- checks


def _check_in_progress(check: InteractiveCheck | None) -> ApiError:
    return ApiError(
        409,
        "CHECK_IN_PROGRESS",
        "A check is already running.",
        data={"check_id": check.id} if check else None,
    )


def start_check(
    db: Session, assignment_id: int, student_id: int, content: str, text: str
) -> tuple[InteractiveCheck, bool]:
    """Returns the check and whether it is new (and still has to be run)."""
    assignment, course = _require_assignment(db, assignment_id, student_id)
    _require_open(assignment, course)

    word_count = count_words(text)
    if not word_count:
        raise ApiError(400, "TEXT_EMPTY", "There is no text to check.")
    if assignment.max_words is not None and word_count > assignment.max_words:
        raise ApiError(
            400,
            "WORD_LIMIT_EXCEEDED",
            "The text is longer than the assignment allows.",
            data={"word_count": word_count, "max_words": assignment.max_words},
        )
    rule_groups = _unchecked_rule_groups(db, assignment_id)
    if not rule_groups:
        raise ApiError(
            409, "ASSIGNMENT_HAS_NO_RULES", "This assignment has no rules to check."
        )

    _expire_stale_check(db, student_id, assignment_id)
    pending = retrieve_latest_check(db, student_id, assignment_id, CheckStatus.PENDING)
    if pending:
        raise _check_in_progress(pending)

    submission, version = (
        _newest_context(*_find_context(db, student_id, assignment))
        if assignment.builds_on_previous
        else (None, None)
    )
    submission_id = submission.id if submission else None
    version_id = version.id if version else None
    _store_draft(db, student_id, assignment_id, content, text)

    last = retrieve_latest_check(db, student_id, assignment_id, CheckStatus.COMPLETED)
    if (
        last
        and last.text == text
        and last.context_submission_id == submission_id
        and last.context_version_id == version_id
        and _rules_signature(last.rule_groups, last.competency_order)
        == _rules_signature(rule_groups, assignment.competency_order)
    ):
        db.commit()
        return last, False

    check = InteractiveCheck(
        student_id=student_id,
        assignment_id=assignment_id,
        status=CheckStatus.PENDING.value,
        created_at=_now(),
        content=content,
        text=text,
        word_count=word_count,
        rule_groups=rule_groups,
        competency_order=assignment.competency_order,
        context_submission_id=submission_id,
        context_version_id=version_id,
    )
    db.add(check)
    try:
        db.commit()
    except IntegrityError:
        # Another request started a check between the test above and this insert.
        db.rollback()
        raise _check_in_progress(None)
    return check, True


def get_check(db: Session, assignment_id: int, student_id: int, check_id: int) -> dict:
    _require_assignment(db, assignment_id, student_id)
    _expire_stale_check(db, student_id, assignment_id)
    check = retrieve_check(db, student_id, assignment_id, check_id)
    if not check:
        raise ApiError(404, "CHECK_NOT_FOUND", "Check not found.")

    context = None
    if check.context_version_id:
        version = db.get(ContextVersion, check.context_version_id)
        context = _context_source(None, version)
    elif check.context_submission_id:
        submission = db.get(Submission, check.context_submission_id)
        context = _context_source(submission, None)

    return {
        "id": check.id,
        "check_number": count_checks_up_to(db, check),
        "status": check.status,
        "created_at": check.created_at,
        "content": check.content,
        "text": check.text,
        "word_count": check.word_count,
        "context": context,
        "rule_groups": check.rule_groups,
    }


def _summary(rule_groups: list[dict]) -> dict:
    states = Counter(rule["state"] for group in rule_groups for rule in group["rules"])
    return {key: states[state] for state, key in SUMMARY_KEYS.items()}


def get_check_history(db: Session, assignment_id: int, student_id: int) -> list[dict]:
    """Newest first."""
    _require_assignment(db, assignment_id, student_id)
    _expire_stale_check(db, student_id, assignment_id)
    history = [
        {
            "id": check.id,
            "check_number": number,
            "status": check.status,
            "created_at": check.created_at,
            "word_count": check.word_count,
            "summary": _summary(check.rule_groups)
            if check.status == CheckStatus.COMPLETED.value
            else None,
        }
        for number, check in enumerate(
            retrieve_checks(db, student_id, assignment_id), start=1
        )
    ]
    return history[::-1]
