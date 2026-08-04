"""Edge dependencies for FastAPI endpoints.

Provides dependency functions that extract the current edge
from request.state.current_edge (populated by EdgeMiddleware).

This module does NOT:
- Access Firestore directly
- Use EdgeRepository
- Create EdgeService instances
- Perform edge loading or authorization checks

It only reads request.state.current_edge and provides
type-safe access for endpoint handlers.

Usage:
    from app.dependencies.edge import get_current_edge, get_optional_edge

    @router.get("/api/edges/{edge_id}")
    async def get_edge(edge: EdgeInDB = Depends(get_current_edge)):
        return {"id": edge.id, "label": edge.label}

    @router.get("/api/edges/{edge_id}/optional")
    async def maybe_edge(edge: EdgeInDB | None = Depends(get_optional_edge)):
        if edge:
            return {"id": edge.id}
        return {"message": "No edge context"}
"""

import logging
from typing import Annotated

from fastapi import Depends, HTTPException, Request, status

from app.models.edge import EdgeInDB

logger = logging.getLogger(__name__)


async def get_current_edge(request: Request) -> EdgeInDB:
    """FastAPI dependency to get the current edge from request context.

    Reads request.state.current_edge set by EdgeMiddleware.
    Raises HTTP 404 if no edge is present in the context.

    The edge is already validated for access by the middleware,
    so no additional authorization checks are needed here.

    Args:
        request: FastAPI Request object.

    Returns:
        EdgeInDB: The current edge.

    Raises:
        HTTPException: 404 if edge is not in request context.
    """
    edge: EdgeInDB | None = getattr(request.state, "current_edge", None)

    if edge is None:
        logger.warning("get_current_edge called but no edge in request.state")
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={
                "success": False,
                "error": {
                    "code": "EDGE_NOT_FOUND",
                    "message": "Edge not found."
                }
            }
        )

    return edge


async def get_optional_edge(request: Request) -> EdgeInDB | None:
    """FastAPI dependency to optionally get the current edge.

    Reads request.state.current_edge set by EdgeMiddleware.
    Returns None if no edge is present (no error raised).

    Useful for endpoints that can operate with or without an
    edge context.

    Args:
        request: FastAPI Request object.

    Returns:
        EdgeInDB | None: The current edge or None.
    """
    edge: EdgeInDB | None = getattr(request.state, "current_edge", None)

    if edge is None:
        logger.debug("get_optional_edge: no edge in request.state, returning None")

    return edge


# Type aliases for concise dependency injection in endpoint signatures
CurrentEdge = Annotated[EdgeInDB, Depends(get_current_edge)]
OptionalEdge = Annotated[EdgeInDB | None, Depends(get_optional_edge)]
