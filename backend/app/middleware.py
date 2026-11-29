import logging
import time
import uuid

from fastapi import HTTPException
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import JSONResponse

from . import ratelimit, settings
from .logging_setup import request_id_var

log = logging.getLogger("platewise.request")

SECURITY_HEADERS = {
    "X-Content-Type-Options": "nosniff",
    "X-Frame-Options": "DENY",
    "Referrer-Policy": "no-referrer",
    "Permissions-Policy": "camera=(), microphone=(), geolocation=()",
    # The API only returns JSON, so lock everything down.
    "Content-Security-Policy": "default-src 'none'; frame-ancestors 'none'",
    "Cross-Origin-Resource-Policy": "same-site",
}
if settings.IS_PROD:
    SECURITY_HEADERS["Strict-Transport-Security"] = "max-age=63072000; includeSubDomains"


def _capture(exc: BaseException) -> None:
    try:
        import sentry_sdk
        sentry_sdk.capture_exception(exc)
    except Exception:  # monitoring must never break the request
        pass


class RequestContextMiddleware(BaseHTTPMiddleware):
    """Request id, access log with latency, global per-IP rate limit, body-size limit,
    last-resort 500 handler (so users never see a stack trace) and security headers."""

    async def dispatch(self, request: Request, call_next):
        rid = uuid.uuid4().hex[:12]
        request.state.request_id = rid
        token = request_id_var.set(rid)
        start = time.perf_counter()
        path = request.url.path
        try:
            try:
                if path.startswith("/api/"):
                    ratelimit.hit(f"ip:{ratelimit.client_ip(request)}", settings.GLOBAL_RATE_PER_MIN, 60)
                if request.method in ("POST", "PUT", "PATCH"):
                    cl = request.headers.get("content-length")
                    if cl is None:
                        raise HTTPException(411, "Content-Length required")
                    if not cl.isdigit() or int(cl) > settings.MAX_BODY_BYTES:
                        raise HTTPException(413, "Request body too large")
                response = await call_next(request)
            except HTTPException as e:
                response = JSONResponse({"detail": e.detail}, status_code=e.status_code, headers=e.headers)
            except Exception as e:
                log.exception("unhandled error", extra={"method": request.method, "path": path})
                _capture(e)
                response = JSONResponse({"detail": "Something went wrong on our side.", "request_id": rid}, status_code=500)
            ms = round((time.perf_counter() - start) * 1000)
            level = logging.ERROR if response.status_code >= 500 else logging.INFO
            log.log(level, "request", extra={"method": request.method, "path": path, "status": response.status_code,
                                             "ms": ms, "client": ratelimit.client_ip(request)})
            response.headers["X-Request-ID"] = rid
            for k, v in SECURITY_HEADERS.items():
                response.headers.setdefault(k, v)
            if path.startswith("/api/"):
                response.headers["Cache-Control"] = "no-store"
            return response
        finally:
            request_id_var.reset(token)
