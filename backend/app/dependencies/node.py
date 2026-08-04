"""Node dependencies for FastAPI endpoints.

Provides dependency functions that extract the current node
from request.state.current_node (populated by NodeMiddleware).

This module does NOT:
- Access Firestore directly
- Use NodeRepository
- Create NodeService instances
- Perform node loading or authorization checks

It only reads request.state.current_node and provides
type-safe access for endpoint handlers.

Usage:
    from app.dependencies.node import get_current_node, get_optional_node

    @router.get("/api/nodes/{node_id}")
    async def get_node(node: NodeInDB = Depends(get_current_node)):
        return {"id": node.id, "name": node.name}

    @router.get("/api/nodes/{node_id}/optional")
    async def maybe_node(node: NodeInDB | None = Depends(get_optional_node)):
        if node:
            return {"id": node.id}
        return {"message": "No node context"}
"""

import logging
from typing import Annotated

from fastapi import Depends, HTTPException, Request, status

from app.models.node import NodeInDB

logger = logging.getLogger(__name__)


async def get_current_node(request: Request) -> NodeInDB:
    """FastAPI dependency to get the current node from request context.

    Reads request.state.current_node set by NodeMiddleware.
    Raises HTTP 404 if no node is present in the context.

    The node is already validated for access by the middleware,
    so no additional authorization checks are needed here.

    Args:
        request: FastAPI Request object.

    Returns:
        NodeInDB: The current node.

    Raises:
        HTTPException: 404 if node is not in request context.
    """
    node: NodeInDB | None = getattr(request.state, "current_node", None)

    if node is None:
        logger.warning("get_current_node called but no node in request.state")
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={
                "success": False,
                "error": {
                    "code": "NODE_NOT_FOUND",
                    "message": "Node not found."
                }
            }
        )

    return node


async def get_optional_node(request: Request) -> NodeInDB | None:
    """FastAPI dependency to optionally get the current node.

    Reads request.state.current_node set by NodeMiddleware.
    Returns None if no node is present (no error raised).

    Useful for endpoints that can operate with or without a
    node context.

    Args:
        request: FastAPI Request object.

    Returns:
        NodeInDB | None: The current node or None.
    """
    node: NodeInDB | None = getattr(request.state, "current_node", None)

    if node is None:
        logger.debug("get_optional_node: no node in request.state, returning None")

    return node


# Type aliases for concise dependency injection in endpoint signatures
CurrentNode = Annotated[NodeInDB, Depends(get_current_node)]
OptionalNode = Annotated[NodeInDB | None, Depends(get_optional_node)]
