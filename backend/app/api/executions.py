"""Execution API endpoints for AIFlow Studio.

Provides REST API for workflow execution:
- POST /api/workflows/{workflow_id}/execute  - Run workflow
- GET  /api/workflows/{workflow_id}/executions - List executions
- GET  /api/executions/{execution_id}         - Get execution details

All endpoints follow the Blueprint response format:
    Success: {"success": true, "data": {}, "message": "OK"}
    Error:   {"success": false, "error": {"code": "", "message": ""}}
"""

import logging

from fastapi import APIRouter, HTTPException, Query, status

from app.core.execution_engine import ExecutionEngineError
from app.core.execution_runner import ExecutionRunner
from app.core.node_executor import NodeExecutionError
from app.core.workflow_validator import WorkflowValidator
from app.dependencies.auth import CurrentUser
from app.dependencies.workflow import CurrentWorkflow
from app.models.execution import ExecutionInDB
from app.repositories.edge_repository import EdgeRepository
from app.repositories.node_repository import NodeRepository
from app.services.execution_service import ExecutionService, ExecutionServiceError

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api", tags=["Executions"])


def _execution_to_response(execution: ExecutionInDB) -> dict:
    """Convert ExecutionInDB to API response data.

    Args:
        execution: Execution model from database.

    Returns:
        dict: Execution data formatted for API response.
    """
    return {
        "id": execution.id,
        "workflow_id": execution.workflow_id,
        "project_id": execution.project_id,
        "status": execution.status.value,
        "started_at": execution.started_at.isoformat() if execution.started_at else None,
        "finished_at": execution.finished_at.isoformat() if execution.finished_at else None,
        "duration_ms": execution.duration_ms,
        "triggered_by": execution.triggered_by,
        "error_message": execution.error_message,
        "created_at": execution.created_at.isoformat() if execution.created_at else None,
        "updated_at": execution.updated_at.isoformat() if execution.updated_at else None,
    }


@router.post(
    "/workflows/{workflow_id}/execute",
    status_code=status.HTTP_200_OK
)
async def execute_workflow(
    current_user: CurrentUser,
    current_workflow: CurrentWorkflow,
) -> dict:
    """Execute a workflow.

    Validates the workflow structure, then runs it.

    Flow:
    1. Load workflow (from CurrentWorkflow dependency)
    2. Load all nodes
    3. Load all edges
    4. Validate workflow structure
    5. Run workflow via ExecutionRunner
    6. Return execution result

    Args:
        current_user: Authenticated user from dependency injection.
        current_workflow: Workflow from dependency injection (already validated).

    Returns:
        dict: Success response with execution result.

    Raises:
        HTTPException: 400 if workflow validation fails.
        HTTPException: 500 if execution fails.
    """
    workflow_id = current_workflow.id
    owner_uid = current_user.uid

    logger.info(f"Workflow execution requested: {workflow_id} by user: {owner_uid}")

    try:
        # Load nodes and edges for validation
        node_repository = NodeRepository()
        edge_repository = EdgeRepository()

        nodes = await node_repository.list_by_workflow(
            workflow_id=workflow_id,
            limit=500,
            offset=0
        )

        edges = await edge_repository.list_by_workflow(
            workflow_id=workflow_id,
            limit=500,
            offset=0
        )

        # Validate workflow structure
        validator = WorkflowValidator()
        validation_result = validator.validate(
            workflow=current_workflow,
            nodes=nodes,
            edges=edges
        )

        if not validation_result.valid:
            logger.warning(
                f"Workflow validation failed: {workflow_id} "
                f"({len(validation_result.errors)} error(s))"
            )
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail={
                    "success": False,
                    "error": {
                        "code": "WORKFLOW_VALIDATION_FAILED",
                        "message": "Workflow structure is invalid.",
                        "errors": validation_result.errors
                    }
                }
            )

        # Run workflow
        runner = ExecutionRunner()
        result = await runner.run(
            workflow_id=workflow_id,
            owner_uid=owner_uid
        )

        logger.info(
            f"Workflow execution completed: {workflow_id}, "
            f"execution_id={result.execution.id}, "
            f"visited_nodes={len(result.visited_nodes)}"
        )

        return {
            "success": True,
            "data": {
                "execution": _execution_to_response(result.execution),
                "visited_nodes": [
                    {
                        "id": n.id,
                        "name": n.name,
                        "type": n.type.value
                    }
                    for n in result.visited_nodes
                ],
                "last_result": result.last_result
            },
            "message": "Workflow executed successfully."
        }

    except HTTPException:
        raise
    except ExecutionServiceError as e:
        logger.error(f"Execution service error: {e.code} - {e.message}")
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
    except ExecutionEngineError as e:
        logger.error(f"Execution engine error: {e.code} - {e.message}")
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
    except NodeExecutionError as e:
        logger.error(f"Node execution error: {e.code} - {e.message}")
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
        logger.error(f"Unexpected execution error: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail={
                "success": False,
                "error": {
                    "code": "INTERNAL_ERROR",
                    "message": "An unexpected error occurred during execution."
                }
            }
        )


