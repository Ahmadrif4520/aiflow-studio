"""Workflow dependencies for FastAPI endpoints.

Provides dependency functions that extract the current workflow
from request.state.current_workflow (populated by WorkflowMiddleware).

This module does NOT:
- Access Firestore directly
- Use WorkflowRepository
- Create WorkflowService instances
- Perform workflow loading or authorization checks

It only reads request.state.current_workflow and provides
type-safe access for endpoint handlers.

Usage:
    from app.dependencies.workflow import get_current_workflow, get_optional_workflow

    @router.get("/api/workflows/{workflow_id}")
    async def get_workflow(workflow: WorkflowInDB = Depends(get_current_workflow)):
        return {"id": workflow.id, "name": workflow.name}

    @router.get("/api/workflows/{workflow_id}/optional")
    async def maybe_workflow(workflow: WorkflowInDB | None = Depends(get_optional_workflow)):
        if workflow:
            return {"id": workflow.id}
        return {"message": "No workflow context"}
"""

import logging
from typing import Annotated

from fastapi import Depends, HTTPException, Request, status

from app.models.workflow import WorkflowInDB

logger = logging.getLogger(__name__)


async def get_current_workflow(request: Request) -> WorkflowInDB:
    """FastAPI dependency to get the current workflow from request context.

    Reads request.state.current_workflow set by WorkflowMiddleware.
    Raises HTTP 404 if no workflow is present in the context.

    The workflow is already validated for access by the middleware,
    so no additional authorization checks are needed here.

    Args:
        request: FastAPI Request object.

    Returns:
        WorkflowInDB: The current workflow.

    Raises:
        HTTPException: 404 if workflow is not in request context.
    """
    workflow: WorkflowInDB | None = getattr(request.state, "current_workflow", None)

    if workflow is None:
        logger.warning("get_current_workflow called but no workflow in request.state")
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={
                "success": False,
                "error": {
                    "code": "WORKFLOW_NOT_FOUND",
                    "message": "Workflow not found."
                }
            }
        )

    return workflow


async def get_optional_workflow(request: Request) -> WorkflowInDB | None:
    """FastAPI dependency to optionally get the current workflow.

    Reads request.state.current_workflow set by WorkflowMiddleware.
    Returns None if no workflow is present (no error raised).

    Useful for endpoints that can operate with or without a
    workflow context (e.g., listing all workflows vs. workflow-scoped).

    Args:
        request: FastAPI Request object.

    Returns:
        WorkflowInDB | None: The current workflow or None.
    """
    workflow: WorkflowInDB | None = getattr(request.state, "current_workflow", None)

    if workflow is None:
        logger.debug("get_optional_workflow: no workflow in request.state, returning None")

    return workflow


# Type aliases for concise dependency injection in endpoint signatures
CurrentWorkflow = Annotated[WorkflowInDB, Depends(get_current_workflow)]
OptionalWorkflow = Annotated[WorkflowInDB | None, Depends(get_optional_workflow)]
