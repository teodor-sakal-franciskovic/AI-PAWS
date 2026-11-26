from sqlalchemy import or_
from sqlalchemy.orm import Session

from ..models.faculty import Faculty
from ..models.user import User


def search_students(
    db: Session,
    role_id: int,
    faculty_ids: list[int],
    email: str | None = None,
    name: str | None = None,
    surname: str | None = None,
    faculty: str | None = None,
    index: str | None = None,
) -> list[User]:
    query = db.query(User).filter(
        User.role_id == role_id, User.faculties.any(Faculty.id.in_(faculty_ids))
    )

    if email:
        query = query.filter(User.email.ilike(f"%{email}%"))
    if name:
        query = query.filter(User.name.ilike(f"%{name}%"))
    if surname:
        query = query.filter(User.surname.ilike(f"%{surname}%"))
    if faculty:
        query = query.filter(
            User.faculties.any(
                or_(
                    Faculty.short_name.ilike(f"%{faculty}%"),
                    Faculty.name.ilike(f"%{faculty}%"),
                )
            )
        )
    if index:
        query = query.filter(User.index.ilike(f"%{index}%"))

    return query.order_by(User.surname, User.name).all()


def retrieve_by_ids(db: Session, user_ids: list[int]) -> list[User]:
    if not user_ids:
        return []
    return db.query(User).filter(User.id.in_(user_ids)).all()


def retrieve_existing_emails(db: Session, emails: list[str]) -> set[str]:
    if not emails:
        return set()
    rows = db.query(User.email).filter(User.email.in_(emails)).all()
    return {row[0] for row in rows}


def retrieve_existing_indexes(db: Session, indexes: list[str]) -> set[str]:
    if not indexes:
        return set()
    rows = db.query(User.index).filter(User.index.in_(indexes)).all()
    return {row[0] for row in rows}
