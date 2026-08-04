"""Edge API endpoints for AIFlow Studio.

Provides REST API for edge management:
- GET    /api/workflows/{workflow_id}/edges  - List edges in workflow
- POST   /api/workflows/{workflow_id}/edges  - Create edge in workflow
- GET    /api/edges/{edge_id}                - Get edge details
- PATCH  /api/edges/{edge_id}                - Update edge
- DELETE /api/edges/{edge_id}                - Delete edge

All endpoints follow the Blueprint response format:
    Success: {"success": true, "data": {}, "message": "OK"}
    Error:   {"success": false, "error": {"code": "", "message": ""}}
"""

import logging

from fastapi import APIRouter, HTTPException, Query, status

from app.dependencies.auth import CurrentUser
from app.dependencies.edge import CurrentEdge
from app.dependencies.workflow import CurrentWorkflow
from app.models.edge import EdgeCreate, EdgeInDB, EdgeUpdate
from app.services.edge_service import (
    EdgeAuthorizationError,
    EdgeNotFoundError,
    EdgeService,
    EdgeServiceError,
    EdgeValidationError,
)

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api", tags=["Edges"])


def _edge_to_response(edge: EdgeInDB) -> dict:
    """Convert EdgeInDB to API response data.

    Args:
        edge: Edge model from database.

    Returns:
        dict: Edge data formatted for API response.
    """
    return {
        "id": edge.id,
        "workflow_id": edge.workflow_id,
        "source_node_id": edge.source_node_id,
        "target_node_id": edge.target_node_id,
        "label": edge.label,
        "created_at": edge.created_at.isoformat() if edge.created_at else None,
        "updated_at": edge.updated_at.isoformat() if edge.updated_at else None,
    }


# ──────────────────────────────────────────────────────────────
# Workflow-scoped endpoints: /api/workflows/{workflow_id}/edges
# ──────────────────────────────────────────────────────────────


@router.get("/workflows/{workflow_id}/edges")
async def list_edges(
    current_user: CurrentUser,
    current_workflow: CurrentWorkflow,
    limit: int = Query(default=50, ge=1, le=100, description="Max results"),
    offset: int = Query(default=0, ge=0, description="Pagination offset"),
) -> dict:
    """List all edges in a workflow.

    Args:
        current_user: Authenticated user from dependency injection.
        current_workflow: Workflow from dependency injection (already validated).
        limit: Maximum number of edges to return (1-100).
        offset: Number of edges to skip for pagination.

    Returns:
        dict: Success response with list of edges.

    Raises:
        HTTPException: 500 if listing fails.
    """
    try:
        edge_service = EdgeService()
        edges = await edge_service.list_edges(
            workflow_id=current_workflow.id,
            owner_uid=current_user.uid,
            limit=limit,
            offset=offset
        )

        logger.info(
            f"Listed {len(edges)} edges "
            f"for workflow: {current_workflow.id}"
        )

        return {
            "success": True,
            "data": [_edge_to_response(e) for e in edges],
            "message": "OK"
        }

    except EdgeServiceError as e:
        logger.error(f"Failed to list edges: {e.code}")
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
        logger.error(f"Unexpected error listing edges: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail={
                "success": False,
                "error": {
                    "code": "INTERNAL_ERROR",
                    "message": "Failed to list edges."
                }
            }
        )


