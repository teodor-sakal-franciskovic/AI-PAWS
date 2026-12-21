from typing import Annotated

from fastapi import APIRouter, Depends, Query
from fastapi.responses import JSONResponse, Response, StreamingResponse
from sqlalchemy.orm import Session

from ..dependencies.auth import get_current_active_user, require_role
from ..dependencies.db import get_db
from ..exceptions import ApiError
from ..models.role import Role
from ..models.user import User
from ..schemas.assignment import SubmissionOverviewResponse
from ..schemas.course import CourseCreate, CourseDetailResponse, CourseUpdate
from ..schemas.evaluation import (
    EvaluationResponse,
    FinalEvaluationRequest,
    SubmissionEvaluationResponse,
)
from ..schemas.group import StudentIdsRequest
from ..schemas.response import GenericResponse, IdResponse, NameAvailabilityResponse
from ..schemas.submission import StudentsWithSubmissionsResponse
from ..services.assignment import build_submissions_zip, get_submission_overview
from ..services.course import (
    create_course,
    delete_course,
    get_all_courses,
    get_course_by_id,
    get_courses_for_instructor,
    get_courses_for_student,
    is_course_name_available,
    update_course,
)
from ..services.course_export import build_course_points_workbook
from ..services.group import (
    get_assigned_students_for_instructor,
    get_available_students_for_course,
    get_unassigned_students_for_course,
    set_assigned_students_for_instructor,
)
from ..services.evaluation import get_submission_evaluation, save_final_evaluation
from ..services.submission import get_evaluative_submissions_for_my_students

router = APIRouter(
    prefix="/courses",
    tags=["courses"],
    responses={404: {"description": "Not found"}},
)


@router.post("/", response_model=GenericResponse, status_code=201)
def create_course_endpoint(
    data: CourseCreate,
    role: Annotated[Role, Depends(require_role("Instructor"))],
    current_user: Annotated[User, Depends(get_current_active_user)],
    db: Session = Depends(get_db),
):
    course_id = create_course(db, data, current_user.id)
    return JSONResponse(
        status_code=201,
        content=GenericResponse(
            message="Course successfully created.",
            data=IdResponse(id=course_id).model_dump(),
        ).model_dump(),
    )


@router.get("/instructor", response_model=GenericResponse)
def get_courses_endpoint(
    role: Annotated[Role, Depends(require_role("Instructor"))],
    current_user: Annotated[User, Depends(get_current_active_user)],
    db: Session = Depends(get_db),
):
    courses = get_courses_for_instructor(db, current_user.id)
    return JSONResponse(
        status_code=200,
        content=GenericResponse(
            message="Successfully retrieved courses.",
            data=[
                CourseDetailResponse.model_validate(c).model_dump(mode="json")
                for c in courses
            ],
        ).model_dump(),
    )


@router.get("/student", response_model=GenericResponse)
def get_courses_for_student_endpoint(
    role: Annotated[Role, Depends(require_role("Student"))],
    current_user: Annotated[User, Depends(get_current_active_user)],
    db: Session = Depends(get_db),
):
    courses = get_courses_for_student(db, current_user.id)
    return JSONResponse(
        status_code=200,
        content=GenericResponse(
            message="Successfully retrieved courses.",
            data=[
                CourseDetailResponse.model_validate(c).model_dump(mode="json")
                for c in courses
            ],
        ).model_dump(),
    )


@router.get("/", response_model=GenericResponse)
def get_all_courses_endpoint(
    role: Annotated[Role, Depends(require_role("Instructor"))],
    db: Session = Depends(get_db),
):
    courses = get_all_courses(db)
    return JSONResponse(
        status_code=200,
        content=GenericResponse(
            message="Successfully retrieved courses.",
            data=[
                CourseDetailResponse.model_validate(c).model_dump(mode="json")
                for c in courses
            ],
        ).model_dump(),
    )


@router.get("/check-name", response_model=GenericResponse)
def check_course_name_endpoint(
    role: Annotated[Role, Depends(require_role("Instructor"))],
    name: str,
    exclude_id: int | None = None,
    db: Session = Depends(get_db),
):
    available = is_course_name_available(db, name, exclude_id)
    return JSONResponse(
        status_code=200,
        content=GenericResponse(
            message="Successfully checked course name availability.",
            data=NameAvailabilityResponse(name_available=available).model_dump(),
        ).model_dump(),
    )


