from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.exception_handlers import http_exception_handler
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy.exc import OperationalError
from starlette.exceptions import HTTPException as StarletteHTTPException

from .exceptions import ApiError

# needed for Alembic migrations to work
from .models.base import AcademicWritingSchema  # noqa: F401
from .routers import (
    assignment,
    auth,
    chapter,
    competency,
    course,
    faculty,
    feedback,
    group,
    instructor,
    interactive,
    language,
    role,
    rule_group,
    student,
    submission,
    submission_mode,
    user,
)
from .services.interrupted_work import fail_interrupted_background_work


@asynccontextmanager
async def lifespan(app: FastAPI):
    fail_interrupted_background_work()
    yield


description = """

# Endpoints
## Auth

Endpoints associated with the authorisation to the system, such as the login.

## Users

Endpoints associated with the users of the system, such as the registration, retrieval, and so on.

## Roles

Endpoints associated with the user roles, such as their retrieval.

## Chapters

Endpoints associated with the written chapters, such as their retrieval.

## Groups

Endpoints associated with the student groups, such as their creation.

## Feedbacks

Endpoints associated with the paper feedback, such as the additional interactive feedback.

## Assignments

Endpoints associated with the assignments, such as their creation.

## Submission modes

Endpoints associated with the submission modes, such as their retrieval.

## Course

Endpoints associated with course creation.

## Rule groups

Endpoints associated with rule groups, such as their retrieval.

## Languages

Endpoints associated with languages, such as their retrieval.

## Instructors

Endpoints associated with instructors, such as their retrieval.

## Students

Endpoints associated with student registration, search and the student's own pages.

## Interactive

Endpoints of the interactive mode: the writing page, its drafts, AI checks and their history.

## Faculties

Endpoints associated with the predefined faculties, such as their retrieval.
"""

app = FastAPI(
    title="AI-PAWS",
    description=description,
    summary="AI-Powered Academic Writing Support",
    version="0.0.1",
    contact={
        "name": "Teodor Sakal Francišković",
        "email": "teodor.sakal_franciskovic@uns.ac.rs",
    },
    license_info={
        "name": "Apache 2.0 - License information",
        "identifier": "MIT",
    },
    docs_url="/documentation",
    redoc_url=None,
    lifespan=lifespan,
)

"""
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
"""

app.add_middleware(
    CORSMiddleware,
    allow_origin_regex=".*",
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.exception_handler(ApiError)
async def api_error_handler(request: Request, exc: ApiError):
    content = {"code": exc.code, "message": exc.message}
    if exc.data is not None:
        content["data"] = exc.data
    return JSONResponse(
        status_code=exc.status_code,
        content=content,
    )


@app.exception_handler(RequestValidationError)
async def validation_error_handler(request: Request, exc: RequestValidationError):
    return JSONResponse(
        status_code=400,
        content={"code": "VALIDATION_ERROR", "message": "Invalid request data."},
    )


@app.exception_handler(StarletteHTTPException)
async def http_error_handler(request: Request, exc: StarletteHTTPException):
    if exc.status_code == 401:
        return JSONResponse(
            status_code=401,
            content={"code": "UNAUTHORIZED", "message": str(exc.detail)},
            headers=exc.headers,
        )
    if exc.status_code >= 500:
        return JSONResponse(
            status_code=exc.status_code,
            content={"code": "INTERNAL_SERVER_ERROR", "message": str(exc.detail)},
            headers=exc.headers,
        )
    return await http_exception_handler(request, exc)


@app.exception_handler(OperationalError)
async def database_unavailable_handler(request: Request, exc: OperationalError):
    return JSONResponse(
        status_code=503,
        content={
            "code": "SERVICE_UNAVAILABLE",
            "message": "The service is temporarily unavailable. Please try again later.",
        },
    )


@app.exception_handler(Exception)
async def unexpected_error_handler(request: Request, exc: Exception):
    return JSONResponse(
        status_code=500,
        content={
            "code": "INTERNAL_SERVER_ERROR",
            "message": "An unexpected error occurred.",
        },
    )


@app.get("/")
async def health_check():
    """Health check endpoint for App Runner"""
    return {"status": "healthy", "message": "AI-PAWS API is running"}


@app.get("/health")
async def detailed_health_check():
    """Detailed health check with basic diagnostics"""
    from .settings import settings

    return {
        "status": "healthy",
        "environment": settings.environment,
        "use_aws_secrets": settings.use_aws_secrets,
    }


app.include_router(auth.router)
app.include_router(user.router)
app.include_router(role.router)
app.include_router(chapter.router)
app.include_router(group.router)
app.include_router(feedback.router)
app.include_router(assignment.router)
app.include_router(submission_mode.router)
app.include_router(competency.router)
app.include_router(course.router)
app.include_router(rule_group.router)
app.include_router(language.router)
app.include_router(instructor.router)
app.include_router(student.router)
app.include_router(submission.router)
app.include_router(faculty.router)
app.include_router(interactive.router)