@router.post(
    "/workflows/{workflow_id}/edges",
    status_code=status.HTTP_201_CREATED
)
async def create_edge(
    current_user: CurrentUser,
    current_workflow: CurrentWorkflow,
    edge_data: EdgeCreate,
) -> dict:
    """Create a new edge in a workflow.

    The workflow_id is taken from the URL path.

    Args:
        current_user: Authenticated user from dependency injection.
        current_workflow: Workflow from dependency injection (already validated).
        edge_data: Edge creation data from request body.

    Returns:
        dict: Success response with the created edge.

    Raises:
        HTTPException: 400 if validation fails.
        HTTPException: 500 if creation fails.
    """
    try:
        edge_service = EdgeService()
        edge = await edge_service.create_edge(
            workflow_id=current_workflow.id,
            owner_uid=current_user.uid,
            edge_data=edge_data
        )

        logger.info(
            f"Edge created: {edge.id} "
            f"in workflow: {current_workflow.id} "
            f"by user: {current_user.uid}"
        )

        return {
            "success": True,
            "data": _edge_to_response(edge),
            "message": "Edge created successfully."
        }

    except EdgeValidationError as e:
        logger.warning(f"Edge validation failed: {e.code}")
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

    except EdgeServiceError as e:
        logger.error(f"Failed to create edge: {e.code}")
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
        logger.error(f"Unexpected error creating edge: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail={
                "success": False,
                "error": {
                    "code": "INTERNAL_ERROR",
                    "message": "Failed to create edge."
                }
            }
        )


# ──────────────────────────────────────────────────────────────
# Edge-scoped endpoints: /api/edges/{edge_id}
# ──────────────────────────────────────────────────────────────


@router.get("/edges/{edge_id}")
async def get_edge(
    current_edge: CurrentEdge,
) -> dict:
    """Get edge details.

    The edge is already loaded and access validated
    by EdgeMiddleware via CurrentEdge dependency.

    Args:
        current_edge: Edge from dependency injection (already validated).

    Returns:
        dict: Success response with edge details.
    """
    logger.debug(f"Edge details requested: {current_edge.id}")

    return {
        "success": True,
        "data": _edge_to_response(current_edge),
        "message": "OK"
    }


@router.patch("/edges/{edge_id}")
async def update_edge(
    current_user: CurrentUser,
    current_edge: CurrentEdge,
    update_data: EdgeUpdate,
) -> dict:
    """Update an edge.

    Only provided fields will be updated (partial update).
    Access is validated by both middleware and service.

    Args:
        current_user: Authenticated user from dependency injection.
        current_edge: Edge from dependency injection (already validated).
        update_data: Fields to update from request body.

    Returns:
        dict: Success response with the updated edge.

    Raises:
        HTTPException: 400 if validation fails.
        HTTPException: 500 if update fails.
    """
    try:
        edge_service = EdgeService()
        updated_edge = await edge_service.update_edge(
            edge_id=current_edge.id,
            owner_uid=current_user.uid,
            update_data=update_data
        )

        logger.info(
            f"Edge updated: {current_edge.id} "
            f"by user: {current_user.uid}"
        )

        return {
            "success": True,
            "data": _edge_to_response(updated_edge),
            "message": "Edge updated successfully."
        }

    except EdgeValidationError as e:
        logger.warning(f"Edge update validation failed: {e.code}")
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

    except EdgeServiceError as e:
        logger.error(f"Failed to update edge: {e.code}")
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
        logger.error(f"Unexpected error updating edge: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail={
                "success": False,
                "error": {
                    "code": "INTERNAL_ERROR",
                    "message": "Failed to update edge."
                }
            }
        )


@router.delete("/edges/{edge_id}")
async def delete_edge(
    current_user: CurrentUser,
    current_edge: CurrentEdge,
) -> dict:
    """Delete an edge.

    Access is validated by both middleware and service.

    Args:
        current_user: Authenticated user from dependency injection.
        current_edge: Edge from dependency injection (already validated).

    Returns:
        dict: Success response confirming deletion.

    Raises:
        HTTPException: 500 if deletion fails.
    """
    try:
        edge_service = EdgeService()
        await edge_service.delete_edge(
            edge_id=current_edge.id,
            owner_uid=current_user.uid
        )

        logger.info(
            f"Edge deleted: {current_edge.id} "
            f"by user: {current_user.uid}"
        )

        return {
            "success": True,
            "data": {
                "id": current_edge.id,
                "deleted": True
            },
            "message": "Edge deleted successfully."
        }

    except EdgeServiceError as e:
        logger.error(f"Failed to delete edge: {e.code}")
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
        logger.error(f"Unexpected error deleting edge: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail={
                "success": False,
                "error": {
                    "code": "INTERNAL_ERROR",
                    "message": "Failed to delete edge."
                }
            }
        )
