"""Edge context middleware for AIFlow Studio.

Provides Starlette middleware that extracts edge_id from the
request path, loads the edge via EdgeService, validates
access, and stores the edge in request.state.current_edge.

Routes without an edge_id in the path are skipped.

Responsibilities:
- Read edge_id from request path
- Get current user from request.state.current_user (set by AuthMiddleware)
- Call EdgeService to load and validate edge
- Store edge in request.state.current_edge
- Return HTTP 404 if edge not found
- Return HTTP 403 if user does not have access
"""

import logging
import re
from typing import Callable

from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import JSONResponse

from app.models.edge import EdgeInDB
from app.services.edge_service import (
    EdgeAuthorizationError,
    EdgeNotFoundError,
    EdgeService,
    EdgeServiceError,
)

logger = logging.getLogger(__name__)

# Regex pattern to extract edge_id from URL paths like:
# /api/edges/{edge_id}
# /api/edges/{edge_id}/execute
# /api/workflows/{workflow_id}/edges/{edge_id}
# /api/workflows/{workflow_id}/edges/{edge_id}/execute
_EDGE_ID_PATTERN = re.compile(r"/edges/([^/]+)")


def _extract_edge_id(path: str) -> str | None:
    """Extract edge_id from request path.

    Matches paths like:
        /api/edges/{edge_id}
        /api/edges/{edge_id}/execute
        /api/workflows/{workflow_id}/edges/{edge_id}
        /api/workflows/{workflow_id}/edges/{edge_id}/execute

    Args:
        path: Request URL path.

    Returns:
        str | None: Extracted edge_id or None if not found.
    """
    match = _EDGE_ID_PATTERN.search(path)
    if match:
        return match.group(1)
    return None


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


class EdgeMiddleware(BaseHTTPMiddleware):
    """Starlette middleware for edge context loading.

    Intercepts requests that contain an edge_id in the path,
    loads the edge from Firestore via EdgeService, validates
    that the current user has access, and stores the edge
    in request.state.current_edge.

    If the route does not contain an edge_id, the middleware
    is skipped entirely.

    Attributes:
        app: The ASGI application.
    """

    async def dispatch(self, request: Request, call_next: Callable) -> JSONResponse:
        """Process an incoming request through the edge middleware.

        Args:
            request: The incoming Starlette request.
            call_next: The next middleware or route handler.

        Returns:
            JSONResponse: The response from downstream or an error.
        """
        # Default: no edge loaded
        request.state.current_edge = None

        # Extract edge_id from path
        edge_id = _extract_edge_id(request.url.path)

        # Skip if no edge_id in path
        if edge_id is None:
            return await call_next(request)

        # Get current user from auth middleware
        current_user = getattr(request.state, "current_user", None)

        # If no user, skip (auth middleware handles 401)
        if current_user is None:
            logger.debug(
                f"Edge middleware: no authenticated user, "
                f"skipping edge load for {edge_id}"
            )
            return await call_next(request)

        # Load edge via EdgeService
        try:
            edge_service = EdgeService()
            edge = await edge_service.get_edge(
                edge_id=edge_id,
                owner_uid=current_user.uid
            )

            # Store edge in request state
            request.state.current_edge = edge
            logger.debug(
                f"Edge loaded: {edge_id} "
                f"for user: {current_user.uid}"
            )

        except EdgeNotFoundError as e:
            logger.warning(f"Edge not found: {edge_id}")
            return _build_error_response(
                status_code=404,
                code=e.code,
                message=e.message
            )

        except EdgeAuthorizationError as e:
            logger.warning(
                f"Access denied: user {current_user.uid} "
                f"cannot access edge {edge_id}"
            )
            return _build_error_response(
                status_code=403,
                code=e.code,
                message=e.message
            )

        except EdgeServiceError as e:
            logger.error(f"Edge service error: {e.code} - {e.message}")
            return _build_error_response(
                status_code=500,
                code=e.code,
                message=e.message
            )

        except RuntimeError as e:
            logger.error(f"EdgeService unavailable: {e}")
            return _build_error_response(
                status_code=503,
                code="SERVICE_UNAVAILABLE",
                message="Edge service is not available."
            )

        except Exception as e:
            logger.error(f"Unexpected edge middleware error: {e}")
            return _build_error_response(
                status_code=500,
                code="INTERNAL_ERROR",
                message="An unexpected error occurred while loading the edge."
            )

        return await call_next(request)
