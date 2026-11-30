"""The student's dashboard and current evaluative assignments."""

from datetime import datetime, timedelta, timezone

from sqlalchemy.orm import Session

from ..models.assignment import Assignment
from ..models.course import Course
from ..models.submission import Submission, SubmissionStatus
from ..models.user import User
from ..repository.assignment import (
    retrieve_assignment_rules,
    retrieve_rule_group_percentages,
)
from ..repository.student_pages import (
    retrieve_assigned_instructors,
    retrieve_assignments_for_courses,
    retrieve_enrolled_courses,
    retrieve_submission_mode_names,
    retrieve_submissions_for_student,
)
from ..repository.submission import retrieve_rule_evaluations
from ..repository.submission_points import retrieve_by_submission_id as retrieve_points
from ..repository.user import retrieve_by_id as retrieve_user_by_id
from ..repository.user_course_points import retrieve_course_points
from ..schemas.assignment import StudentAssignmentStatus
from .assignment import _student_status
from .evaluation import FULFILLMENT_SCALE
from .points import (
    MAX_RULE_GRADE,
    assignment_max_points,
    group_shares,
    latest_rule_evaluations,
    points_for,
    rule_ratio,
)

EVALUATIVE_MODE = "Evaluative mode"
SUCCESSFUL_STATUSES = {
    SubmissionStatus.PENDING.value,
    SubmissionStatus.COMPLETED.value,
}


def _now() -> datetime:
    """Naive UTC, as stored in the database."""
    return datetime.now(timezone.utc).replace(tzinfo=None, microsecond=0)


def _is_running(course: Course, now: datetime) -> bool:
    return course.start_date <= now <= course.end_date


def _course_ref(course: Course) -> dict:
    return {"id": course.id, "name": course.name}


def _full_name(user: User | None) -> str | None:
    return f"{user.name} {user.surname}" if user else None


def _submissions_by_assignment(
    db: Session, student_id: int, assignments: list[Assignment]
) -> dict[int, list[Submission]]:
    result: dict[int, list[Submission]] = {}
    for submission in retrieve_submissions_for_student(
        db, student_id, [a.id for a in assignments]
    ):
        result.setdefault(submission.assignment_id, []).append(submission)
    return result


# --- dashboard


def _latest_successful(submissions: list[Submission]) -> Submission | None:
    """The newest upload that didn't fail (submissions are ordered oldest first)."""
    successful = [s for s in submissions if s.status in SUCCESSFUL_STATUSES]
    return successful[-1] if successful else None


def _awaits_result(submission: Submission, submission_mode: str) -> bool:
    if submission_mode == EVALUATIVE_MODE:
        return not submission.graded
    return submission.status == SubmissionStatus.PENDING.value


def _assignment_state(
    assignment: Assignment, submission: Submission | None, now: datetime
) -> str:
    if submission:
        return "submitted"
    if assignment.start_date > now:
        return "upcoming"
    if assignment.end_date > now:
        return "active_not_submitted"
    return "missed"


def _next_deadline(active: list[Assignment]) -> dict | None:
    if not active:
        return None
    end_date = min(a.end_date for a in active)
    return {
        "assignment_names": [a.name for a in active if a.end_date == end_date],
        "end_date": end_date,
    }


