"""Response models for the student's own pages (dashboard and current assignments)."""

from datetime import datetime, timezone
from typing import Annotated

from pydantic import AfterValidator, BaseModel

from .evaluation import FulfillmentScaleItemResponse, GradedByResponse


def _as_utc(value: datetime) -> datetime:
    return value if value.tzinfo else value.replace(tzinfo=timezone.utc)


# The database stores naive UTC timestamps; these serialise with a trailing "Z".
UtcDatetime = Annotated[datetime, AfterValidator(_as_utc)]


class StudentPageCourseResponse(BaseModel):
    id: int
    name: str


class DashboardSummaryResponse(BaseModel):
    active_not_submitted_count: int
    urgent_count: int
    awaiting_grade_count: int


class UrgentAssignmentResponse(BaseModel):
    id: int
    name: str
    course: StudentPageCourseResponse
    submission_mode_name: str
    start_date: UtcDatetime
    end_date: UtcDatetime


class AwaitingGradeAssignmentResponse(BaseModel):
    id: int
    name: str
    course: StudentPageCourseResponse
    submission_mode_name: str
    submitted_at: UtcDatetime


class NextDeadlineResponse(BaseModel):
    assignment_names: list[str]
    end_date: UtcDatetime


class DashboardCourseResponse(BaseModel):
    id: int
    name: str
    start_date: UtcDatetime
    end_date: UtcDatetime
    instructor_name: str | None
    achieved_points: float
    max_amount_of_points: float | None
    assignment_count: int
    submitted_count: int
    active_not_submitted_count: int
    upcoming_count: int
    missed_count: int
    next_deadline: NextDeadlineResponse | None


class StudentDashboardResponse(BaseModel):
    server_time: UtcDatetime
    urgent_deadline_days: int
    summary: DashboardSummaryResponse
    urgent_assignments: list[UrgentAssignmentResponse]
    awaiting_grade_assignments: list[AwaitingGradeAssignmentResponse]
    courses: list[DashboardCourseResponse]


# The models below are dumped with exclude_unset=True: a field the service doesn't
# set is left out of the response.


class CurrentRuleResponse(BaseModel):
    id: int
    name: str
    user_description: str | None
    max_points: float | None
    achieved_points: float | None = None
    fulfillment_value: int | None = None
    feedback_text: str | None = None


class CurrentRuleGroupResponse(BaseModel):
    id: int | None
    name: str | None
    percentage_of_points_in_assignment: float | None
    max_points: float | None
    achieved_points: float | None = None
    rules: list[CurrentRuleResponse]


class CurrentSubmissionResponse(BaseModel):
    """Empty ({}) when nothing was submitted."""

    id: int | None = None
    submitted_at: UtcDatetime | None = None
    achieved_points: float | None = None
    achieved_points_percentage: float | None = None
    graded_by: GradedByResponse | None = None
    rule_groups: list[CurrentRuleGroupResponse] | None = None


class CurrentCourseResponse(StudentPageCourseResponse):
    start_date: UtcDatetime
    end_date: UtcDatetime
    instructor_name: str | None


class CurrentEvaluativeAssignmentResponse(BaseModel):
    id: int
    name: str
    course: CurrentCourseResponse
    start_date: UtcDatetime
    end_date: UtcDatetime
    max_points: float | None
    submission_mode_name: str
    status: str
    rule_groups: list[CurrentRuleGroupResponse] | None = None
    submission: CurrentSubmissionResponse


class CurrentEvaluativeAssignmentsResponse(BaseModel):
    server_time: UtcDatetime
    fulfillment_scale: list[FulfillmentScaleItemResponse]
    assignments: list[CurrentEvaluativeAssignmentResponse]
