"""Workflow context middleware for AIFlow Studio.

Provides Starlette middleware that extracts workflow_id from the
request path, loads the workflow via WorkflowService, validates
access, and stores the workflow in request.state.current_workflow.

Routes without a workflow_id in the path are skipped.

Responsibilities:
- Read workflow_id from request path
- Get current user from request.state.current_user (set by AuthMiddleware)
- Call WorkflowService to load and validate workflow
- Store workflow in request.state.current_workflow
- Return HTTP 404 if workflow not found
- Return HTTP 403 if user does not have access
"""

import logging
import re
from typing import Callable

from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import JSONResponse

from app.models.workflow import WorkflowInDB
from app.services.workflow_service import (
    WorkflowAuthorizationError,
    WorkflowNotFoundError,
    WorkflowService,
    WorkflowServiceError,
)

logger = logging.getLogger(__name__)

# Regex pattern to extract workflow_id from URL paths like:
# /api/workflows/{workflow_id}
# /api/workflows/{workflow_id}/nodes
# /api/projects/{project_id}/workflows/{workflow_id}
# /api/projects/{project_id}/workflows/{workflow_id}/nodes
_WORKFLOW_ID_PATTERN = re.compile(r"/workflows/([^/]+)")


def _extract_workflow_id(path: str) -> str | None:
    """Extract workflow_id from request path.

    Matches paths like:
        /api/workflows/{workflow_id}
        /api/workflows/{workflow_id}/anything
        /api/projects/{project_id}/workflows/{workflow_id}
        /api/projects/{project_id}/workflows/{workflow_id}/anything

    Args:
        path: Request URL path.

    Returns:
        str | None: Extracted workflow_id or None if not found.
    """
    match = _WORKFLOW_ID_PATTERN.search(path)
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


class WorkflowMiddleware(BaseHTTPMiddleware):
    """Starlette middleware for workflow context loading.

    Intercepts requests that contain a workflow_id in the path,
    loads the workflow from Firestore via WorkflowService, validates
    that the current user has access, and stores the workflow
    in request.state.current_workflow.

    If the route does not contain a workflow_id, the middleware
    is skipped entirely.

    Attributes:
        app: The ASGI application.
    """

    async def dispatch(self, request: Request, call_next: Callable) -> JSONResponse:
        """Process an incoming request through the workflow middleware.

        Args:
            request: The incoming Starlette request.
            call_next: The next middleware or route handler.

        Returns:
            JSONResponse: The response from downstream or an error.
        """
        # Default: no workflow loaded
        request.state.current_workflow = None

        # Extract workflow_id from path
        workflow_id = _extract_workflow_id(request.url.path)

        # Skip if no workflow_id in path
        if workflow_id is None:
            return await call_next(request)

        # Get current user from auth middleware
        current_user = getattr(request.state, "current_user", None)

        # If no user, skip (auth middleware handles 401)
        if current_user is None:
            logger.debug(
                f"Workflow middleware: no authenticated user, "
                f"skipping workflow load for {workflow_id}"
            )
            return await call_next(request)

        # Load workflow via WorkflowService
        try:
            workflow_service = WorkflowService()
            workflow = await workflow_service.get_workflow(
                workflow_id=workflow_id,
                owner_uid=current_user.uid
            )

            # Store workflow in request state
            request.state.current_workflow = workflow
            logger.debug(
                f"Workflow loaded: {workflow_id} "
                f"for user: {current_user.uid}"
            )

        except WorkflowNotFoundError as e:
            logger.warning(f"Workflow not found: {workflow_id}")
            return _build_error_response(
                status_code=404,
                code=e.code,
                message=e.message
            )

        except WorkflowAuthorizationError as e:
            logger.warning(
                f"Access denied: user {current_user.uid} "
                f"cannot access workflow {workflow_id}"
            )
            return _build_error_response(
                status_code=403,
                code=e.code,
                message=e.message
            )

        except WorkflowServiceError as e:
            logger.error(f"Workflow service error: {e.code} - {e.message}")
            return _build_error_response(
                status_code=500,
                code=e.code,
                message=e.message
            )

        except RuntimeError as e:
            logger.error(f"WorkflowService unavailable: {e}")
            return _build_error_response(
                status_code=503,
                code="SERVICE_UNAVAILABLE",
                message="Workflow service is not available."
            )

        except Exception as e:
            logger.error(f"Unexpected workflow middleware error: {e}")
            return _build_error_response(
                status_code=500,
                code="INTERNAL_ERROR",
                message="An unexpected error occurred while loading the workflow."
            )

        return await call_next(request)
