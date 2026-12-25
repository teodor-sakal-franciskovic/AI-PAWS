from sqlalchemy.orm import Session

from ..models.competency import Competency


def retrieve_all(db: Session) -> list[Competency]:
    return db.query(Competency).order_by(Competency.id).all()
