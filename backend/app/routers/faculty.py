from typing import Annotated

from fastapi import APIRouter, Depends
from fastapi.responses import JSONResponse
from sqlalchemy.orm import Session

from ..dependencies.auth import require_role
from ..dependencies.db import get_db
from ..models.role import Role
from ..schemas.response import GenericResponse
from ..services.faculty import get_faculties

router = APIRouter(
    prefix="/faculties",
    tags=["faculties"],
    responses={404: {"description": "Not found"}},
)


@router.get("/", response_model=GenericResponse)
def retrieve_faculties_endpoint(
    role: Annotated[Role, Depends(require_role("Instructor"))],
    db: Session = Depends(get_db),
):
    return JSONResponse(
        status_code=200,
        content=GenericResponse(
            message="Successfully retrieved faculties.",
            data=[f.model_dump(mode="json") for f in get_faculties(db)],
        ).model_dump(),
    )
