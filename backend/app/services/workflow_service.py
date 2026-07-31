"""Workflow service for AIFlow Studio.

Provides business logic for workflow management operations.
All database access is through repositories — no direct Firestore access.

Business Rules:
- All CRUD operations use WorkflowRepository.
- Project ownership is validated before any workflow operation.
- Validations are performed in the Service Layer.
- User can only access workflows within projects they own.
"""

import logging
from typing import List

from app.models.workflow import WorkflowCreate, WorkflowInDB, WorkflowUpdate
from app.repositories.project_repository import ProjectRepository
from app.repositories.workflow_repository import WorkflowRepository

logger = logging.getLogger(__name__)


class WorkflowServiceError(Exception):
    """Base exception for WorkflowService errors."""

    def __init__(self, code: str, message: str) -> None:
        """Initialize WorkflowServiceError.

        Args:
            code: Error code for API response.
            message: Human-readable error message.
        """
        self.code = code
        self.message = message
        super().__init__(message)


class WorkflowNotFoundError(WorkflowServiceError):
    """Raised when a workflow is not found."""

    pass


class WorkflowAuthorizationError(WorkflowServiceError):
    """Raised when a user is not authorized to access a workflow."""

    pass


class WorkflowValidationError(WorkflowServiceError):
    """Raised when workflow data fails validation."""

    pass


