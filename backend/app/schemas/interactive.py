from pydantic import BaseModel, Field, field_validator

from .competency import Competencies, CompetencyOrder
from .student_pages import CurrentCourseResponse, StudentPageCourseResponse, UtcDatetime

MAX_TEXT_LENGTH = 400_000
MAX_CONTENT_LENGTH = 2_000_000


class TextRequest(BaseModel):
    # The editor's own format, stored as it is.
    content: str = Field(max_length=MAX_CONTENT_LENGTH)
    # Plain text; paragraphs separated by new lines. Anchors point into it.
    text: str = Field(max_length=MAX_TEXT_LENGTH)

    @field_validator("content", "text")
    @classmethod
    def _no_null_characters(cls, value: str) -> str:
        return value.replace("\x00", "")


class RuleHighlight(BaseModel):
    rule_id: int
    # [from, to] pairs of what is still highlighted, in UTF-16 units.
    segments: list[tuple[int, int]] = Field(max_length=200)

    @field_validator("segments")
    @classmethod
    def _ordered(cls, value):
        if any(start < 0 or end <= start for start, end in value):
            raise ValueError("a segment must be [from, to] with 0 <= from < to")
        return value


class DraftRequest(TextRequest):
    check_id: int | None = None
    highlights: list[RuleHighlight] = Field(default=[], max_length=500)
    hidden_rule_ids: list[int] = Field(default=[], max_length=500)


class DraftSavedResponse(BaseModel):
    updated_at: UtcDatetime


class RuleResponse(BaseModel):
    id: int
    name: str
    user_description: str | None
    generated_description: str | None
    competencies: Competencies = []


class RuleGroupResponse(BaseModel):
    id: int
    name: str
    rules: list[RuleResponse]


class CheckSummaryResponse(BaseModel):
    fulfilled: int
    partially_fulfilled: int
    not_fulfilled: int
    not_checked: int


class LastCheckSummaryResponse(BaseModel):
    id: int
    check_number: int
    created_at: UtcDatetime
    summary: CheckSummaryResponse


class InteractiveAssignmentResponse(BaseModel):
    id: int
    name: str
    description: str | None
    course: CurrentCourseResponse
    start_date: UtcDatetime
    end_date: UtcDatetime
    min_words: int | None
    max_words: int | None
    builds_on_previous: bool
    submission_mode_name: str
    last_edited_at: UtcDatetime | None
    word_count: int | None
    checks_count: int
    last_check: LastCheckSummaryResponse | None
    rule_groups: list[RuleGroupResponse]


class InteractiveAssignmentsResponse(BaseModel):
    server_time: UtcDatetime
    assignments: list[InteractiveAssignmentResponse]


class AnchorResponse(BaseModel):
    start: int
    end: int
    quote: str
    prefix: str
    suffix: str


class CheckedRuleResponse(RuleResponse):
    # FULFILLED, PARTIALLY_FULFILLED, NOT_FULFILLED or NOT_CHECKED
    state: str
    explanation: str | None
    anchors: list[AnchorResponse]


class CheckedRuleGroupResponse(BaseModel):
    id: int
    name: str
    rules: list[CheckedRuleResponse]


class WorkspaceAssignmentResponse(BaseModel):
    id: int
    name: str
    description: str | None
    course: StudentPageCourseResponse
    start_date: UtcDatetime
    end_date: UtcDatetime
    min_words: int | None
    max_words: int | None
    builds_on_previous: bool
    initial_text: str | None
    competency_order: CompetencyOrder


class DraftResponse(BaseModel):
    content: str
    text: str
    updated_at: UtcDatetime
    word_count: int
    check_id: int | None
    highlights: list[RuleHighlight]
    hidden_rule_ids: list[int]


class LastCheckResponse(BaseModel):
    id: int
    check_number: int
    created_at: UtcDatetime
    text_changed_since: bool


class ContextSourceResponse(BaseModel):
    # EVALUATIVE_SUBMISSION, UPLOADED_VERSION or null when there is no earlier text
    source: str | None
    uploaded_at: UtcDatetime | None


class WorkspaceContextResponse(ContextSourceResponse):
    # The instructor graded the paper and no newer version was uploaded since.
    update_reminder: bool


class PreviousPaperResponse(ContextSourceResponse):
    file_name: str


class WorkspaceResponse(BaseModel):
    server_time: UtcDatetime
    assignment: WorkspaceAssignmentResponse
    draft: DraftResponse | None
    last_check: LastCheckResponse | None
    pending_check_id: int | None
    context: WorkspaceContextResponse | None
    previous_paper: PreviousPaperResponse | None
    rule_groups: list[CheckedRuleGroupResponse]


class CheckStartedResponse(BaseModel):
    id: int
    status: str


class CheckResponse(BaseModel):
    id: int
    check_number: int
    status: str
    created_at: UtcDatetime
    content: str
    text: str
    word_count: int
    context: ContextSourceResponse | None
    rule_groups: list[CheckedRuleGroupResponse]


class CheckHistoryItemResponse(BaseModel):
    id: int
    check_number: int
    status: str
    created_at: UtcDatetime
    word_count: int
    summary: CheckSummaryResponse | None


class ContextVersionResponse(BaseModel):
    id: int
    uploaded_at: UtcDatetime
    file_name: str | None
    word_count: int
