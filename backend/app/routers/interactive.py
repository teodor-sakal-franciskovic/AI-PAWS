"""Interactive mode, for students."""

from typing import Annotated
from urllib.parse import quote

from fastapi import APIRouter, BackgroundTasks, Depends, File, Response, UploadFile
from fastapi.responses import JSONResponse
from pydantic import TypeAdapter
from sqlalchemy.orm import Session

from ..dependencies.auth import get_current_active_user, require_role
from ..dependencies.db import get_db
from ..dependencies.llm import initialise_llm
from ..models.role import Role
from ..models.user import User
from ..schemas.interactive import (
    CheckHistoryItemResponse,
    CheckResponse,
    CheckStartedResponse,
    ContextVersionResponse,
    DraftRequest,
    DraftSavedResponse,
    InteractiveAssignmentsResponse,
    TextRequest,
    WorkspaceResponse,
)
from ..schemas.response import GenericResponse
from ..services.interactive import (
    create_context_version,
    get_check,
    get_check_history,
    get_context_version_file,
    get_context_versions,
    get_interactive_assignments,
    get_previous_paper_file,
    get_workspace,
    save_draft,
    start_check,
)
from ..tasks.interactive import run_interactive_check

router = APIRouter(tags=["interactive"])

Student = Annotated[Role, Depends(require_role("Student"))]
CurrentUser = Annotated[User, Depends(get_current_active_user)]
Database = Annotated[Session, Depends(get_db)]


def _respond(schema, result, message: str, status_code: int = 200) -> JSONResponse:
    adapter = TypeAdapter(schema)
    data = adapter.dump_python(adapter.validate_python(result), mode="json")
    return JSONResponse(
        status_code=status_code,
        content=GenericResponse(message=message, data=data).model_dump(),
    )


@router.get(
    "/students/me/assignments/current/interactive", response_model=GenericResponse
)
def current_interactive_assignments_endpoint(
    role: Student, current_user: CurrentUser, db: Database
):
    return _respond(
        InteractiveAssignmentsResponse,
        get_interactive_assignments(db, current_user.id, ended=False),
        "Successfully retrieved interactive assignments.",
    )


@router.get("/students/me/assignments/ended/interactive", response_model=GenericResponse)
def ended_interactive_assignments_endpoint(
    role: Student, current_user: CurrentUser, db: Database
):
    return _respond(
        InteractiveAssignmentsResponse,
        get_interactive_assignments(db, current_user.id, ended=True),
        "Successfully retrieved interactive assignments.",
    )


@router.get("/assignments/{assignment_id}/interactive", response_model=GenericResponse)
def workspace_endpoint(
    assignment_id: int, role: Student, current_user: CurrentUser, db: Database
):
    return _respond(
        WorkspaceResponse,
        get_workspace(db, assignment_id, current_user.id),
        "Successfully retrieved the assignment.",
    )


@router.put("/assignments/{assignment_id}/draft", response_model=GenericResponse)
def save_draft_endpoint(
    assignment_id: int,
    body: DraftRequest,
    role: Student,
    current_user: CurrentUser,
    db: Database,
):
    return _respond(
        DraftSavedResponse,
        save_draft(db, assignment_id, current_user.id, body),
        "Draft saved.",
    )


@router.post(
    "/assignments/{assignment_id}/interactive-checks",
    response_model=GenericResponse,
    status_code=202,
)
def start_check_endpoint(
    assignment_id: int,
    body: TextRequest,
    background_tasks: BackgroundTasks,
    role: Student,
    current_user: CurrentUser,
    db: Database,
    llm=Depends(initialise_llm),
):
    check, is_new = start_check(
        db, assignment_id, current_user.id, body.content, body.text
    )
    if is_new:
        background_tasks.add_task(run_interactive_check, check.id, llm)
    return _respond(
        CheckStartedResponse,
        {"id": check.id, "status": check.status},
        "The text is being checked."
        if is_new
        else "Nothing changed since the last check.",
        202 if is_new else 200,
    )


@router.get(
    "/assignments/{assignment_id}/interactive-checks", response_model=GenericResponse
)
def check_history_endpoint(
    assignment_id: int, role: Student, current_user: CurrentUser, db: Database
):
    return _respond(
        list[CheckHistoryItemResponse],
        get_check_history(db, assignment_id, current_user.id),
        "Successfully retrieved the checks.",
    )


@router.get(
    "/assignments/{assignment_id}/interactive-checks/{check_id}",
    response_model=GenericResponse,
)
def check_endpoint(
    assignment_id: int,
    check_id: int,
    role: Student,
    current_user: CurrentUser,
    db: Database,
):
    return _respond(
        CheckResponse,
        get_check(db, assignment_id, current_user.id, check_id),
        "Successfully retrieved the check.",
    )


@router.post(
    "/assignments/{assignment_id}/context-versions",
    response_model=GenericResponse,
    status_code=201,
)
def upload_context_version_endpoint(
    assignment_id: int,
    role: Student,
    current_user: CurrentUser,
    db: Database,
    file: UploadFile = File(...),
):
    return _respond(
        ContextVersionResponse,
        create_context_version(
            db,
            assignment_id,
            current_user.id,
            file.file.read(),
            file.filename,
            file.content_type,
        ),
        "Version saved.",
        201,
    )


@router.get(
    "/assignments/{assignment_id}/context-versions", response_model=GenericResponse
)
def context_versions_endpoint(
    assignment_id: int, role: Student, current_user: CurrentUser, db: Database
):
    return _respond(
        list[ContextVersionResponse],
        get_context_versions(db, assignment_id, current_user.id),
        "Successfully retrieved the versions.",
    )


@router.get("/assignments/{assignment_id}/previous-paper")
def previous_paper_endpoint(
    assignment_id: int, role: Student, current_user: CurrentUser, db: Database
):
    file_bytes, file_name = get_previous_paper_file(db, assignment_id, current_user.id)
    # Inline: it is shown beside the editor.
    return Response(
        content=file_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": f"inline; filename*=UTF-8''{quote(file_name)}"},
    )


@router.get("/assignments/{assignment_id}/context-versions/{version_id}/file")
def context_version_file_endpoint(
    assignment_id: int,
    version_id: int,
    role: Student,
    current_user: CurrentUser,
    db: Database,
):
    version = get_context_version_file(db, assignment_id, current_user.id, version_id)
    file_name = version.file_name or f"version-{version.id}.pdf"
    return Response(
        content=version.file_bytes,
        media_type="application/pdf",
        headers={
            "Content-Disposition": f"attachment; filename*=UTF-8''{quote(file_name)}"
        },
    )
