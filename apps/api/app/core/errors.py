"""CR#3: every error body keeps its `detail` exactly as before and gains a stable `code` and a `params` object,
so the front end can show the message in Kannada, Hindi or English.   {"detail": "...", "code": "LOGIN_INVALID", "params": {}}
"""
from typing import Any, Dict, Optional

from fastapi import Request
from fastapi.encoders import jsonable_encoder
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.core.config import settings


class CodedHTTPException(StarletteHTTPException):
    """An HTTP error that names its own code (use this in new code; older errors are mapped by `infer_code`)."""

    def __init__(self, status_code: int, detail: str, code: str, params: Optional[Dict[str, Any]] = None, headers: Optional[Dict[str, str]] = None):
        super().__init__(status_code=status_code, detail=detail, headers=headers)
        self.code, self.params = code, params or {}


def infer_code(status: int, detail: Any, path: str) -> tuple:
    """(code, params) for errors raised without one. Based on status, path and the (unchanged) English detail."""
    d = detail if isinstance(detail, str) else ""
    dl = d.lower()
    if status == 401:
        return ("LOGIN_INVALID", {}) if path.endswith("/auth/login") else ("AUTH_EXPIRED", {})
    if status == 403:
        if "phone digits" in dl:
            return "TICKET_LAST4_MISMATCH", {}
        if "x-requested-with" in dl:
            return "CSRF_HEADER_MISSING", {}
        if "outside your taluk" in dl:
            return "FORBIDDEN_TALUK", {}
        return "FORBIDDEN_ROLE", {}
    if status == 404:
        if "/public/track" in path or "complaint not found" in dl and "/public/" in path:
            return "TICKET_NOT_FOUND", {}
        if "session not found" in dl:
            return "SESSION_NOT_FOUND", {}
        return "NOT_FOUND", {}
    if status == 410:
        return ("SESSION_EXPIRED", {}) if "/conversation" in path or "session" in dl else ("GONE", {})
    if status == 413:
        if "image" in dl:
            return "IMAGE_TOO_LARGE", {"max_bytes": settings.MAX_IMAGE_BYTES}
        if "too long" in dl:
            return "AUDIO_TOO_LARGE", {"max_seconds": settings.MAX_AUDIO_SECONDS}
        return "AUDIO_TOO_LARGE", {"max_bytes": settings.MAX_AUDIO_BYTES}
    if status == 415:
        return ("IMAGE_UNSUPPORTED", {}) if ("image" in dl or "jpeg" in dl) else ("AUDIO_UNSUPPORTED", {})
    if status == 429:
        return "RATE_LIMITED", {"retry_after_seconds": 60}
    return f"HTTP_{status}", {}


def _body(detail: Any, code: str, params: Dict[str, Any]) -> Dict[str, Any]:
    return {"detail": detail, "code": code, "params": params}


async def http_exception_handler(request: Request, exc: StarletteHTTPException):
    if isinstance(exc, CodedHTTPException):
        code, params = exc.code, exc.params
    else:
        code, params = infer_code(exc.status_code, exc.detail, request.url.path)
    headers = dict(exc.headers or {})
    if exc.status_code == 429 and "retry-after" not in {k.lower() for k in headers}:
        headers["Retry-After"] = str(int(params.get("retry_after_seconds", 60)))
    return JSONResponse(status_code=exc.status_code, content=_body(exc.detail, code, params), headers=headers or None)


async def validation_exception_handler(request: Request, exc: RequestValidationError):
    errors = jsonable_encoder(exc.errors())
    fields = [{"field": ".".join(str(p) for p in e.get("loc", [])[1:]) or str(e.get("loc", [""])[-1]), "msg": e.get("msg", "")} for e in errors]
    return JSONResponse(status_code=422, content=_body(errors, "VALIDATION_ERROR", {"fields": fields}))


def register_error_handlers(app):
    app.add_exception_handler(StarletteHTTPException, http_exception_handler)
    app.add_exception_handler(RequestValidationError, validation_exception_handler)