@router.get("/{course_id}", response_model=GenericResponse)
def get_course_by_id_endpoint(
    course_id: int,
    role: Annotated[Role, Depends(require_role("Instructor"))],
    db: Session = Depends(get_db),
):
    course = get_course_by_id(db, course_id)
    if not course:
        raise ApiError(404, "COURSE_NOT_FOUND", "Course not found.")
    return JSONResponse(
        status_code=200,
        content=GenericResponse(
            message="Successfully retrieved course.",
            data=CourseDetailResponse.model_validate(course).model_dump(mode="json"),
        ).model_dump(),
    )


@router.put("/{course_id}", status_code=204)
def update_course_endpoint(
    course_id: int,
    data: CourseUpdate,
    role: Annotated[Role, Depends(require_role("Instructor"))],
    current_user: Annotated[User, Depends(get_current_active_user)],
    db: Session = Depends(get_db),
):
    update_course(db, course_id, data, current_user.id)
    return Response(status_code=204)


@router.delete("/{course_id}", status_code=204)
def delete_course_endpoint(
    course_id: int,
    role: Annotated[Role, Depends(require_role("Instructor"))],
    db: Session = Depends(get_db),
):
    delete_course(db, course_id)
    return Response(status_code=204)


@router.get("/{course_id}/students/mine", response_model=GenericResponse)
def get_my_students_for_course_endpoint(
    course_id: int,
    role: Annotated[Role, Depends(require_role("Instructor"))],
    current_user: Annotated[User, Depends(get_current_active_user)],
    db: Session = Depends(get_db),
):
    students = get_assigned_students_for_instructor(db, course_id, current_user.id)
    return JSONResponse(
        status_code=200,
        content=GenericResponse(
            message="Successfully retrieved your assigned students for this course.",
            data=[s.model_dump(mode="json") for s in students],
        ).model_dump(),
    )


@router.get(
    "/{course_id}/students/mine/submissions/evaluative",
    response_model=GenericResponse,
)
def get_my_students_evaluative_submissions_endpoint(
    course_id: int,
    role: Annotated[Role, Depends(require_role("Instructor"))],
    current_user: Annotated[User, Depends(get_current_active_user)],
    db: Session = Depends(get_db),
):
    result = get_evaluative_submissions_for_my_students(db, course_id, current_user.id)
    return JSONResponse(
        status_code=200,
        content=GenericResponse(
            message="Successfully retrieved evaluative submissions.",
            data=StudentsWithSubmissionsResponse.model_validate(result).model_dump(
                mode="json"
            ),
        ).model_dump(),
    )


@router.get(
    "/{course_id}/submissions/{submission_id}/evaluation",
    response_model=GenericResponse,
)
def get_submission_evaluation_endpoint(
    course_id: int,
    submission_id: int,
    role: Annotated[Role, Depends(require_role("Instructor"))],
    current_user: Annotated[User, Depends(get_current_active_user)],
    db: Session = Depends(get_db),
):
    evaluation = get_submission_evaluation(db, course_id, submission_id, current_user.id)
    return JSONResponse(
        status_code=200,
        content=GenericResponse(
            message="Submission evaluation retrieved successfully.",
            data=SubmissionEvaluationResponse.model_validate(evaluation).model_dump(
                mode="json"
            ),
        ).model_dump(),
    )


@router.post(
    "/{course_id}/submissions/{submission_id}/evaluation/final",
    response_model=GenericResponse,
    status_code=201,
)
def create_final_evaluation_endpoint(
    course_id: int,
    submission_id: int,
    data: FinalEvaluationRequest,
    role: Annotated[Role, Depends(require_role("Instructor"))],
    current_user: Annotated[User, Depends(get_current_active_user)],
    db: Session = Depends(get_db),
):
    evaluation = save_final_evaluation(
        db, course_id, submission_id, current_user.id, data.rule_evaluations, is_update=False
    )
    return JSONResponse(
        status_code=201,
        content=GenericResponse(
            message="Evaluation successfully created.",
            data=EvaluationResponse.model_validate(evaluation).model_dump(mode="json"),
        ).model_dump(),
    )


@router.put(
    "/{course_id}/submissions/{submission_id}/evaluation/final",
    response_model=GenericResponse,
)
def update_final_evaluation_endpoint(
    course_id: int,
    submission_id: int,
    data: FinalEvaluationRequest,
    role: Annotated[Role, Depends(require_role("Instructor"))],
    current_user: Annotated[User, Depends(get_current_active_user)],
    db: Session = Depends(get_db),
):
    evaluation = save_final_evaluation(
        db, course_id, submission_id, current_user.id, data.rule_evaluations, is_update=True
    )
    return JSONResponse(
        status_code=200,
        content=GenericResponse(
            message="Evaluation successfully updated.",
            data=EvaluationResponse.model_validate(evaluation).model_dump(mode="json"),
        ).model_dump(),
    )


