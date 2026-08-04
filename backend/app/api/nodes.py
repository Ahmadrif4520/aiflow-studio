"""Node API endpoints for AIFlow Studio.

Provides REST API for node management:
- GET    /api/workflows/{workflow_id}/nodes  - List nodes in workflow
- POST   /api/workflows/{workflow_id}/nodes  - Create node in workflow
- GET    /api/nodes/{node_id}                - Get node details
- PATCH  /api/nodes/{node_id}                - Update node
- DELETE /api/nodes/{node_id}                - Delete node

All endpoints follow the Blueprint response format:
    Success: {"success": true, "data": {}, "message": "OK"}
    Error:   {"success": false, "error": {"code": "", "message": ""}}
"""

import logging

from fastapi import APIRouter, HTTPException, Query, status

from app.dependencies.auth import CurrentUser
from app.dependencies.node import CurrentNode
from app.dependencies.workflow import CurrentWorkflow
from app.models.node import NodeCreate, NodeInDB, NodeUpdate
from app.services.node_service import (
    NodeAuthorizationError,
    NodeNotFoundError,
    NodeService,
    NodeServiceError,
    NodeValidationError,
)

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api", tags=["Nodes"])


def _node_to_response(node: NodeInDB) -> dict:
    """Convert NodeInDB to API response data.

    Args:
        node: Node model from database.

    Returns:
        dict: Node data formatted for API response.
    """
    return {
        "id": node.id,
        "workflow_id": node.workflow_id,
        "name": node.name,
        "description": node.description,
        "node_type": node.type.value,
        "status": node.status.value,
        "position_x": node.position_x,
        "position_y": node.position_y,
        "created_at": node.created_at.isoformat() if node.created_at else None,
        "updated_at": node.updated_at.isoformat() if node.updated_at else None,
    }


# ──────────────────────────────────────────────────────────────
# Workflow-scoped endpoints: /api/workflows/{workflow_id}/nodes
# ──────────────────────────────────────────────────────────────


@router.get("/workflows/{workflow_id}/nodes")
async def list_nodes(
    current_user: CurrentUser,
    current_workflow: CurrentWorkflow,
    limit: int = Query(default=50, ge=1, le=100, description="Max results"),
    offset: int = Query(default=0, ge=0, description="Pagination offset"),
) -> dict:
    """List all nodes in a workflow.

    Args:
        current_user: Authenticated user from dependency injection.
        current_workflow: Workflow from dependency injection (already validated).
        limit: Maximum number of nodes to return (1-100).
        offset: Number of nodes to skip for pagination.

    Returns:
        dict: Success response with list of nodes.

    Raises:
        HTTPException: 500 if listing fails.
    """
    try:
        node_service = NodeService()
        nodes = await node_service.list_nodes(
            workflow_id=current_workflow.id,
            owner_uid=current_user.uid,
            limit=limit,
            offset=offset
        )

        logger.info(
            f"Listed {len(nodes)} nodes "
            f"for workflow: {current_workflow.id}"
        )

        return {
            "success": True,
            "data": [_node_to_response(n) for n in nodes],
            "message": "OK"
        }

    except NodeServiceError as e:
        logger.error(f"Failed to list nodes: {e.code}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail={
                "success": False,
                "error": {
                    "code": e.code,
                    "message": e.message
                }
            }
        )

    except Exception as e:
        logger.error(f"Unexpected error listing nodes: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail={
                "success": False,
                "error": {
                    "code": "INTERNAL_ERROR",
                    "message": "Failed to list nodes."
                }
            }
        )


