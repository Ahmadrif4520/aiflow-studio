"""Workflow API endpoints for AIFlow Studio.

Provides REST API for workflow management:
- GET    /api/projects/{project_id}/workflows      - List workflows in project
- POST   /api/projects/{project_id}/workflows      - Create workflow in project
- GET    /api/workflows/{workflow_id}               - Get workflow details
- PATCH  /api/workflows/{workflow_id}               - Update workflow
- DELETE /api/workflows/{workflow_id}               - Delete workflow

All endpoints follow the Blueprint response format:
    Success: {"success": true, "data": {}, "message": "OK"}
    Error:   {"success": false, "error": {"code": "", "message": ""}}
"""

import logging

from fastapi import APIRouter, HTTPException, Query, status

from app.dependencies.auth import CurrentUser
from app.dependencies.project import CurrentProject
from app.dependencies.workflow import CurrentWorkflow
from app.models.workflow import WorkflowCreate, WorkflowInDB, WorkflowUpdate
from app.services.workflow_service import (
    WorkflowAuthorizationError,
    WorkflowNotFoundError,
    WorkflowService,
    WorkflowServiceError,
    WorkflowValidationError,
)

logger = logging.getLogger(__name__)

router = APIRouter(tags=["Workflows"])


def _workflow_to_response(workflow: WorkflowInDB) -> dict:
    """Convert WorkflowInDB to API response data.

    Args:
        workflow: Workflow model from database.

    Returns:
        dict: Workflow data formatted for API response.
    """
    return {
        "id": workflow.id,
        "project_id": workflow.project_id,
        "name": workflow.name,
        "description": workflow.description,
        "status": workflow.status.value,
        "created_at": workflow.created_at.isoformat() if workflow.created_at else None,
        "updated_at": workflow.updated_at.isoformat() if workflow.updated_at else None,
    }


# ──────────────────────────────────────────────────────────────
# Project-scoped endpoints: /api/projects/{project_id}/workflows
# ──────────────────────────────────────────────────────────────


@router.get("/api/projects/{project_id}/workflows")
async def list_workflows(
    current_user: CurrentUser,
    current_project: CurrentProject,
    limit: int = Query(default=50, ge=1, le=100, description="Max results"),
    offset: int = Query(default=0, ge=0, description="Pagination offset"),
) -> dict:
    """List all workflows in a project.

    Args:
        current_user: Authenticated user from dependency injection.
        current_project: Project from dependency injection (already validated).
        limit: Maximum number of workflows to return (1-100).
        offset: Number of workflows to skip for pagination.

    Returns:
        dict: Success response with list of workflows.

    Raises:
        HTTPException: 500 if listing fails.
    """
    try:
        workflow_service = WorkflowService()
        workflows = await workflow_service.list_workflows(
            project_id=current_project.id,
            owner_uid=current_user.uid,
            limit=limit,
            offset=offset
        )

        logger.info(
            f"Listed {len(workflows)} workflows "
            f"for project: {current_project.id}"
        )

        return {
            "success": True,
            "data": [_workflow_to_response(w) for w in workflows],
            "message": "OK"
        }

    except WorkflowServiceError as e:
        logger.error(f"Failed to list workflows: {e.code}")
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
        logger.error(f"Unexpected error listing workflows: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail={
                "success": False,
                "error": {
                    "code": "INTERNAL_ERROR",
                    "message": "Failed to list workflows."
                }
            }
        )


@router.post(
    "/api/projects/{project_id}/workflows",
    status_code=status.HTTP_201_CREATED
)
async def create_workflow(
    current_user: CurrentUser,
    current_project: CurrentProject,
    workflow_data: WorkflowCreate,
) -> dict:
    """Create a new workflow in a project.

    The project_id is taken from the URL path, not the request body.

    Args:
        current_user: Authenticated user from dependency injection.
        current_project: Project from dependency injection (already validated).
        workflow_data: Workflow creation data from request body.

    Returns:
        dict: Success response with the created workflow.

    Raises:
        HTTPException: 400 if validation fails.
        HTTPException: 500 if creation fails.
    """
    try:
        workflow_service = WorkflowService()
        workflow = await workflow_service.create_workflow(
            project_id=current_project.id,
            owner_uid=current_user.uid,
            workflow_data=workflow_data
        )

        logger.info(
            f"Workflow created: {workflow.id} "
            f"in project: {current_project.id} "
            f"by user: {current_user.uid}"
        )

        return {
            "success": True,
            "data": _workflow_to_response(workflow),
            "message": "Workflow created successfully."
        }

    except WorkflowValidationError as e:
        logger.warning(f"Workflow validation failed: {e.code}")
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

    except WorkflowServiceError as e:
        logger.error(f"Failed to create workflow: {e.code}")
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
        logger.error(f"Unexpected error creating workflow: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail={
                "success": False,
                "error": {
                    "code": "INTERNAL_ERROR",
                    "message": "Failed to create workflow."
                }
            }
        )


