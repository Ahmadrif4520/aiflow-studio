"""Execution service for AIFlow Studio.

Provides business logic for execution management operations.
All database access is through repositories — no direct Firestore access.

Business Rules:
- All CRUD operations use ExecutionRepository.
- Workflow existence is validated before any execution operation.
- Project ownership is validated before any execution operation.
- Execution lifecycle is managed (start, complete, fail, cancel).
- Duration is automatically calculated when execution finishes.
"""

import logging
from datetime import datetime
from typing import List

from app.models.execution import (
    ExecutionCreate,
    ExecutionInDB,
    ExecutionStatus,
    ExecutionUpdate,
)
from app.repositories.execution_repository import ExecutionRepository
from app.repositories.project_repository import ProjectRepository
from app.repositories.workflow_repository import WorkflowRepository

logger = logging.getLogger(__name__)


class ExecutionServiceError(Exception):
    """Base exception for ExecutionService errors."""

    def __init__(self, code: str, message: str) -> None:
        """Initialize ExecutionServiceError.

        Args:
            code: Error code for API response.
            message: Human-readable error message.
        """
        self.code = code
        self.message = message
        super().__init__(message)


class ExecutionNotFoundError(ExecutionServiceError):
    """Raised when an execution is not found."""

    pass


class ExecutionAuthorizationError(ExecutionServiceError):
    """Raised when a user is not authorized to access an execution."""

    pass


class ExecutionValidationError(ExecutionServiceError):
    """Raised when execution data fails validation."""

    pass