def _positive_id(value: str, code: str, name: str) -> int:
    if not (value.isascii() and value.isdigit()) or int(value) == 0:
        raise ApiError(400, code, f"{name} must be a positive integer.")
    return int(value)


def _iter_and_close(file, chunk_size: int = 1024 * 1024):
    try:
        while chunk := file.read(chunk_size):
            yield chunk
    finally:
        file.close()


@router.get(
    "/{course_id}/assignments/submission-overview", response_model=GenericResponse
)
def get_submission_overview_endpoint(
    course_id: str,
    role: Annotated[Role, Depends(require_role("Instructor"))],
    current_user: Annotated[User, Depends(get_current_active_user)],
    db: Session = Depends(get_db),
):
    overview = get_submission_overview(
        db, _positive_id(course_id, "INVALID_COURSE_ID", "course_id"), current_user.id
    )
    return JSONResponse(
        status_code=200,
        content=GenericResponse(
            message="Successfully retrieved the submission overview.",
            data=SubmissionOverviewResponse.model_validate(overview).model_dump(
                mode="json"
            ),
        ).model_dump(),
    )


@router.get("/{course_id}/assignments/{assignment_id}/submissions/zip")
def download_submissions_zip_endpoint(
    course_id: str,
    assignment_id: str,
    role: Annotated[Role, Depends(require_role("Instructor"))],
    current_user: Annotated[User, Depends(get_current_active_user)],
    db: Session = Depends(get_db),
):
    archive, file_name = build_submissions_zip(
        db,
        _positive_id(course_id, "INVALID_COURSE_ID", "course_id"),
        _positive_id(assignment_id, "INVALID_ASSIGNMENT_ID", "assignment_id"),
        current_user.id,
    )
    return StreamingResponse(
        _iter_and_close(archive),
        media_type="application/zip",
        headers={"Content-Disposition": f'attachment; filename="{file_name}"'},
    )


@router.get("/{course_id}/points/export")
def export_course_points_endpoint(
    course_id: str,
    role: Annotated[Role, Depends(require_role("Instructor"))],
    current_user: Annotated[User, Depends(get_current_active_user)],
    db: Session = Depends(get_db),
):
    content, file_name = build_course_points_workbook(
        db, _positive_id(course_id, "INVALID_COURSE_ID", "course_id"), current_user.id
    )
    return Response(
        content=content,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": f'attachment; filename="{file_name}"'},
    )


@router.get("/{course_id}/students/unassigned", response_model=GenericResponse)
def get_unassigned_students_for_course_endpoint(
    course_id: int,
    role: Annotated[Role, Depends(require_role("Instructor"))],
    current_user: Annotated[User, Depends(get_current_active_user)],
    db: Session = Depends(get_db),
):
    students = get_unassigned_students_for_course(db, course_id, current_user.id)
    return JSONResponse(
        status_code=200,
        content=GenericResponse(
            message="Successfully retrieved unassigned students for this course.",
            data=[s.model_dump(mode="json") for s in students],
        ).model_dump(),
    )


@router.get("/{course_id}/students/available-for-group", response_model=GenericResponse)
def get_available_students_for_group_endpoint(
    course_id: int,
    role: Annotated[Role, Depends(require_role("Instructor"))],
    current_user: Annotated[User, Depends(get_current_active_user)],
    excluded_ids: str | None = Query(default=None),
    db: Session = Depends(get_db),
):
    try:
        parsed_excluded_ids = (
            [int(v) for v in excluded_ids.split(",") if v.strip()]
            if excluded_ids
            else []
        )
    except ValueError:
        raise ApiError(
            400, "VALIDATION_ERROR", "excluded_ids must be a comma-separated list of integers."
        )
    students = get_available_students_for_course(
        db, course_id, parsed_excluded_ids, current_user.id
    )
    return JSONResponse(
        status_code=200,
        content=GenericResponse(
            message="Successfully retrieved available students.",
            data=[s.model_dump(mode="json") for s in students],
        ).model_dump(),
    )


@router.put("/{course_id}/students/mine", status_code=204)
def set_my_students_for_course_endpoint(
    course_id: int,
    data: StudentIdsRequest,
    role: Annotated[Role, Depends(require_role("Instructor"))],
    current_user: Annotated[User, Depends(get_current_active_user)],
    db: Session = Depends(get_db),
):
    set_assigned_students_for_instructor(
        db, course_id, data.student_ids, current_user.id
    )
    return Response(status_code=204)