# ──────────────────────────────────────────────────────────────
# Workflow-scoped endpoints: /api/workflows/{workflow_id}
# ──────────────────────────────────────────────────────────────


@router.get("/api/workflows/{workflow_id}")
async def get_workflow(
    current_workflow: CurrentWorkflow,
) -> dict:
    """Get workflow details.

    The workflow is already loaded and access validated
    by WorkflowMiddleware via CurrentWorkflow dependency.

    Args:
        current_workflow: Workflow from dependency injection (already validated).

    Returns:
        dict: Success response with workflow details.
    """
    logger.debug(f"Workflow details requested: {current_workflow.id}")

    return {
        "success": True,
        "data": _workflow_to_response(current_workflow),
        "message": "OK"
    }


@router.patch("/api/workflows/{workflow_id}")
async def update_workflow(
    current_user: CurrentUser,
    current_workflow: CurrentWorkflow,
    update_data: WorkflowUpdate,
) -> dict:
    """Update a workflow.

    Only provided fields will be updated (partial update).
    Access is validated by both middleware and service.

    Args:
        current_user: Authenticated user from dependency injection.
        current_workflow: Workflow from dependency injection (already validated).
        update_data: Fields to update from request body.

    Returns:
        dict: Success response with the updated workflow.

    Raises:
        HTTPException: 400 if validation fails.
        HTTPException: 500 if update fails.
    """
    try:
        workflow_service = WorkflowService()
        updated_workflow = await workflow_service.update_workflow(
            workflow_id=current_workflow.id,
            owner_uid=current_user.uid,
            update_data=update_data
        )

        logger.info(
            f"Workflow updated: {current_workflow.id} "
            f"by user: {current_user.uid}"
        )

        return {
            "success": True,
            "data": _workflow_to_response(updated_workflow),
            "message": "Workflow updated successfully."
        }

    except WorkflowValidationError as e:
        logger.warning(f"Workflow update validation failed: {e.code}")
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

    except WorkflowServiceError as e:
        logger.error(f"Failed to update workflow: {e.code}")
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
        logger.error(f"Unexpected error updating workflow: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail={
                "success": False,
                "error": {
                    "code": "INTERNAL_ERROR",
                    "message": "Failed to update workflow."
                }
            }
        )


@router.delete("/api/workflows/{workflow_id}")
async def delete_workflow(
    current_user: CurrentUser,
    current_workflow: CurrentWorkflow,
) -> dict:
    """Delete a workflow.

    Access is validated by both middleware and service.

    Args:
        current_user: Authenticated user from dependency injection.
        current_workflow: Workflow from dependency injection (already validated).

    Returns:
        dict: Success response confirming deletion.

    Raises:
        HTTPException: 500 if deletion fails.
    """
    try:
        workflow_service = WorkflowService()
        await workflow_service.delete_workflow(
            workflow_id=current_workflow.id,
            owner_uid=current_user.uid
        )

        logger.info(
            f"Workflow deleted: {current_workflow.id} "
            f"by user: {current_user.uid}"
        )

        return {
            "success": True,
            "data": {
                "id": current_workflow.id,
                "deleted": True
            },
            "message": "Workflow deleted successfully."
        }

    except WorkflowServiceError as e:
        logger.error(f"Failed to delete workflow: {e.code}")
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
        logger.error(f"Unexpected error deleting workflow: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail={
                "success": False,
                "error": {
                    "code": "INTERNAL_ERROR",
                    "message": "Failed to delete workflow."
                }
            }
        )
