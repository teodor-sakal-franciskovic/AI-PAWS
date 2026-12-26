"""The student's dashboard and evaluative assignments."""

from collections import Counter, defaultdict
from datetime import datetime, timezone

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
    retrieve_submission_ids_with_file,
    retrieve_submission_mode_names,
    retrieve_submissions_for_student,
)
from ..repository.submission import retrieve_rule_evaluations
from ..repository.submission_points import retrieve_by_submission_id as retrieve_points
from ..repository.user import retrieve_by_id as retrieve_user_by_id
from ..repository.user_course_points import retrieve_course_points
from ..schemas.assignment import StudentAssignmentStatus
from .assignment import _student_status
from .evaluation import FULFILLMENT_SCALE, submission_file
from .points import (
    MAX_RULE_GRADE,
    assignment_max_points,
    group_shares,
    latest_rule_evaluations,
    points_for,
    rule_ratio,
)

EVALUATIVE_MODE = "Evaluative mode"
COURSE_POINTS_FIELDS = (
    "max_points",
    "achieved_points",
    "graded_max_points",
    "awaiting_grade_max_points",
    "not_submitted_max_points",
)
POINTS_FIELD_BY_STATUS = {
    StudentAssignmentStatus.GRADED.value: "graded_max_points",
    StudentAssignmentStatus.PENDING.value: "awaiting_grade_max_points",
    StudentAssignmentStatus.IN_GRADING.value: "awaiting_grade_max_points",
    StudentAssignmentStatus.NOT_GRADED.value: "awaiting_grade_max_points",
    StudentAssignmentStatus.NOT_SUBMITTED.value: "not_submitted_max_points",
    StudentAssignmentStatus.FAILED.value: "not_submitted_max_points",
}
SUCCESSFUL_STATUSES = {
    SubmissionStatus.PENDING.value,
    SubmissionStatus.COMPLETED.value,
}


def _now() -> datetime:
    """Naive UTC, as stored in the database."""
    return datetime.now(timezone.utc).replace(tzinfo=None, microsecond=0)


def _is_running(course: Course, now: datetime) -> bool:
    return course.start_date <= now <= course.end_date


def _student_courses(
    db: Session, student_id: int, now: datetime, ended: bool
) -> dict[int, Course]:
    """The student's courses that are running now, or those that have ended."""
    return {
        course.id: course
        for course in retrieve_enrolled_courses(db, student_id)
        if (course.end_date < now if ended else _is_running(course, now))
    }


def _latest_course_first(
    assignments: list[Assignment], courses: dict[int, Course]
) -> list[Assignment]:
    assignments = sorted(assignments, key=lambda a: a.id)
    assignments.sort(key=lambda a: a.end_date, reverse=True)
    return sorted(
        assignments, key=lambda a: courses[a.course_id].end_date, reverse=True
    )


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


def _awaits_grade(submissions: list[Submission]) -> bool:
    """The latest processed upload has no grade yet (IN_GRADING or NOT_GRADED)."""
    completed = [
        s for s in submissions if s.status == SubmissionStatus.COMPLETED.value
    ]
    return bool(completed) and not completed[-1].graded


def _time_state(assignment: Assignment, now: datetime) -> str:
    if assignment.start_date > now:
        return "upcoming"
    if assignment.end_date > now:
        return "active"
    return "expired"


def _evaluative_state(
    assignment: Assignment, submissions: list[Submission], now: datetime
) -> str:
    """Exactly one of the course card's evaluative categories."""
    if _latest_successful(submissions):
        return "submitted"
    return {
        "upcoming": "upcoming",
        "active": "active_not_submitted",
        "expired": "missed",
    }[_time_state(assignment, now)]


def _dashboard_instructor(user: User | None) -> dict | None:
    if not user:
        return None
    return {"id": user.id, "name": user.name, "surname": user.surname}