class ExecutionService:
    """Business logic service for execution management.

    Orchestrates execution operations including creation, lifecycle
    management (start, complete, fail, cancel), and retrieval with
    workflow and project ownership validation.

    Validation chain:
        Execution -> Workflow -> Project -> Owner (user)

    Attributes:
        _execution_repository: Repository for execution data operations.
        _workflow_repository: Repository for workflow validation.
        _project_repository: Repository for project ownership validation.
    """

    def __init__(self) -> None:
        """Initialize ExecutionService.

        Raises:
            RuntimeError: If Firebase is not initialized.
        """
        self._execution_repository = ExecutionRepository()
        self._workflow_repository = WorkflowRepository()
        self._project_repository = ProjectRepository()

    async def _validate_workflow_ownership(
        self, workflow_id: str, owner_uid: str
    ) -> None:
        """Validate that a workflow exists and its parent project is owned by the user.

        Validation chain: workflow -> project -> owner

        Args:
            workflow_id: Firestore document ID of the workflow.
            owner_uid: Firebase UID of the requesting user.

        Raises:
            ExecutionServiceError: If workflow does not exist.
            ExecutionAuthorizationError: If user does not own the parent project.
        """
        workflow = await self._workflow_repository.get_by_id(workflow_id)

        if workflow is None:
            logger.warning(f"Workflow not found: {workflow_id}")
            raise ExecutionServiceError(
                code="WORKFLOW_NOT_FOUND",
                message="Parent workflow not found."
            )

        project = await self._project_repository.get_by_id(workflow.project_id)

        if project is None:
            logger.warning(f"Project not found: {workflow.project_id}")
            raise ExecutionServiceError(
                code="PROJECT_NOT_FOUND",
                message="Parent project not found."
            )

        if project.owner_uid != owner_uid:
            logger.warning(
                f"Authorization denied: user {owner_uid} "
                f"does not own project {project.id}"
            )
            raise ExecutionAuthorizationError(
                code="PROJECT_ACCESS_DENIED",
                message="You do not have access to this project."
            )

    async def _validate_execution_ownership(
        self, execution_id: str, owner_uid: str
    ) -> ExecutionInDB:
        """Validate that an execution exists and user owns the parent project.

        Args:
            execution_id: Firestore document ID of the execution.
            owner_uid: Firebase UID of the requesting user.

        Returns:
            ExecutionInDB: The validated execution.

        Raises:
            ExecutionNotFoundError: If execution does not exist.
            ExecutionAuthorizationError: If user does not own the parent project.
        """
        execution = await self._execution_repository.get_by_id(execution_id)

        if execution is None:
            logger.warning(f"Execution not found: {execution_id}")
            raise ExecutionNotFoundError(
                code="EXECUTION_NOT_FOUND",
                message="Execution not found."
            )

        await self._validate_workflow_ownership(
            execution.workflow_id, owner_uid
        )

        return execution

    @staticmethod
    def _calculate_duration_ms(started_at: datetime, finished_at: datetime) -> int:
        """Calculate duration in milliseconds between two timestamps.

        Args:
            started_at: Start timestamp.
            finished_at: Finish timestamp.

        Returns:
            int: Duration in milliseconds.
        """
        delta = finished_at - started_at
        return int(delta.total_seconds() * 1000)

    async def start_execution(
        self,
        workflow_id: str,
        owner_uid: str,
        execution_data: ExecutionCreate
    ) -> ExecutionInDB:
        """Start a new execution for a workflow.

        Creates an execution record with status RUNNING and sets started_at.

        Args:
            workflow_id: Firestore document ID of the workflow.
            owner_uid: Firebase UID of the project owner (from auth).
            execution_data: Execution creation data.

        Returns:
            ExecutionInDB: The started execution.

        Raises:
            ExecutionAuthorizationError: If user does not own the project.
            ExecutionValidationError: If execution data is invalid.
            ExecutionServiceError: If creation fails.
        """
        try:
            # Validate workflow ownership chain
            await self._validate_workflow_ownership(workflow_id, owner_uid)

            now = datetime.utcnow()

            # Build execution data with running status
            validated_data = ExecutionCreate(
                workflow_id=workflow_id,
                project_id=execution_data.project_id,
                status=ExecutionStatus.RUNNING,
                started_at=now,
                finished_at=None,
                duration_ms=None,
                triggered_by=owner_uid,
                error_message=None
            )

            execution = await self._execution_repository.create(validated_data)
            logger.info(
                f"Execution started: {execution.id} "
                f"for workflow: {workflow_id} by user: {owner_uid}"
            )
            return execution

        except (ExecutionAuthorizationError, ExecutionServiceError):
            raise
        except ValueError as e:
            logger.warning(f"Execution validation failed: {e}")
            raise ExecutionValidationError(
                code="EXECUTION_VALIDATION_ERROR",
                message=str(e)
            )
        except Exception as e:
            logger.error(f"Failed to start execution: {e}")
            raise ExecutionServiceError(
                code="EXECUTION_START_FAILED",
                message="Failed to start execution."
            )

    async def get_execution(
        self, execution_id: str, owner_uid: str
    ) -> ExecutionInDB:
        """Get an execution by ID with ownership validation.

        Args:
            execution_id: Firestore document ID.
            owner_uid: Firebase UID of the requesting user.

        Returns:
            ExecutionInDB: The execution data.

        Raises:
            ExecutionNotFoundError: If execution does not exist.
            ExecutionAuthorizationError: If user does not own the parent project.
            ExecutionServiceError: If retrieval fails.
        """
        try:
            execution = await self._validate_execution_ownership(
                execution_id, owner_uid
            )

            logger.debug(f"Execution retrieved: {execution_id}")
            return execution

        except (ExecutionNotFoundError, ExecutionAuthorizationError, ExecutionServiceError):
            raise
        except Exception as e:
            logger.error(f"Failed to get execution {execution_id}: {e}")
            raise ExecutionServiceError(
                code="EXECUTION_RETRIEVAL_FAILED",
                message="Failed to retrieve execution."
            )

    async def complete_execution(
        self, execution_id: str, owner_uid: str
    ) -> ExecutionInDB:
        """Mark an execution as completed.

        Sets status to COMPLETED, finished_at to now, and calculates duration.

        Args:
            execution_id: Firestore document ID.
            owner_uid: Firebase UID of the requesting user.

        Returns:
            ExecutionInDB: The completed execution.

        Raises:
            ExecutionNotFoundError: If execution does not exist.
            ExecutionAuthorizationError: If user does not own the parent project.
            ExecutionValidationError: If execution is not in RUNNING status.
            ExecutionServiceError: If update fails.
        """
        try:
            execution = await self._validate_execution_ownership(
                execution_id, owner_uid
            )

            # Validate execution is running
            if execution.status != ExecutionStatus.RUNNING:
                raise ExecutionValidationError(
                    code="EXECUTION_INVALID_STATUS",
                    message=f"Cannot complete execution with status '{execution.status.value}'. "
                            f"Execution must be in 'running' status."
                )

            now = datetime.utcnow()
            duration_ms = None

            # Calculate duration if started_at exists
            if execution.started_at:
                duration_ms = self._calculate_duration_ms(execution.started_at, now)

            update_data = ExecutionUpdate(
                status=ExecutionStatus.COMPLETED,
                finished_at=now,
                duration_ms=duration_ms
            )

            updated = await self._execution_repository.update(
                execution_id, update_data
            )

            if updated is None:
                raise ExecutionServiceError(
                    code="EXECUTION_UPDATE_FAILED",
                    message="Failed to complete execution."
                )

            logger.info(f"Execution completed: {execution_id}")
            return updated

        except (
            ExecutionNotFoundError,
            ExecutionAuthorizationError,
            ExecutionValidationError,
            ExecutionServiceError
        ):
            raise
        except Exception as e:
            logger.error(f"Failed to complete execution {execution_id}: {e}")
            raise ExecutionServiceError(
                code="EXECUTION_COMPLETE_FAILED",
                message="Failed to complete execution."
            )

    async def fail_execution(
        self,
        execution_id: str,
        owner_uid: str,
        error_message: str
    ) -> ExecutionInDB:
        """Mark an execution as failed.

        Sets status to FAILED, finished_at to now, calculates duration,
        and stores the error message.

        Args:
            execution_id: Firestore document ID.
            owner_uid: Firebase UID of the requesting user.
            error_message: Error message describing the failure.

        Returns:
            ExecutionInDB: The failed execution.

        Raises:
            ExecutionNotFoundError: If execution does not exist.
            ExecutionAuthorizationError: If user does not own the parent project.
            ExecutionValidationError: If execution is not in RUNNING status.
            ExecutionServiceError: If update fails.
        """
        try:
            execution = await self._validate_execution_ownership(
                execution_id, owner_uid
            )

            # Validate execution is running
            if execution.status != ExecutionStatus.RUNNING:
                raise ExecutionValidationError(
                    code="EXECUTION_INVALID_STATUS",
                    message=f"Cannot fail execution with status '{execution.status.value}'. "
                            f"Execution must be in 'running' status."
                )

            now = datetime.utcnow()
            duration_ms = None

            # Calculate duration if started_at exists
            if execution.started_at:
                duration_ms = self._calculate_duration_ms(execution.started_at, now)

            update_data = ExecutionUpdate(
                status=ExecutionStatus.FAILED,
                finished_at=now,
                duration_ms=duration_ms,
                error_message=error_message
            )

            updated = await self._execution_repository.update(
                execution_id, update_data
            )

            if updated is None:
                raise ExecutionServiceError(
                    code="EXECUTION_UPDATE_FAILED",
                    message="Failed to mark execution as failed."
                )

            logger.info(f"Execution failed: {execution_id}")
            return updated

        except (
            ExecutionNotFoundError,
            ExecutionAuthorizationError,
            ExecutionValidationError,
            ExecutionServiceError
        ):
            raise
        except Exception as e:
            logger.error(f"Failed to fail execution {execution_id}: {e}")
            raise ExecutionServiceError(
                code="EXECUTION_FAIL_FAILED",
                message="Failed to mark execution as failed."
            )

    async def cancel_execution(
        self, execution_id: str, owner_uid: str
    ) -> ExecutionInDB:
        """Cancel an execution.

        Sets status to CANCELLED, finished_at to now, and calculates duration.

        Args:
            execution_id: Firestore document ID.
            owner_uid: Firebase UID of the requesting user.

        Returns:
            ExecutionInDB: The cancelled execution.

        Raises:
            ExecutionNotFoundError: If execution does not exist.
            ExecutionAuthorizationError: If user does not own the parent project.
            ExecutionValidationError: If execution is not in a cancellable status.
            ExecutionServiceError: If update fails.
        """
        try:
            execution = await self._validate_execution_ownership(
                execution_id, owner_uid
            )

            # Only running or pending executions can be cancelled
            cancellable_statuses = {ExecutionStatus.RUNNING, ExecutionStatus.PENDING}
            if execution.status not in cancellable_statuses:
                raise ExecutionValidationError(
                    code="EXECUTION_INVALID_STATUS",
                    message=f"Cannot cancel execution with status '{execution.status.value}'. "
                            f"Execution must be in 'pending' or 'running' status."
                )

            now = datetime.utcnow()
            duration_ms = None

            # Calculate duration if started_at exists
            if execution.started_at:
                duration_ms = self._calculate_duration_ms(execution.started_at, now)

            update_data = ExecutionUpdate(
                status=ExecutionStatus.CANCELLED,
                finished_at=now,
                duration_ms=duration_ms
            )

            updated = await self._execution_repository.update(
                execution_id, update_data
            )

            if updated is None:
                raise ExecutionServiceError(
                    code="EXECUTION_UPDATE_FAILED",
                    message="Failed to cancel execution."
                )

            logger.info(f"Execution cancelled: {execution_id}")
            return updated

        except (
            ExecutionNotFoundError,
            ExecutionAuthorizationError,
            ExecutionValidationError,
            ExecutionServiceError
        ):
            raise
        except Exception as e:
            logger.error(f"Failed to cancel execution {execution_id}: {e}")
            raise ExecutionServiceError(
                code="EXECUTION_CANCEL_FAILED",
                message="Failed to cancel execution."
            )

    async def list_executions(
        self,
        workflow_id: str,
        owner_uid: str,
        limit: int = 50,
        offset: int = 0
    ) -> List[ExecutionInDB]:
        """List all executions for a workflow.

        Validates that the user owns the parent project (via workflow).

        Args:
            workflow_id: Firestore document ID of the parent workflow.
            owner_uid: Firebase UID of the project owner.
            limit: Maximum number of executions to return (default: 50).
            offset: Number of executions to skip for pagination (default: 0).

        Returns:
            List[ExecutionInDB]: List of executions for the workflow.

        Raises:
            ExecutionAuthorizationError: If user does not own the project.
            ExecutionServiceError: If listing fails.
        """
        try:
            # Validate workflow ownership chain
            await self._validate_workflow_ownership(workflow_id, owner_uid)

            executions = await self._execution_repository.list_by_workflow(
                workflow_id=workflow_id,
                limit=limit,
                offset=offset
            )

            logger.debug(
                f"Listed {len(executions)} executions for workflow: {workflow_id} "
                f"(limit={limit}, offset={offset})"
            )
            return executions

        except (ExecutionAuthorizationError, ExecutionServiceError):
            raise
        except Exception as e:
            logger.error(
                f"Failed to list executions for workflow {workflow_id}: {e}"
            )
            raise ExecutionServiceError(
                code="EXECUTION_LIST_FAILED",
                message="Failed to list executions."
            )