@router.post(
    "/workflows/{workflow_id}/nodes",
    status_code=status.HTTP_201_CREATED
)
async def create_node(
    current_user: CurrentUser,
    current_workflow: CurrentWorkflow,
    node_data: NodeCreate,
) -> dict:
    """Create a new node in a workflow.

    The workflow_id is taken from the URL path.

    Args:
        current_user: Authenticated user from dependency injection.
        current_workflow: Workflow from dependency injection (already validated).
        node_data: Node creation data from request body.

    Returns:
        dict: Success response with the created node.

    Raises:
        HTTPException: 400 if validation fails.
        HTTPException: 500 if creation fails.
    """
    try:
        node_service = NodeService()
        node = await node_service.create_node(
            workflow_id=current_workflow.id,
            owner_uid=current_user.uid,
            node_data=node_data
        )

        logger.info(
            f"Node created: {node.id} "
            f"in workflow: {current_workflow.id} "
            f"by user: {current_user.uid}"
        )

        return {
            "success": True,
            "data": _node_to_response(node),
            "message": "Node created successfully."
        }

    except NodeValidationError as e:
        logger.warning(f"Node validation failed: {e.code}")
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail={
                "success": False,
                "error": {
                    "code": e.code,
                    "message": e.message
                }
            }
        )

    except NodeServiceError as e:
        logger.error(f"Failed to create node: {e.code}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail={
                "success": False,
                "error": {
                    "code": e.code,
                    "message": e.message
                }
            }
        )

    except Exception as e:
        logger.error(f"Unexpected error creating node: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail={
                "success": False,
                "error": {
                    "code": "INTERNAL_ERROR",
                    "message": "Failed to create node."
                }
            }
        )


# ──────────────────────────────────────────────────────────────
# Node-scoped endpoints: /api/nodes/{node_id}
# ──────────────────────────────────────────────────────────────


@router.get("/nodes/{node_id}")
async def get_node(
    current_node: CurrentNode,
) -> dict:
    """Get node details.

    The node is already loaded and access validated
    by NodeMiddleware via CurrentNode dependency.

    Args:
        current_node: Node from dependency injection (already validated).

    Returns:
        dict: Success response with node details.
    """
    logger.debug(f"Node details requested: {current_node.id}")

    return {
        "success": True,
        "data": _node_to_response(current_node),
        "message": "OK"
    }


@router.patch("/nodes/{node_id}")
async def update_node(
    current_user: CurrentUser,
    current_node: CurrentNode,
    update_data: NodeUpdate,
) -> dict:
    """Update a node.

    Only provided fields will be updated (partial update).
    Access is validated by both middleware and service.

    Args:
        current_user: Authenticated user from dependency injection.
        current_node: Node from dependency injection (already validated).
        update_data: Fields to update from request body.

    Returns:
        dict: Success response with the updated node.

    Raises:
        HTTPException: 400 if validation fails.
        HTTPException: 500 if update fails.
    """
    try:
        node_service = NodeService()
        updated_node = await node_service.update_node(
            node_id=current_node.id,
            owner_uid=current_user.uid,
            update_data=update_data
        )

        logger.info(
            f"Node updated: {current_node.id} "
            f"by user: {current_user.uid}"
        )

        return {
            "success": True,
            "data": _node_to_response(updated_node),
            "message": "Node updated successfully."
        }

    except NodeValidationError as e:
        logger.warning(f"Node update validation failed: {e.code}")
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail={
                "success": False,
                "error": {
                    "code": e.code,
                    "message": e.message
                }
            }
        )

    except NodeServiceError as e:
        logger.error(f"Failed to update node: {e.code}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail={
                "success": False,
                "error": {
                    "code": e.code,
                    "message": e.message
                }
            }
        )

    except Exception as e:
        logger.error(f"Unexpected error updating node: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail={
                "success": False,
                "error": {
                    "code": "INTERNAL_ERROR",
                    "message": "Failed to update node."
                }
            }
        )


@router.delete("/nodes/{node_id}")
async def delete_node(
    current_user: CurrentUser,
    current_node: CurrentNode,
) -> dict:
    """Delete a node.

    Access is validated by both middleware and service.

    Args:
        current_user: Authenticated user from dependency injection.
        current_node: Node from dependency injection (already validated).

    Returns:
        dict: Success response confirming deletion.

    Raises:
        HTTPException: 500 if deletion fails.
    """
    try:
        node_service = NodeService()
        await node_service.delete_node(
            node_id=current_node.id,
            owner_uid=current_user.uid
        )

        logger.info(
            f"Node deleted: {current_node.id} "
            f"by user: {current_user.uid}"
        )

        return {
            "success": True,
            "data": {
                "id": current_node.id,
                "deleted": True
            },
            "message": "Node deleted successfully."
        }

    except NodeServiceError as e:
        logger.error(f"Failed to delete node: {e.code}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail={
                "success": False,
                "error": {
                    "code": e.code,
                    "message": e.message
                }
            }
        )

    except Exception as e:
        logger.error(f"Unexpected error deleting node: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail={
                "success": False,
                "error": {
                    "code": "INTERNAL_ERROR",
                    "message": "Failed to delete node."
                }
            }
        )