def _course_card(
    course: Course,
    instructor: User | None,
    achieved_points: float,
    evaluative: Counter,
    interactive: Counter,
) -> dict:
    return {
        "id": course.id,
        "name": course.name,
        "start_date": course.start_date,
        "end_date": course.end_date,
        "instructor": _dashboard_instructor(instructor),
        "achieved_points": achieved_points,
        "max_amount_of_points": course.max_amount_of_points,
        "evaluative": {
            "assignment_count": sum(evaluative.values()),
            "submitted_count": evaluative["submitted"],
            "active_not_submitted_count": evaluative["active_not_submitted"],
            "upcoming_count": evaluative["upcoming"],
            "missed_count": evaluative["missed"],
        },
        "interactive": {
            "assignment_count": sum(interactive.values()),
            "active_count": interactive["active"],
            "upcoming_count": interactive["upcoming"],
            "expired_count": interactive["expired"],
        },
    }


def get_student_dashboard(db: Session, student_id: int) -> dict:
    now = _now()
    courses = retrieve_enrolled_courses(db, student_id)
    courses_by_id = {course.id: course for course in courses}
    running_ids = {course.id for course in courses if _is_running(course, now)}
    assignments = retrieve_assignments_for_courses(db, list(courses_by_id))
    submissions = _submissions_by_assignment(db, student_id, assignments)
    mode_names = retrieve_submission_mode_names(db)

    not_submitted = []
    active = []
    current_evaluative_count = 0
    awaiting_grade_count = 0
    upcoming_interactive_count = 0
    evaluative_counts: dict[int, Counter] = defaultdict(Counter)
    interactive_counts: dict[int, Counter] = defaultdict(Counter)
    # Assignments are ordered by deadline, so both lists are too.
    for assignment in assignments:
        running = assignment.course_id in running_ids
        item = {
            "id": assignment.id,
            "name": assignment.name,
            "course": _course_ref(courses_by_id[assignment.course_id]),
        }
        if mode_names[assignment.submission_mode_id] == EVALUATIVE_MODE:
            uploads = submissions.get(assignment.id, [])
            state = _evaluative_state(assignment, uploads, now)
            evaluative_counts[assignment.course_id][state] += 1
            current_evaluative_count += running
            awaiting_grade_count += _awaits_grade(uploads)
            if state == "active_not_submitted":
                not_submitted.append({**item, "deadline": assignment.end_date})
        else:
            state = _time_state(assignment, now)
            interactive_counts[assignment.course_id][state] += 1
            upcoming_interactive_count += running and state == "upcoming"
            if state == "active":
                active.append({**item, "end_date": assignment.end_date})

    instructors = retrieve_assigned_instructors(db, student_id)
    course_cards = []
    for course in courses:
        if course.id not in running_ids:
            continue
        points = retrieve_course_points(db, course.id, [student_id]).get(student_id)
        course_cards.append(
            _course_card(
                course,
                instructors.get(course.id),
                (points.achieved_points or 0) if points else 0,
                evaluative_counts[course.id],
                interactive_counts[course.id],
            )
        )

    return {
        "server_time": now,
        "evaluative": {
            "total_current_count": current_evaluative_count,
            "awaiting_grade_count": awaiting_grade_count,
            "not_submitted": not_submitted,
        },
        "interactive": {
            "total_active_count": len(active),
            "upcoming_count": upcoming_interactive_count,
            "active": active,
        },
        "courses": course_cards,
    }


# --- evaluative assignments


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
                    "generated_description": row.generated_description,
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
        "generated_description": rule.rule_generated_description,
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
    db: Session, submission: Submission, file: dict | None, max_points: float | None
) -> dict:
    points = retrieve_points(db, submission.id)
    grader = (
        retrieve_user_by_id(db, submission.graded_by) if submission.graded_by else None
    )
    ratio = submission.fulfillment_ratio
    return {
        "id": submission.id,
        "submitted_at": submission.submitted_at,
        "file": file,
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
    file: dict | None,
    status: str,
) -> dict:
    max_points = assignment_max_points(
        course.max_amount_of_points, assignment.percentage_of_points_in_course
    )
    item = {
        "id": assignment.id,
        "name": assignment.name,
        "description": assignment.description,
        "course": {
            **_course_ref(course),
            "start_date": course.start_date,
            "end_date": course.end_date,
            "instructor_name": _full_name(instructor),
        },
        "start_date": assignment.start_date,
        "end_date": assignment.end_date,
        "min_words": assignment.min_words,
        "max_words": assignment.max_words,
        "max_points": max_points,
        "submission_mode_name": EVALUATIVE_MODE,
        "status": status,
    }
    if status == StudentAssignmentStatus.GRADED.value:
        points = retrieve_points(db, submission.id)
        if points and points.max_points is not None:
            item["max_points"] = max_points = points.max_points
        item["submission"] = _graded_submission(db, submission, file, max_points)
        return item

    item["rule_groups"] = _open_rule_groups(db, assignment.id, max_points)
    item["submission"] = (
        {
            "id": submission.id,
            "submitted_at": submission.submitted_at,
            "file": file,
            "achieved_points": None,
            "achieved_points_percentage": None,
            "graded_by": None,
        }
        if submission
        else {}
    )
    return item


