from fastapi import APIRouter, Depends
from fastapi.responses import JSONResponse
from sqlalchemy.orm import Session

from ..dependencies.db import get_db
from ..schemas.response import GenericResponse
from ..services.competency import retrieve_competencies

router = APIRouter(
    prefix="/competencies",
    tags=["competencies"],
    responses={404: {"description": "Not found"}},
)


@router.get("/", response_model=GenericResponse)
def retrieve_competencies_endpoint(db: Session = Depends(get_db)):
    return JSONResponse(
        status_code=200,
        content=GenericResponse(
            message="Successfully retrieved competencies",
            data=retrieve_competencies(db),
        ).model_dump(),
    )