def get_student_dashboard(
    db: Session, student_id: int, urgent_deadline_days: int
) -> dict:
    now = _now()
    urgent_before = now + timedelta(days=urgent_deadline_days)
    courses = retrieve_enrolled_courses(db, student_id)
    courses_by_id = {course.id: course for course in courses}
    assignments = retrieve_assignments_for_courses(db, list(courses_by_id))
    submissions = _submissions_by_assignment(db, student_id, assignments)
    mode_names = retrieve_submission_mode_names(db)

    urgent = []
    awaiting = []
    active_count = 0
    states: dict[int, dict[str, list[Assignment]]] = {}
    # Assignments are ordered by deadline, so the urgent list is too.
    for assignment in assignments:
        mode = mode_names[assignment.submission_mode_id]
        submission = _latest_successful(submissions.get(assignment.id, []))
        state = _assignment_state(assignment, submission, now)
        states.setdefault(assignment.course_id, {}).setdefault(state, []).append(
            assignment
        )
        item = {
            "id": assignment.id,
            "name": assignment.name,
            "course": _course_ref(courses_by_id[assignment.course_id]),
            "submission_mode_name": mode,
        }
        if state == "active_not_submitted":
            active_count += 1
            if assignment.end_date < urgent_before:
                urgent.append(
                    {
                        **item,
                        "start_date": assignment.start_date,
                        "end_date": assignment.end_date,
                    }
                )
        elif submission and _awaits_result(submission, mode):
            awaiting.append({**item, "submitted_at": submission.submitted_at})
    awaiting.sort(key=lambda a: (a["submitted_at"], a["id"]))

    instructors = retrieve_assigned_instructors(db, student_id)
    course_cards = []
    for course in courses:
        if not _is_running(course, now):
            continue
        by_state = states.get(course.id, {})
        instructor = instructors.get(course.id)
        points = retrieve_course_points(db, course.id, [student_id]).get(student_id)
        course_cards.append(
            {
                "id": course.id,
                "name": course.name,
                "start_date": course.start_date,
                "end_date": course.end_date,
                "instructor_name": _full_name(instructor),
                "achieved_points": (points.achieved_points or 0) if points else 0,
                "max_amount_of_points": course.max_amount_of_points,
                "assignment_count": sum(len(items) for items in by_state.values()),
                "submitted_count": len(by_state.get("submitted", [])),
                "active_not_submitted_count": len(
                    by_state.get("active_not_submitted", [])
                ),
                "upcoming_count": len(by_state.get("upcoming", [])),
                "missed_count": len(by_state.get("missed", [])),
                "next_deadline": _next_deadline(
                    by_state.get("active_not_submitted", [])
                ),
            }
        )

    return {
        "server_time": now,
        "urgent_deadline_days": urgent_deadline_days,
        "summary": {
            "active_not_submitted_count": active_count,
            "urgent_count": len(urgent),
            "awaiting_grade_count": len(awaiting),
        },
        "urgent_assignments": urgent,
        "awaiting_grade_assignments": awaiting,
        "courses": course_cards,
    }


# --- current evaluative assignments


def _group_max_points(
    group_ids: list[int | None], percentages: dict, max_points: float | None
) -> dict[int | None, float | None]:
    shares = group_shares(group_ids, percentages)
    return {
        group_id: round(max_points * share, 2) if max_points is not None else None
        for group_id, share in shares.items()
    }


def _rule_max_points(group_max: float | None, rules_count: int) -> float | None:
    return points_for(1 / rules_count, group_max)


def _open_rule_groups(
    db: Session, assignment_id: int, max_points: float | None
) -> list[dict]:
    """The assignment's rules as currently set up, for a submission not yet graded."""
    rows_by_group: dict[int, list] = {}
    for row in retrieve_assignment_rules(db, assignment_id):
        rows_by_group.setdefault(row.rule_group_id, []).append(row)
    percentages = retrieve_rule_group_percentages(db, assignment_id)
    group_max = _group_max_points(list(rows_by_group), percentages, max_points)

    return [
        {
            "id": group_id,
            "name": rows[0].rule_group_name,
            "percentage_of_points_in_assignment": percentages.get(group_id),
            "max_points": group_max[group_id],
            "rules": [
                {
                    "id": row.rule_id,
                    "name": row.rule_name,
                    "user_description": row.user_description,
                    "max_points": _rule_max_points(group_max[group_id], len(rows)),
                }
                for row in rows
            ],
        }
        for group_id, rows in rows_by_group.items()
    ]


def _final_value(rule) -> int | None:
    if rule.final_fulfillment_value is not None:
        return rule.final_fulfillment_value
    return rule.initial_fulfillment_value


def _graded_rule(rule, group_max: float | None, rules_count: int) -> dict:
    value = _final_value(rule)
    return {
        "id": rule.rule_id,
        "name": rule.rule_name,
        "user_description": rule.rule_description,
        "max_points": _rule_max_points(group_max, rules_count),
        "achieved_points": points_for(value / (MAX_RULE_GRADE * rules_count), group_max)
        if value is not None
        else None,
        "fulfillment_value": value,
        "feedback_text": rule.final_feedback_text
        if rule.final_feedback_text is not None
        else rule.feedback_text,
    }


