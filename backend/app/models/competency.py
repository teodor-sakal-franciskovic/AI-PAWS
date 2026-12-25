from sqlalchemy import Column, Integer, String

from .base import AcademicWritingSchema


class Competency(AcademicWritingSchema):
    __tablename__ = "competency"

    id = Column("id", Integer, primary_key=True)
    code = Column("code", String, nullable=False, unique=True)
    name = Column("name", String, nullable=False)
