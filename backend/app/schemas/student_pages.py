"""Response models for the student's own pages (dashboard and current assignments)."""

from datetime import datetime, timezone
from typing import Annotated

from pydantic import AfterValidator, BaseModel

from .evaluation import (
    FulfillmentScaleItemResponse,
    GradedByResponse,
    SubmissionFileResponse,
)


def _as_utc(value: datetime) -> datetime:
    return value if value.tzinfo else value.replace(tzinfo=timezone.utc)


# The database stores naive UTC timestamps; these serialise with a trailing "Z".
UtcDatetime = Annotated[datetime, AfterValidator(_as_utc)]


class StudentPageCourseResponse(BaseModel):
    id: int
    name: str


class DashboardAssignmentResponse(BaseModel):
    id: int
    name: str
    course: StudentPageCourseResponse


class NotSubmittedAssignmentResponse(DashboardAssignmentResponse):
    deadline: UtcDatetime


class ActiveAssignmentResponse(DashboardAssignmentResponse):
    end_date: UtcDatetime


class DashboardEvaluativeResponse(BaseModel):
    total_current_count: int
    awaiting_grade_count: int
    not_submitted: list[NotSubmittedAssignmentResponse]


class DashboardInteractiveResponse(BaseModel):
    total_active_count: int
    upcoming_count: int
    active: list[ActiveAssignmentResponse]


class DashboardInstructorResponse(BaseModel):
    id: int
    name: str
    surname: str


class CourseEvaluativeCountsResponse(BaseModel):
    assignment_count: int
    submitted_count: int
    active_not_submitted_count: int
    upcoming_count: int
    missed_count: int


class CourseInteractiveCountsResponse(BaseModel):
    assignment_count: int
    active_count: int
    upcoming_count: int
    expired_count: int


class DashboardCourseResponse(BaseModel):
    id: int
    name: str
    start_date: UtcDatetime
    end_date: UtcDatetime
    instructor: DashboardInstructorResponse | None
    achieved_points: float
    max_amount_of_points: float | None
    evaluative: CourseEvaluativeCountsResponse
    interactive: CourseInteractiveCountsResponse


class StudentDashboardResponse(BaseModel):
    server_time: UtcDatetime
    evaluative: DashboardEvaluativeResponse
    interactive: DashboardInteractiveResponse
    courses: list[DashboardCourseResponse]


# The models below are dumped with exclude_unset=True: a field the service doesn't
# set is left out of the response.


class CurrentRuleResponse(BaseModel):
    id: int
    name: str
    user_description: str | None
    generated_description: str | None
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
    file: SubmissionFileResponse | None = None
    achieved_points: float | None = None
    achieved_points_percentage: float | None = None
    graded_by: GradedByResponse | None = None
    rule_groups: list[CurrentRuleGroupResponse] | None = None


class CurrentCourseResponse(StudentPageCourseResponse):
    start_date: UtcDatetime
    end_date: UtcDatetime
    instructor_name: str | None


class StudentCoursePointsResponse(BaseModel):
    max_points: float | None
    achieved_points: float | None
    graded_max_points: float | None
    awaiting_grade_max_points: float | None
    not_submitted_max_points: float | None


class EvaluativeCourseResponse(CurrentCourseResponse):
    points: StudentCoursePointsResponse


class CurrentEvaluativeAssignmentResponse(BaseModel):
    id: int
    name: str
    description: str | None
    course: CurrentCourseResponse
    start_date: UtcDatetime
    end_date: UtcDatetime
    min_words: int | None
    max_words: int | None
    max_points: float | None
    submission_mode_name: str
    status: str
    rule_groups: list[CurrentRuleGroupResponse] | None = None
    submission: CurrentSubmissionResponse


class EvaluativeAssignmentsResponse(BaseModel):
    server_time: UtcDatetime
    fulfillment_scale: list[FulfillmentScaleItemResponse]
    courses: list[EvaluativeCourseResponse]
    assignments: list[CurrentEvaluativeAssignmentResponse]