@router.get("/workflows/{workflow_id}/executions")
async def list_executions(
    current_user: CurrentUser,
    current_workflow: CurrentWorkflow,
    limit: int = Query(default=50, ge=1, le=100, description="Max results"),
    offset: int = Query(default=0, ge=0, description="Pagination offset"),
) -> dict:
    """List all executions for a workflow.

    Args:
        current_user: Authenticated user from dependency injection.
        current_workflow: Workflow from dependency injection (already validated).
        limit: Maximum number of executions to return (1-100).
        offset: Number of executions to skip for pagination.

    Returns:
        dict: Success response with list of executions.

    Raises:
        HTTPException: 500 if listing fails.
    """
    try:
        execution_service = ExecutionService()
        executions = await execution_service.list_executions(
            workflow_id=current_workflow.id,
            owner_uid=current_user.uid,
            limit=limit,
            offset=offset
        )

        logger.info(
            f"Listed {len(executions)} executions "
            f"for workflow: {current_workflow.id}"
        )

        return {
            "success": True,
            "data": [_execution_to_response(e) for e in executions],
            "message": "OK"
        }

    except ExecutionServiceError as e:
        logger.error(f"Failed to list executions: {e.code}")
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
        logger.error(f"Unexpected error listing executions: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail={
                "success": False,
                "error": {
                    "code": "INTERNAL_ERROR",
                    "message": "Failed to list executions."
                }
            }
        )


@router.get("/executions/{execution_id}")
async def get_execution(
    current_user: CurrentUser,
    execution_id: str,
) -> dict:
    """Get execution details.

    Args:
        current_user: Authenticated user from dependency injection.
        execution_id: Firestore document ID of the execution.

    Returns:
        dict: Success response with execution details.

    Raises:
        HTTPException: 404 if execution not found.
        HTTPException: 500 if retrieval fails.
    """
    try:
        execution_service = ExecutionService()
        execution = await execution_service.get_execution(
            execution_id=execution_id,
            owner_uid=current_user.uid
        )

        logger.debug(f"Execution details requested: {execution_id}")

        return {
            "success": True,
            "data": _execution_to_response(execution),
            "message": "OK"
        }

    except ExecutionServiceError as e:
        if e.code == "EXECUTION_NOT_FOUND":
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail={
                    "success": False,
                    "error": {
                        "code": e.code,
                        "message": e.message
                    }
                }
            )
        logger.error(f"Failed to get execution: {e.code}")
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
        logger.error(f"Unexpected error getting execution: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail={
                "success": False,
                "error": {
                    "code": "INTERNAL_ERROR",
                    "message": "Failed to get execution."
                }
            }
        )
