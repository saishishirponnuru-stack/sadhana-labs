import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from time import perf_counter
from uuid import uuid4

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from slowapi.errors import RateLimitExceeded
from slowapi.middleware import SlowAPIMiddleware
from starlette.exceptions import HTTPException as StarletteHTTPException
from starlette.middleware.base import RequestResponseEndpoint
from starlette.responses import Response

from app.api.account import router as account_router
from app.api.agent import router as agent_router
from app.api.companies import router as companies_router
from app.api.drills import router as drills_router
from app.api.github import router as github_router
from app.api.health import router as health_router
from app.api.leetcode import router as leetcode_router
from app.api.mocks import router as mocks_router
from app.api.plans import router as plans_router
from app.api.profile import router as profile_router
from app.api.revision import router as revision_router
from app.api.skills import router as skills_router
from app.core.config import (
    assert_auth_configuration,
    assert_sandbox_configuration,
    get_settings,
)
from app.core.errors import (
    APIError,
    api_error_handler,
    http_error_handler,
    rate_limit_error_handler,
    validation_error_handler,
)
from app.core.logging import configure_logging
from app.core.ratelimit import limiter
from app.db.session import close_database

logger = logging.getLogger("sadhana.request")
settings = get_settings()


@asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncIterator[None]:
    configure_logging()
    assert_auth_configuration(settings)
    assert_sandbox_configuration(settings)
    try:
        yield
    finally:
        await close_database()


app = FastAPI(
    title=settings.app_name,
    version="0.1.0",
    docs_url=None if settings.app_env == "production" else "/docs",
    redoc_url=None if settings.app_env == "production" else "/redoc",
    lifespan=lifespan,
)
app.state.limiter = limiter
app.add_exception_handler(APIError, api_error_handler)
app.add_exception_handler(StarletteHTTPException, http_error_handler)
app.add_exception_handler(RequestValidationError, validation_error_handler)
app.add_exception_handler(RateLimitExceeded, rate_limit_error_handler)
app.add_middleware(SlowAPIMiddleware)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PATCH", "PUT", "DELETE"],
    allow_headers=["Authorization", "Content-Type", "Idempotency-Key", "X-Request-ID"],
)


@app.middleware("http")
async def request_context(
    request: Request,
    call_next: RequestResponseEndpoint,
) -> Response:
    request_id = str(uuid4())
    started_at = perf_counter()
    response = await call_next(request)
    duration_ms = round((perf_counter() - started_at) * 1000, 2)
    logger.info(
        "request_complete",
        extra={
            "request_id": request_id,
            "context": {
                "method": request.method,
                "path": request.url.path,
                "status_code": response.status_code,
                "duration_ms": duration_ms,
            },
        },
    )
    response.headers["X-Request-ID"] = request_id
    return response


app.include_router(health_router)
app.include_router(account_router)
app.include_router(agent_router)
app.include_router(companies_router)
app.include_router(profile_router)
app.include_router(skills_router)
app.include_router(plans_router)
app.include_router(leetcode_router)
app.include_router(mocks_router)
app.include_router(drills_router)
app.include_router(github_router)
app.include_router(revision_router)
