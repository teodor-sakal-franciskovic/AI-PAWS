import re
from typing import Annotated

from fastapi import APIRouter, BackgroundTasks, Depends, status
from fastapi.responses import JSONResponse
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import Session

from ..dependencies.auth import (
    get_current_active_user,
    get_current_active_user_role,
    require_role,
)
from ..dependencies.db import get_db
from ..exceptions import ApiError
from ..models.role import Role
from ..models.user import User
from ..schemas.response import GenericResponse
from ..schemas.student import StudentBatchRegisterRequest, StudentBatchRegisterResponse
from ..schemas.student_pages import (
    CurrentEvaluativeAssignmentsResponse,
    StudentDashboardResponse,
)
from ..services.student import (
    register_students,
    search_students_service,
    send_batch_registration_emails,
)
from ..services.student_pages import (
    get_current_evaluative_assignments,
    get_student_dashboard,
)
from ..utils.logger import logger

MAX_URGENT_DEADLINE_DAYS = 30

router = APIRouter(
    prefix="/students",
    tags=["students"],
    responses={404: {"description": "Not found"}},
)


@router.post("/batch", status_code=status.HTTP_201_CREATED)
def register_students_endpoint(
    data: StudentBatchRegisterRequest,
    background_tasks: BackgroundTasks,
    role: Annotated[Role, Depends(require_role("Instructor"))],
    current_user: Annotated[User, Depends(get_current_active_user)],
    db: Session = Depends(get_db),
):
    registered, email_jobs = register_students(data.students, db, current_user.id)
    background_tasks.add_task(send_batch_registration_emails, email_jobs)
    return JSONResponse(
        status_code=status.HTTP_201_CREATED,
        content=GenericResponse(
            message=f"Successfully registered {registered} students.",
            data=StudentBatchRegisterResponse(registered_count=registered).model_dump(),
        ).model_dump(),
    )


@router.get("/search", response_model=GenericResponse)
def search_students_endpoint(
    role: Annotated[Role, Depends(require_role("Instructor"))],
    current_user: Annotated[User, Depends(get_current_active_user)],
    email: str | None = None,
    name: str | None = None,
    surname: str | None = None,
    faculty: str | None = None,
    index: str | None = None,
    db: Session = Depends(get_db),
):
    result = search_students_service(
        db, current_user.id, email, name, surname, faculty, index
    )
    return JSONResponse(
        status_code=200,
        content=GenericResponse(
            message="Successfully searched students.",
            data=[s.model_dump(mode="json") for s in result],
        ).model_dump(),
    )


def _require_dashboard_student(
    role: Annotated[Role, Depends(get_current_active_user_role)],
) -> Role:
    if role.name != "Student":
        raise ApiError(
            403,
            "STUDENT_DASHBOARD_FORBIDDEN",
            "Access to the student dashboard is not allowed.",
        )
    return role


def _parse_urgent_deadline_days(value: str | None) -> int:
    if value is not None and re.fullmatch(r"[0-9]{1,2}", value):
        if 1 <= int(value) <= MAX_URGENT_DEADLINE_DAYS:
            return int(value)
    raise ApiError(
        400,
        "INVALID_URGENT_DEADLINE_DAYS",
        "urgent_deadline_days must be an integer between 1 and "
        f"{MAX_URGENT_DEADLINE_DAYS}.",
        data={"field": "urgent_deadline_days"},
    )


@router.get("/me/dashboard", response_model=GenericResponse)
def retrieve_my_dashboard_endpoint(
    role: Annotated[Role, Depends(_require_dashboard_student)],
    current_user: Annotated[User, Depends(get_current_active_user)],
    urgent_deadline_days: str | None = None,
    db: Session = Depends(get_db),
):
    days = _parse_urgent_deadline_days(urgent_deadline_days)
    try:
        dashboard = StudentDashboardResponse.model_validate(
            get_student_dashboard(db, current_user.id, days)
        ).model_dump(mode="json")
    except OperationalError:
        raise
    except Exception:
        logger.exception(f"Failed to build the dashboard of student {current_user.id}")
        raise ApiError(
            500, "STUDENT_DASHBOARD_ERROR", "Unable to load the student dashboard."
        )
    return JSONResponse(
        status_code=200,
        content=GenericResponse(
            message="Successfully retrieved student dashboard.", data=dashboard
        ).model_dump(),
    )


@router.get("/me/assignments/current/evaluative", response_model=GenericResponse)
def retrieve_my_current_evaluative_assignments_endpoint(
    role: Annotated[Role, Depends(require_role("Student"))],
    current_user: Annotated[User, Depends(get_current_active_user)],
    db: Session = Depends(get_db),
):
    result = CurrentEvaluativeAssignmentsResponse.model_validate(
        get_current_evaluative_assignments(db, current_user.id)
    )
    return JSONResponse(
        status_code=200,
        content=GenericResponse(
            message="Successfully retrieved evaluative assignments.",
            data=result.model_dump(mode="json", exclude_unset=True),
        ).model_dump(),
    )
