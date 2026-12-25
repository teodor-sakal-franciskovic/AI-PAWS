"""Interactive mode: the student's draft, its AI checks and earlier versions of the paper."""

import enum

from sqlalchemy import (
    TIMESTAMP,
    Column,
    ForeignKey,
    Integer,
    LargeBinary,
    String,
)
from sqlalchemy.dialects.postgresql import JSONB

from .base import AcademicWritingSchema


class CheckStatus(str, enum.Enum):
    PENDING = "PENDING"
    COMPLETED = "COMPLETED"
    FAILED = "FAILED"


class InteractiveDraft(AcademicWritingSchema):
    __tablename__ = "interactive_draft"

    student_id = Column("student_id", Integer, ForeignKey("user.id"), primary_key=True)
    assignment_id = Column(
        "assignment_id", Integer, ForeignKey("assignment.id"), primary_key=True
    )
    content = Column("content", String, nullable=False)
    text = Column("text", String, nullable=False)
    updated_at = Column("updated_at", TIMESTAMP, nullable=False)
    # Highlights and hidden remarks belong to this check.
    check_id = Column("check_id", Integer, ForeignKey("interactive_check.id"))
    highlights = Column("highlights", JSONB, nullable=False, default=list)
    hidden_rule_ids = Column("hidden_rule_ids", JSONB, nullable=False, default=list)


class InteractiveCheck(AcademicWritingSchema):
    """One press of the button. A finished check never changes."""

    __tablename__ = "interactive_check"

    id = Column("id", Integer, primary_key=True)
    student_id = Column("student_id", Integer, ForeignKey("user.id"), nullable=False)
    assignment_id = Column(
        "assignment_id", Integer, ForeignKey("assignment.id"), nullable=False
    )
    status = Column("status", String, nullable=False)
    created_at = Column("created_at", TIMESTAMP, nullable=False)
    content = Column("content", String, nullable=False)
    text = Column("text", String, nullable=False)
    word_count = Column("word_count", Integer, nullable=False)
    # The rules as they were at check time; the results are added when it completes.
    rule_groups = Column("rule_groups", JSONB, nullable=False)
    competency_order = Column(
        "competency_order", JSONB, nullable=False, default=list, server_default="[]"
    )
    context_submission_id = Column(
        "context_submission_id", Integer, ForeignKey("submission.id")
    )
    context_version_id = Column(
        "context_version_id", Integer, ForeignKey("context_version.id")
    )


class ContextVersion(AcademicWritingSchema):
    """The student's current version of the earlier parts of the paper."""

    __tablename__ = "context_version"

    id = Column("id", Integer, primary_key=True)
    student_id = Column("student_id", Integer, ForeignKey("user.id"), nullable=False)
    course_id = Column("course_id", Integer, ForeignKey("course.id"), nullable=False)
    uploaded_at = Column("uploaded_at", TIMESTAMP, nullable=False)
    file_name = Column("file_name", String)
    file_bytes = Column("file_bytes", LargeBinary, nullable=False)
    text = Column("text", String, nullable=False)
    word_count = Column("word_count", Integer, nullable=False)
