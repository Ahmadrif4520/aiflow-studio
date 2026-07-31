"""Project context middleware for AIFlow Studio.

Provides Starlette middleware that extracts project_id from the
request path, loads the project via ProjectService, validates
ownership, and stores the project in request.state.current_project.

Routes without a project_id in the path are skipped.

Responsibilities:
- Read project_id from request path
- Get current user from request.state.current_user (set by AuthMiddleware)
- Call ProjectService to load and validate project
- Store project in request.state.current_project
- Return HTTP 404 if project not found
- Return HTTP 403 if user is not the owner
"""

import logging
import re
from typing import Callable

from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import JSONResponse

from app.models.project import ProjectInDB
from app.services.project_service import (
    ProjectAuthorizationError,
    ProjectNotFoundError,
    ProjectService,
    ProjectServiceError,
)

logger = logging.getLogger(__name__)

# Regex pattern to extract project_id from URL paths like:
# /api/projects/{project_id}
# /api/projects/{project_id}/workflows
# /api/projects/{project_id}/workflows/{workflow_id}
_PROJECT_ID_PATTERN = re.compile(r"/api/projects/([^/]+)")


def _extract_project_id(path: str) -> str | None:
    """Extract project_id from request path.

    Matches paths like:
        /api/projects/{project_id}
        /api/projects/{project_id}/anything

    Args:
        path: Request URL path.

    Returns:
        str | None: Extracted project_id or None if not found.
    """
    match = _PROJECT_ID_PATTERN.search(path)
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


class ProjectMiddleware(BaseHTTPMiddleware):
    """Starlette middleware for project context loading.

    Intercepts requests that contain a project_id in the path,
    loads the project from Firestore via ProjectService, validates
    that the current user is the owner, and stores the project
    in request.state.current_project.

    If the route does not contain a project_id, the middleware
    is skipped entirely.

    Attributes:
        app: The ASGI application.
    """

    async def dispatch(self, request: Request, call_next: Callable) -> JSONResponse:
        """Process an incoming request through the project middleware.

        Args:
            request: The incoming Starlette request.
            call_next: The next middleware or route handler.

        Returns:
            JSONResponse: The response from downstream or an error.
        """
        # Default: no project loaded
        request.state.current_project = None

        # Extract project_id from path
        project_id = _extract_project_id(request.url.path)

        # Skip if no project_id in path
        if project_id is None:
            return await call_next(request)

        # Get current user from auth middleware
        current_user = getattr(request.state, "current_user", None)

        # If no user, skip (auth middleware handles 401)
        if current_user is None:
            logger.debug(
                f"Project middleware: no authenticated user, "
                f"skipping project load for {project_id}"
            )
            return await call_next(request)

        # Load project via ProjectService
        try:
            project_service = ProjectService()
            project = await project_service.get_project(
                project_id=project_id,
                owner_uid=current_user.uid
            )

            # Store project in request state
            request.state.current_project = project
            logger.debug(
                f"Project loaded: {project_id} "
                f"for user: {current_user.uid}"
            )

        except ProjectNotFoundError as e:
            logger.warning(f"Project not found: {project_id}")
            return _build_error_response(
                status_code=404,
                code=e.code,
                message=e.message
            )

        except ProjectAuthorizationError as e:
            logger.warning(
                f"Access denied: user {current_user.uid} "
                f"cannot access project {project_id}"
            )
            return _build_error_response(
                status_code=403,
                code=e.code,
                message=e.message
            )

        except ProjectServiceError as e:
            logger.error(f"Project service error: {e.code} - {e.message}")
            return _build_error_response(
                status_code=500,
                code=e.code,
                message=e.message
            )

        except RuntimeError as e:
            logger.error(f"ProjectService unavailable: {e}")
            return _build_error_response(
                status_code=503,
                code="SERVICE_UNAVAILABLE",
                message="Project service is not available."
            )

        except Exception as e:
            logger.error(f"Unexpected project middleware error: {e}")
            return _build_error_response(
                status_code=500,
                code="INTERNAL_ERROR",
                message="An unexpected error occurred while loading the project."
            )

        return await call_next(request)
