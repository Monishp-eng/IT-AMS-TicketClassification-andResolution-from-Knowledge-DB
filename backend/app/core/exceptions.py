"""Shared exceptions + FastAPI handlers.

Services raise these instead of HTTPException so they stay framework-agnostic:
  GroqError            → 502  (plan Section 6.2: never crash on LLM failures)
  NotFoundError        → 404  (e.g. another user's ticket id, Section 5A)
  BadRequestError      → 400
  UnauthorizedError    → 401  (wrong login credentials)
  NotImplementedError  → 501  "TODO: <module.function>" so stubs stay browsable in /docs
"""
from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse


class AppError(Exception):
    status_code = 400

    def __init__(self, detail: str):
        super().__init__(detail)
        self.detail = detail


class GroqError(AppError):
    status_code = 502


class NotFoundError(AppError):
    status_code = 404


class BadRequestError(AppError):
    status_code = 400


class UnauthorizedError(AppError):
    status_code = 401


def _stub_name(exc: BaseException) -> str:
    """Name of the function that raised, e.g. 'tickets.service.create_ticket'."""
    tb = exc.__traceback__
    if tb is None:
        return "unknown"
    while tb.tb_next is not None:
        tb = tb.tb_next
    frame = tb.tb_frame
    module = frame.f_globals.get("__name__", "").removeprefix("app.modules.").removeprefix("app.")
    return f"{module}.{frame.f_code.co_qualname}"


def register_exception_handlers(app: FastAPI) -> None:
    @app.exception_handler(GroqError)
    async def groq_error_handler(_: Request, exc: GroqError):
        return JSONResponse(
            status_code=502,
            content={"detail": f"AI service unavailable: {exc.detail}"},
        )

    @app.exception_handler(AppError)
    async def app_error_handler(_: Request, exc: AppError):
        headers = {"WWW-Authenticate": "Bearer"} if exc.status_code == 401 else None
        return JSONResponse(
            status_code=exc.status_code, content={"detail": exc.detail}, headers=headers
        )

    @app.exception_handler(NotImplementedError)
    async def not_implemented_handler(_: Request, exc: NotImplementedError):
        return JSONResponse(status_code=501, content={"detail": f"TODO: {_stub_name(exc)}"})