class WorkflowService:
    """Business logic service for workflow management.

    Orchestrates workflow operations including creation, retrieval,
    updates, and deletion with project ownership validation.

    Attributes:
        _workflow_repository: Repository for workflow data operations.
        _project_repository: Repository for project ownership validation.
    """

    def __init__(self) -> None:
        """Initialize WorkflowService.

        Raises:
            RuntimeError: If Firebase is not initialized.
        """
        self._workflow_repository = WorkflowRepository()
        self._project_repository = ProjectRepository()

    async def _validate_project_ownership(
        self, project_id: str, owner_uid: str
    ) -> None:
        """Validate that a project exists and is owned by the user.

        Args:
            project_id: Firestore document ID of the project.
            owner_uid: Firebase UID of the requesting user.

        Raises:
            WorkflowServiceError: If project does not exist.
            WorkflowAuthorizationError: If user is not the project owner.
        """
        project = await self._project_repository.get_by_id(project_id)

        if project is None:
            logger.warning(f"Project not found: {project_id}")
            raise WorkflowServiceError(
                code="PROJECT_NOT_FOUND",
                message="Parent project not found."
            )

        if project.owner_uid != owner_uid:
            logger.warning(
                f"Authorization denied: user {owner_uid} "
                f"does not own project {project_id}"
            )
            raise WorkflowAuthorizationError(
                code="PROJECT_ACCESS_DENIED",
                message="You do not have access to this project."
            )

    async def create_workflow(
        self,
        project_id: str,
        owner_uid: str,
        workflow_data: WorkflowCreate
    ) -> WorkflowInDB:
        """Create a new workflow within a project.

        Validates that the user owns the parent project before creation.

        Args:
            project_id: Firestore document ID of the parent project.
            owner_uid: Firebase UID of the project owner (from auth).
            workflow_data: Workflow creation data.

        Returns:
            WorkflowInDB: The created workflow.

        Raises:
            WorkflowAuthorizationError: If user does not own the project.
            WorkflowValidationError: If workflow data is invalid.
            WorkflowServiceError: If creation fails.
        """
        try:
            # Validate project ownership
            await self._validate_project_ownership(project_id, owner_uid)

            # Ensure project_id matches
            validated_data = WorkflowCreate(
                project_id=project_id,
                name=workflow_data.name,
                description=workflow_data.description,
                status=workflow_data.status
            )

            workflow = await self._workflow_repository.create(validated_data)
            logger.info(
                f"Workflow created: {workflow.id} "
                f"in project: {project_id} by user: {owner_uid}"
            )
            return workflow

        except (WorkflowAuthorizationError, WorkflowServiceError):
            raise
        except ValueError as e:
            logger.warning(f"Workflow validation failed: {e}")
            raise WorkflowValidationError(
                code="WORKFLOW_VALIDATION_ERROR",
                message=str(e)
            )
        except Exception as e:
            logger.error(f"Failed to create workflow: {e}")
            raise WorkflowServiceError(
                code="WORKFLOW_CREATION_FAILED",
                message="Failed to create workflow."
            )

    async def get_workflow(
        self, workflow_id: str, owner_uid: str
    ) -> WorkflowInDB:
        """Get a workflow by ID with ownership validation.

        Validates that the user owns the parent project.

        Args:
            workflow_id: Firestore document ID.
            owner_uid: Firebase UID of the requesting user.

        Returns:
            WorkflowInDB: The workflow data.

        Raises:
            WorkflowNotFoundError: If workflow does not exist.
            WorkflowAuthorizationError: If user does not own the parent project.
            WorkflowServiceError: If retrieval fails.
        """
        try:
            workflow = await self._workflow_repository.get_by_id(workflow_id)

            if workflow is None:
                logger.warning(f"Workflow not found: {workflow_id}")
                raise WorkflowNotFoundError(
                    code="WORKFLOW_NOT_FOUND",
                    message="Workflow not found."
                )

            # Validate project ownership
            await self._validate_project_ownership(
                workflow.project_id, owner_uid
            )

            logger.debug(f"Workflow retrieved: {workflow_id}")
            return workflow

        except (WorkflowNotFoundError, WorkflowAuthorizationError, WorkflowServiceError):
            raise
        except Exception as e:
            logger.error(f"Failed to get workflow {workflow_id}: {e}")
            raise WorkflowServiceError(
                code="WORKFLOW_RETRIEVAL_FAILED",
                message="Failed to retrieve workflow."
            )

    async def update_workflow(
        self,
        workflow_id: str,
        owner_uid: str,
        update_data: WorkflowUpdate
    ) -> WorkflowInDB:
        """Update a workflow with ownership validation.

        Args:
            workflow_id: Firestore document ID.
            owner_uid: Firebase UID of the requesting user.
            update_data: Fields to update.

        Returns:
            WorkflowInDB: The updated workflow.

        Raises:
            WorkflowNotFoundError: If workflow does not exist.
            WorkflowAuthorizationError: If user does not own the parent project.
            WorkflowValidationError: If update data is invalid.
            WorkflowServiceError: If update fails.
        """
        try:
            # Get existing workflow
            existing_workflow = await self._workflow_repository.get_by_id(workflow_id)

            if existing_workflow is None:
                logger.warning(f"Workflow not found for update: {workflow_id}")
                raise WorkflowNotFoundError(
                    code="WORKFLOW_NOT_FOUND",
                    message="Workflow not found."
                )

            # Validate project ownership
            await self._validate_project_ownership(
                existing_workflow.project_id, owner_uid
            )

            # Perform update
            updated_workflow = await self._workflow_repository.update(
                workflow_id, update_data
            )

            if updated_workflow is None:
                raise WorkflowServiceError(
                    code="WORKFLOW_UPDATE_FAILED",
                    message="Failed to update workflow."
                )

            logger.info(
                f"Workflow updated: {workflow_id} by user: {owner_uid}"
            )
            return updated_workflow

        except (
            WorkflowNotFoundError,
            WorkflowAuthorizationError,
            WorkflowValidationError,
            WorkflowServiceError
        ):
            raise
        except ValueError as e:
            logger.warning(f"Workflow update validation failed: {e}")
            raise WorkflowValidationError(
                code="WORKFLOW_VALIDATION_ERROR",
                message=str(e)
            )
        except Exception as e:
            logger.error(f"Failed to update workflow {workflow_id}: {e}")
            raise WorkflowServiceError(
                code="WORKFLOW_UPDATE_FAILED",
                message="Failed to update workflow."
            )

    async def delete_workflow(
        self, workflow_id: str, owner_uid: str
    ) -> bool:
        """Delete a workflow with ownership validation.

        Args:
            workflow_id: Firestore document ID.
            owner_uid: Firebase UID of the requesting user.

        Returns:
            bool: True if workflow was deleted.

        Raises:
            WorkflowNotFoundError: If workflow does not exist.
            WorkflowAuthorizationError: If user does not own the parent project.
            WorkflowServiceError: If deletion fails.
        """
        try:
            # Get existing workflow
            existing_workflow = await self._workflow_repository.get_by_id(workflow_id)

            if existing_workflow is None:
                logger.warning(f"Workflow not found for deletion: {workflow_id}")
                raise WorkflowNotFoundError(
                    code="WORKFLOW_NOT_FOUND",
                    message="Workflow not found."
                )

            # Validate project ownership
            await self._validate_project_ownership(
                existing_workflow.project_id, owner_uid
            )

            # Perform deletion
            deleted = await self._workflow_repository.delete(workflow_id)

            if not deleted:
                raise WorkflowServiceError(
                    code="WORKFLOW_DELETION_FAILED",
                    message="Failed to delete workflow."
                )

            logger.info(
                f"Workflow deleted: {workflow_id} by user: {owner_uid}"
            )
            return True

        except (WorkflowNotFoundError, WorkflowAuthorizationError, WorkflowServiceError):
            raise
        except Exception as e:
            logger.error(f"Failed to delete workflow {workflow_id}: {e}")
            raise WorkflowServiceError(
                code="WORKFLOW_DELETION_FAILED",
                message="Failed to delete workflow."
            )

    async def list_workflows(
        self,
        project_id: str,
        owner_uid: str,
        limit: int = 50,
        offset: int = 0
    ) -> List[WorkflowInDB]:
        """List all workflows in a project.

        Validates that the user owns the parent project.

        Args:
            project_id: Firestore document ID of the parent project.
            owner_uid: Firebase UID of the project owner.
            limit: Maximum number of workflows to return (default: 50).
            offset: Number of workflows to skip for pagination (default: 0).

        Returns:
            List[WorkflowInDB]: List of workflows in the project.

        Raises:
            WorkflowAuthorizationError: If user does not own the project.
            WorkflowServiceError: If listing fails.
        """
        try:
            # Validate project ownership
            await self._validate_project_ownership(project_id, owner_uid)

            workflows = await self._workflow_repository.list_by_project(
                project_id=project_id,
                limit=limit,
                offset=offset
            )

            logger.debug(
                f"Listed {len(workflows)} workflows for project: {project_id} "
                f"(limit={limit}, offset={offset})"
            )
            return workflows

        except (WorkflowAuthorizationError, WorkflowServiceError):
            raise
        except Exception as e:
            logger.error(
                f"Failed to list workflows for project {project_id}: {e}"
            )
            raise WorkflowServiceError(
                code="WORKFLOW_LIST_FAILED",
                message="Failed to list workflows."
            )