def _graded_rule_groups(
    db: Session, submission: Submission, max_points: float | None
) -> list[dict]:
    """The rules the submission was graded on, even if the rule groups changed since."""
    rules_by_group: dict[int | None, list] = {}
    for rule in latest_rule_evaluations(retrieve_rule_evaluations(db, submission.id)):
        rules_by_group.setdefault(rule.rule_group_id, []).append(rule)
    percentages = retrieve_rule_group_percentages(db, submission.assignment_id)
    group_max = _group_max_points(list(rules_by_group), percentages, max_points)

    result = []
    for group_id, rules in rules_by_group.items():
        values = [v for v in map(_final_value, rules) if v is not None]
        result.append(
            {
                "id": group_id,
                "name": rules[0].rule_group_name,
                "percentage_of_points_in_assignment": percentages.get(group_id),
                "max_points": group_max[group_id],
                "achieved_points": points_for(rule_ratio(values), group_max[group_id])
                if values
                else None,
                "rules": [
                    _graded_rule(rule, group_max[group_id], len(rules))
                    for rule in rules
                ],
            }
        )
    return result


def _graded_submission(
    db: Session, submission: Submission, max_points: float | None
) -> dict:
    points = retrieve_points(db, submission.id)
    grader = (
        retrieve_user_by_id(db, submission.graded_by) if submission.graded_by else None
    )
    ratio = submission.fulfillment_ratio
    return {
        "id": submission.id,
        "submitted_at": submission.submitted_at,
        "achieved_points": points.final_points if points else None,
        "achieved_points_percentage": round(ratio, 4) if ratio is not None else None,
        "graded_by": {
            "instructor_id": grader.id,
            "name": grader.name,
            "surname": grader.surname,
        }
        if grader
        else None,
        "rule_groups": _graded_rule_groups(db, submission, max_points),
    }


def _evaluative_assignment(
    db: Session,
    assignment: Assignment,
    course: Course,
    instructor: User | None,
    submission: Submission | None,
    now: datetime,
) -> dict:
    status = _student_status(assignment, submission, EVALUATIVE_MODE, now)
    max_points = assignment_max_points(
        course.max_amount_of_points, assignment.percentage_of_points_in_course
    )
    item = {
        "id": assignment.id,
        "name": assignment.name,
        "course": {
            **_course_ref(course),
            "start_date": course.start_date,
            "end_date": course.end_date,
            "instructor_name": _full_name(instructor),
        },
        "start_date": assignment.start_date,
        "end_date": assignment.end_date,
        "max_points": max_points,
        "submission_mode_name": EVALUATIVE_MODE,
        "status": status,
    }
    if status == StudentAssignmentStatus.GRADED.value:
        points = retrieve_points(db, submission.id)
        if points and points.max_points is not None:
            item["max_points"] = max_points = points.max_points
        item["submission"] = _graded_submission(db, submission, max_points)
        return item

    item["rule_groups"] = _open_rule_groups(db, assignment.id, max_points)
    item["submission"] = (
        {
            "id": submission.id,
            "submitted_at": submission.submitted_at,
            "achieved_points": None,
            "achieved_points_percentage": None,
            "graded_by": None,
        }
        if submission
        else {}
    )
    return item


def get_current_evaluative_assignments(db: Session, student_id: int) -> dict:
    """All evaluative assignments (upcoming, open, past) of the student's running courses."""
    now = _now()
    courses = {
        course.id: course
        for course in retrieve_enrolled_courses(db, student_id)
        if _is_running(course, now)
    }
    mode_names = retrieve_submission_mode_names(db)
    assignments = [
        assignment
        for assignment in retrieve_assignments_for_courses(db, list(courses))
        if mode_names[assignment.submission_mode_id] == EVALUATIVE_MODE
    ]
    submissions = _submissions_by_assignment(db, student_id, assignments)
    instructors = retrieve_assigned_instructors(db, student_id)

    return {
        "server_time": now,
        "fulfillment_scale": FULFILLMENT_SCALE,
        "assignments": [
            _evaluative_assignment(
                db,
                assignment,
                courses[assignment.course_id],
                instructors.get(assignment.course_id),
                submissions[assignment.id][-1]
                if assignment.id in submissions
                else None,
                now,
            )
            for assignment in assignments
        ],
    }
