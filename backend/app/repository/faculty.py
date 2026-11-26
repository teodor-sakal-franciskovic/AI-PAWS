from sqlalchemy.orm import Session

from ..models.faculty import Faculty
from ..models.user_faculty import UserFaculty
from .submission import UNICODE_COLLATION


def _ordered_by_name(query):
    return query.order_by(Faculty.name.collate(UNICODE_COLLATION), Faculty.id)


def retrieve_all(db: Session) -> list[Faculty]:
    return _ordered_by_name(db.query(Faculty)).all()


def retrieve_by_ids(db: Session, faculty_ids: list[int]) -> list[Faculty]:
    if not faculty_ids:
        return []
    return db.query(Faculty).filter(Faculty.id.in_(faculty_ids)).all()


def retrieve_for_user(db: Session, user_id: int) -> list[Faculty]:
    query = (
        db.query(Faculty)
        .join(UserFaculty, UserFaculty.faculty_id == Faculty.id)
        .filter(UserFaculty.user_id == user_id)
    )
    return _ordered_by_name(query).all()