def _latest_completed_or_latest(submissions: list[Submission]) -> Submission | None:
    completed = [
        s for s in submissions if s.status == SubmissionStatus.COMPLETED.value
    ]
    return (completed or submissions or [None])[-1]


def _course_points(course: Course, items: list[tuple]) -> dict:
    """Adds up the unrounded points of the course's (assignment, item, submission)s."""
    total = Counter()
    for assignment, item, submission in items:
        if item["max_points"] is None:
            return dict.fromkeys(COURSE_POINTS_FIELDS)
        max_points = (
            item["max_points"]
            if course.max_amount_of_points is None
            or assignment.percentage_of_points_in_course is None
            else course.max_amount_of_points
            * assignment.percentage_of_points_in_course
            / 100
        )
        total["max_points"] += max_points
        total[POINTS_FIELD_BY_STATUS[item["status"]]] += max_points
        if item["status"] == StudentAssignmentStatus.GRADED.value:
            total["achieved_points"] += max_points * (submission.fulfillment_ratio or 0)
    return {field: round(total[field], 2) for field in COURSE_POINTS_FIELDS}


def get_evaluative_assignments(db: Session, student_id: int, ended: bool) -> dict:
    """All evaluative assignments of the student's running courses (upcoming, open,
    past), or of those that have ended."""
    now = _now()
    courses = _student_courses(db, student_id, now, ended)
    mode_names = retrieve_submission_mode_names(db)
    assignments = [
        assignment
        for assignment in retrieve_assignments_for_courses(db, list(courses))
        if mode_names[assignment.submission_mode_id] == EVALUATIVE_MODE
    ]
    if ended:
        assignments = _latest_course_first(assignments, courses)
    submissions = _submissions_by_assignment(db, student_id, assignments)
    with_file = retrieve_submission_ids_with_file(
        db, student_id, [a.id for a in assignments]
    )
    instructors = retrieve_assigned_instructors(db, student_id)
    student = retrieve_user_by_id(db, student_id)

    items = []
    items_by_course: dict[int, list[tuple]] = {}
    for assignment in assignments:
        uploads = submissions.get(assignment.id, [])
        if ended:
            # A failed upload doesn't hide an earlier processed one.
            submission = _latest_completed_or_latest(uploads)
        else:
            submission = uploads[-1] if uploads else None
        status = _student_status(assignment, submission, EVALUATIVE_MODE, now)
        if ended and status == StudentAssignmentStatus.IN_GRADING.value:
            status = StudentAssignmentStatus.NOT_GRADED.value
        file = (
            submission_file(
                submission, student.index, assignment.name, submission.id in with_file
            )
            if submission
            else None
        )
        item = _evaluative_assignment(
            db,
            assignment,
            courses[assignment.course_id],
            instructors.get(assignment.course_id),
            submission,
            file,
            status,
        )
        items.append(item)
        items_by_course.setdefault(assignment.course_id, []).append(
            (assignment, item, submission)
        )

    return {
        "server_time": now,
        "fulfillment_scale": FULFILLMENT_SCALE,
        "courses": [
            {
                **course_items[0][1]["course"],
                "points": _course_points(courses[course_id], course_items),
            }
            for course_id, course_items in items_by_course.items()
        ],
        "assignments": items,
    }
