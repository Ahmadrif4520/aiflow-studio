"""Node context middleware for AIFlow Studio.

Provides Starlette middleware that extracts node_id from the
request path, loads the node via NodeService, validates
access, and stores the node in request.state.current_node.

Routes without a node_id in the path are skipped.

Responsibilities:
- Read node_id from request path
- Get current user from request.state.current_user (set by AuthMiddleware)
- Call NodeService to load and validate node
- Store node in request.state.current_node
- Return HTTP 404 if node not found
- Return HTTP 403 if user does not have access
"""

import logging
import re
from typing import Callable

from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import JSONResponse

from app.models.node import NodeInDB
from app.services.node_service import (
    NodeAuthorizationError,
    NodeNotFoundError,
    NodeService,
    NodeServiceError,
)

logger = logging.getLogger(__name__)

# Regex pattern to extract node_id from URL paths like:
# /api/nodes/{node_id}
# /api/nodes/{node_id}/execute
# /api/workflows/{workflow_id}/nodes/{node_id}
# /api/workflows/{workflow_id}/nodes/{node_id}/execute
_NODE_ID_PATTERN = re.compile(r"/nodes/([^/]+)")


def _extract_node_id(path: str) -> str | None:
    """Extract node_id from request path.

    Matches paths like:
        /api/nodes/{node_id}
        /api/nodes/{node_id}/execute
        /api/workflows/{workflow_id}/nodes/{node_id}
        /api/workflows/{workflow_id}/nodes/{node_id}/execute

    Args:
        path: Request URL path.

    Returns:
        str | None: Extracted node_id or None if not found.
    """
    match = _NODE_ID_PATTERN.search(path)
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


class NodeMiddleware(BaseHTTPMiddleware):
    """Starlette middleware for node context loading.

    Intercepts requests that contain a node_id in the path,
    loads the node from Firestore via NodeService, validates
    that the current user has access, and stores the node
    in request.state.current_node.

    If the route does not contain a node_id, the middleware
    is skipped entirely.

    Attributes:
        app: The ASGI application.
    """

    async def dispatch(self, request: Request, call_next: Callable) -> JSONResponse:
        """Process an incoming request through the node middleware.

        Args:
            request: The incoming Starlette request.
            call_next: The next middleware or route handler.

        Returns:
            JSONResponse: The response from downstream or an error.
        """
        # Default: no node loaded
        request.state.current_node = None

        # Extract node_id from path
        node_id = _extract_node_id(request.url.path)

        # Skip if no node_id in path
        if node_id is None:
            return await call_next(request)

        # Get current user from auth middleware
        current_user = getattr(request.state, "current_user", None)

        # If no user, skip (auth middleware handles 401)
        if current_user is None:
            logger.debug(
                f"Node middleware: no authenticated user, "
                f"skipping node load for {node_id}"
            )
            return await call_next(request)

        # Load node via NodeService
        try:
            node_service = NodeService()
            node = await node_service.get_node(
                node_id=node_id,
                owner_uid=current_user.uid
            )

            # Store node in request state
            request.state.current_node = node
            logger.debug(
                f"Node loaded: {node_id} "
                f"for user: {current_user.uid}"
            )

        except NodeNotFoundError as e:
            logger.warning(f"Node not found: {node_id}")
            return _build_error_response(
                status_code=404,
                code=e.code,
                message=e.message
            )

        except NodeAuthorizationError as e:
            logger.warning(
                f"Access denied: user {current_user.uid} "
                f"cannot access node {node_id}"
            )
            return _build_error_response(
                status_code=403,
                code=e.code,
                message=e.message
            )

        except NodeServiceError as e:
            logger.error(f"Node service error: {e.code} - {e.message}")
            return _build_error_response(
                status_code=500,
                code=e.code,
                message=e.message
            )

        except RuntimeError as e:
            logger.error(f"NodeService unavailable: {e}")
            return _build_error_response(
                status_code=503,
                code="SERVICE_UNAVAILABLE",
                message="Node service is not available."
            )

        except Exception as e:
            logger.error(f"Unexpected node middleware error: {e}")
            return _build_error_response(
                status_code=500,
                code="INTERNAL_ERROR",
                message="An unexpected error occurred while loading the node."
            )

        return await call_next(request)
