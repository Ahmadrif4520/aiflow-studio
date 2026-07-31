"""Authentication middleware for AIFlow Studio.

Provides Starlette middleware that intercepts every request,
reads the Authorization header, verifies the Firebase ID token
via AuthService, and stores the authenticated user in
request.state.current_user.

Public routes (no token) will have request.state.current_user = None.
Protected routes should check request.state.current_user and raise 401 if None.

Responsibilities:
- Read Authorization: Bearer <token> header
- Verify Firebase ID Token via AuthService
- Store current user in request.state.current_user
- Return HTTP 401 if token is present but invalid
"""

import logging
from typing import Callable

from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import JSONResponse

from app.services.auth_service import AuthService, AuthServiceError, TokenVerificationError

logger = logging.getLogger(__name__)

# Routes that do not require authentication
PUBLIC_PREFIXES: list[str] = [
    "/api/health",
    "/docs",
    "/redoc",
    "/openapi.json",
]


def _is_public_route(path: str) -> bool:
    """Check if a route is public (no auth required).

    Args:
        path: Request path.

    Returns:
        bool: True if route is public.
    """
    return any(path.startswith(prefix) for prefix in PUBLIC_PREFIXES)


def _build_error_response(status_code: int, code: str, message: str) -> JSONResponse:
    """Build a standardized error JSON response.

    Args:
        status_code: HTTP status code.
        code: Error code for client.
        message: Human-readable error message.

    Returns:
        JSONResponse: Formatted error response.
    """
    return JSONResponse(
        status_code=status_code,
        content={
            "success": False,
            "error": {
                "code": code,
                "message": message
            }
        }
    )


class AuthMiddleware(BaseHTTPMiddleware):
    """Starlette middleware for Firebase authentication.

    Intercepts every HTTP request and attempts to extract
    and verify a Firebase ID token from the Authorization header.

    If a valid token is found, the corresponding UserInDB is stored
    in request.state.current_user.

    If no token is found, request.state.current_user is set to None.
    If an invalid token is found, HTTP 401 is returned immediately.

    Attributes:
        app: The ASGI application.
    """

    async def dispatch(self, request: Request, call_next: Callable) -> JSONResponse:
        """Process an incoming request through the auth middleware.

        Args:
            request: The incoming Starlette request.
            call_next: The next middleware or route handler.

        Returns:
            JSONResponse: The response from downstream or a 401 error.
        """
        # Default: no authenticated user
        request.state.current_user = None

        # Skip auth for public routes
        if _is_public_route(request.url.path):
            return await call_next(request)

        # Extract Authorization header
        auth_header: str | None = request.headers.get("authorization")

        # No header = unauthenticated (public access)
        if auth_header is None:
            return await call_next(request)

        # Validate Bearer format
        if not auth_header.startswith("Bearer "):
            logger.warning("Malformed Authorization header")
            return _build_error_response(
                status_code=401,
                code="MALFORMED_TOKEN",
                message="Authorization header must use Bearer scheme."
            )

        token = auth_header[7:]  # Strip "Bearer "

        if not token:
            logger.warning("Empty token in Authorization header")
            return _build_error_response(
                status_code=401,
                code="EMPTY_TOKEN",
                message="Bearer token is empty."
            )

        # Verify token via AuthService
        try:
            # AuthService is created per-request to avoid stale state
            auth_service = AuthService()
            user = await auth_service.get_or_create_user(token)
            request.state.current_user = user
            logger.debug(f"Authenticated user: {user.uid}")

        except TokenVerificationError as e:
            logger.warning(f"Token verification failed: {e.code}")
            return _build_error_response(
                status_code=401,
                code=e.code,
                message=e.message
            )

        except AuthServiceError as e:
            logger.error(f"Auth service error: {e.code}")
            return _build_error_response(
                status_code=401,
                code=e.code,
                message=e.message
            )

        except RuntimeError as e:
            logger.error(f"AuthService unavailable: {e}")
            return _build_error_response(
                status_code=503,
                code="SERVICE_UNAVAILABLE",
                message="Authentication service is not available."
            )

        except Exception as e:
            logger.error(f"Unexpected auth error: {e}")
            return _build_error_response(
                status_code=500,
                code="INTERNAL_ERROR",
                message="An unexpected error occurred during authentication."
            )

        return await call_next(request)
