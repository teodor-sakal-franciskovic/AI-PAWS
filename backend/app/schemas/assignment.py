import enum
from datetime import datetime
from typing import Any

from pydantic import BaseModel, Field, field_validator, model_validator

from .competency import CompetencyOrder
from .rule_group import RuleGroupLink, RuleGroupResponse


MAX_INITIAL_TEXT_LENGTH = 2_000_000


class AssignmentInput(BaseModel):
    description: str | None = None
    min_words: int = Field(ge=1, le=200_000)
    max_words: int = Field(ge=1, le=200_000)
    builds_on_previous: bool = False
    initial_text: str | None = Field(default=None, max_length=MAX_INITIAL_TEXT_LENGTH)
    competency_order: CompetencyOrder = []

    @model_validator(mode="after")
    def _ordered_word_limits(self):
        if self.min_words > self.max_words:
            raise ValueError("min_words can't be greater than max_words")
        return self

    @field_validator("description")
    @classmethod
    def _blank_description_is_none(cls, value: str | None) -> str | None:
        return (value or "").strip() or None

    @field_validator("initial_text")
    @classmethod
    def _blank_initial_text_is_none(cls, value: str | None) -> str | None:
        value = (value or "").replace("\x00", "")
        return value if value.strip() else None


class AssignmentCreate(AssignmentInput):
    name: str
    start_date: datetime
    end_date: datetime
    submission_mode_id: int
    percentage_of_points_in_course: float | None = None
    rule_groups: list[RuleGroupLink]


class AssignmentResponse(BaseModel):
    id: int
    name: str
    start_date: datetime
    end_date: datetime
    submission_mode_id: int
    submission_mode_name: str
    chapter_id: int
    chapter_name: str


class AssignmentUpdate(AssignmentInput):
    id: int | None = None
    name: str
    start_date: datetime
    end_date: datetime
    submission_mode_id: int
    percentage_of_points_in_course: float | None = None
    rule_groups: list[RuleGroupLink]


class AssignmentDetailResponse(BaseModel):
    id: int
    name: str
    description: str | None = None
    start_date: datetime
    end_date: datetime
    submission_mode_id: int
    submission_mode_name: str
    percentage_of_points_in_course: float | None = None
    min_words: int | None = None
    max_words: int | None = None
    builds_on_previous: bool = False
    initial_text: str | None = None
    competency_order: CompetencyOrder = []
    rule_groups: list[RuleGroupResponse] = []

    class Config:
        from_attributes = True


class OverviewRuleGroupResponse(BaseModel):
    id: int
    name: str
    percentage_of_points_in_assignment: float | None = None
    rules_count: int


class OverviewAssignmentResponse(BaseModel):
    id: int
    name: str
    description: str | None = None
    start_date: datetime
    end_date: datetime
    submission_mode_id: int
    percentage_of_points_in_course: float | None = None
    min_words: int | None = None
    max_words: int | None = None
    submitted_count: int
    rule_groups: list[OverviewRuleGroupResponse] = []


class OverviewCourseResponse(BaseModel):
    id: int
    name: str


class SubmissionOverviewResponse(BaseModel):
    course: OverviewCourseResponse
    assignments: list[OverviewAssignmentResponse] = []


class AssignmentRulesAssignmentResponse(BaseModel):
    id: int
    name: str
    description: str | None = None
    start_date: datetime
    end_date: datetime
    min_words: int | None = None
    max_words: int | None = None


class AssignmentRulesResponse(BaseModel):
    course: OverviewCourseResponse
    assignment: AssignmentRulesAssignmentResponse
    rule_groups: list[RuleGroupResponse] = []


class StudentAssignmentStatus(str, enum.Enum):
    NOT_SUBMITTED = "NOT_SUBMITTED"
    PENDING = "PENDING"
    FAILED = "FAILED"
    COMPLETED = "COMPLETED"
    IN_GRADING = "IN_GRADING"
    NOT_GRADED = "NOT_GRADED"
    GRADED = "GRADED"


class StudentCourseResponse(BaseModel):
    id: int
    name: str | None = None
    achieved_points: float
    max_points: float


class SubmittedSubmissionForAssignmentResponse(BaseModel):
    id: int
    name: str
    description: str | None = None
    start_date: datetime
    end_date: datetime
    min_words: int | None = None
    max_words: int | None = None
    course: StudentCourseResponse
    submission_mode: str
    status: StudentAssignmentStatus
    submission: Any
