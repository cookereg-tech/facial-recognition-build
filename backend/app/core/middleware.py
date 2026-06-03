"""Custom middleware: security headers and a double-submit CSRF guard.

Auth uses ``Authorization: Bearer`` tokens (not ambient cookies), so the JSON API is
not classically CSRF-vulnerable. The CSRF guard below is a defense-in-depth measure for
any future cookie-based or form flows: on unsafe methods it requires the ``X-CSRF-Token``
header to match the ``crs_csrf`` cookie when that cookie is present. Requests
authenticated purely by bearer token (no csrf cookie) are unaffected.
"""

from __future__ import annotations

from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import JSONResponse, Response

_SAFE_METHODS = {"GET", "HEAD", "OPTIONS", "TRACE"}


class SecurityHeadersMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next):  # type: ignore[override]
        response: Response = await call_next(request)
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault("X-Frame-Options", "DENY")
        response.headers.setdefault("Referrer-Policy", "no-referrer")
        response.headers.setdefault(
            "Strict-Transport-Security", "max-age=31536000; includeSubDomains"
        )
        response.headers.setdefault(
            "Content-Security-Policy",
            "default-src 'self'; img-src 'self' data: blob:; "
            "connect-src 'self' ws: wss:; frame-ancestors 'none'",
        )
        return response


class CSRFMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next):  # type: ignore[override]
        if request.method not in _SAFE_METHODS:
            cookie = request.cookies.get("crs_csrf")
            if cookie is not None:
                header = request.headers.get("x-csrf-token")
                if not header or header != cookie:
                    return JSONResponse(
                        {"detail": "CSRF token missing or invalid"}, status_code=403
                    )
        return await call_next(request)
