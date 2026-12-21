from sqlalchemy import Column, Integer, String

from .base import AcademicWritingSchema


class Faculty(AcademicWritingSchema):
    """A predefined faculty / organisational unit."""

    __tablename__ = "faculty"

    id = Column("id", Integer, primary_key=True)
    name = Column("name", String, nullable=False, unique=True)
    short_name = Column("short_name", String, nullable=False, unique=True)
