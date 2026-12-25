from sqlalchemy import (
    TIMESTAMP,
    Boolean,
    Column,
    Float,
    ForeignKey,
    Integer,
    String,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB

from .base import AcademicWritingSchema


class Assignment(AcademicWritingSchema):
    __tablename__ = "assignment"

    id = Column("id", Integer, primary_key=True)
    name = Column("name", String, nullable=False)
    start_date = Column("start_date", TIMESTAMP, nullable=False)
    end_date = Column("end_date", TIMESTAMP, nullable=False)
    description = Column("description", String, nullable=True)
    submission_mode_id = Column(
        "submission_mode_id", Integer, ForeignKey("submission_mode.id")
    )
    course_id = Column("course_id", Integer, ForeignKey("course.id"))
    percentage_of_points_in_course = Column("percentage_of_points_in_course", Float)
    # Required when a course is saved; NULL only for rows created before the limits.
    min_words = Column("min_words", Integer, nullable=True)
    max_words = Column("max_words", Integer, nullable=True)
    builds_on_previous = Column(
        "builds_on_previous", Boolean, nullable=False, server_default=text("false")
    )
    # In the editor's own format; interactive mode starts from it.
    initial_text = Column("initial_text", String, nullable=True)
    competency_order = Column(
        "competency_order", JSONB, nullable=False, default=list, server_default="[]"
    )
