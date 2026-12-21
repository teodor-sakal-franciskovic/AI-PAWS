from sqlalchemy import Column, ForeignKey, Integer

from .base import AcademicWritingSchema


class UserFaculty(AcademicWritingSchema):
    """Membership of a user in a faculty: instructors may have several, students have one."""

    __tablename__ = "user_faculty"

    user_id = Column("user_id", Integer, ForeignKey("user.id"), primary_key=True)
    faculty_id = Column(
        "faculty_id", Integer, ForeignKey("faculty.id"), primary_key=True, index=True
    )
