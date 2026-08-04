"""Edge service for AIFlow Studio.

Provides business logic for edge management operations.
All database access is through repositories — no direct Firestore access.

Business Rules:
- All CRUD operations use EdgeRepository.
- Workflow existence is validated before any edge operation.
- Node existence is validated before edge creation.
- Source and target nodes must belong to the same workflow.
- Project ownership is validated before any edge operation.
"""

import logging
from typing import List

from app.models.edge import EdgeCreate, EdgeInDB, EdgeUpdate
from app.repositories.edge_repository import EdgeRepository
from app.repositories.node_repository import NodeRepository
from app.repositories.project_repository import ProjectRepository
from app.repositories.workflow_repository import WorkflowRepository

logger = logging.getLogger(__name__)


class EdgeServiceError(Exception):
    """Base exception for EdgeService errors."""

    def __init__(self, code: str, message: str) -> None:
        """Initialize EdgeServiceError.

        Args:
            code: Error code for API response.
            message: Human-readable error message.
        """
        self.code = code
        self.message = message
        super().__init__(message)


class EdgeNotFoundError(EdgeServiceError):
    """Raised when an edge is not found."""

    pass


class EdgeAuthorizationError(EdgeServiceError):
    """Raised when a user is not authorized to access an edge."""

    pass


class EdgeValidationError(EdgeServiceError):
    """Raised when edge data fails validation."""

    pass


class EdgeService:
    """Business logic service for edge management.

    Orchestrates edge operations including creation, retrieval,
    updates, and deletion with workflow and project ownership validation.

    Validation chain:
        Edge -> Workflow -> Project -> Owner (user)

    For creation:
        Edge -> Source Node, Target Node -> Workflow -> Project -> Owner

    Attributes:
        _edge_repository: Repository for edge data operations.
        _node_repository: Repository for node validation.
        _workflow_repository: Repository for workflow validation.
        _project_repository: Repository for project ownership validation.
    """

    def __init__(self) -> None:
        """Initialize EdgeService.

        Raises:
            RuntimeError: If Firebase is not initialized.
        """
        self._edge_repository = EdgeRepository()
        self._node_repository = NodeRepository()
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
            EdgeServiceError: If workflow does not exist.
            EdgeAuthorizationError: If user does not own the parent project.
        """
        workflow = await self._workflow_repository.get_by_id(workflow_id)

        if workflow is None:
            logger.warning(f"Workflow not found: {workflow_id}")
            raise EdgeServiceError(
                code="WORKFLOW_NOT_FOUND",
                message="Parent workflow not found."
            )

        project = await self._project_repository.get_by_id(workflow.project_id)

        if project is None:
            logger.warning(f"Project not found: {workflow.project_id}")
            raise EdgeServiceError(
                code="PROJECT_NOT_FOUND",
                message="Parent project not found."
            )

        if project.owner_uid != owner_uid:
            logger.warning(
                f"Authorization denied: user {owner_uid} "
                f"does not own project {project.id}"
            )
            raise EdgeAuthorizationError(
                code="PROJECT_ACCESS_DENIED",
                message="You do not have access to this project."
            )

    async def _validate_nodes_exist_in_workflow(
        self, workflow_id: str, source_node_id: str, target_node_id: str
    ) -> None:
        """Validate that both source and target nodes exist in the specified workflow.

        Args:
            workflow_id: Firestore document ID of the workflow.
            source_node_id: Firestore document ID of the source node.
            target_node_id: Firestore document ID of the target node.

        Raises:
            EdgeValidationError: If nodes don't exist or don't belong to the workflow.
        """
        # Validate source node
        source_node = await self._node_repository.get_by_id(source_node_id)

        if source_node is None:
            raise EdgeValidationError(
                code="SOURCE_NODE_NOT_FOUND",
                message="Source node not found."
            )

        if source_node.workflow_id != workflow_id:
            raise EdgeValidationError(
                code="SOURCE_NODE_INVALID_WORKFLOW",
                message="Source node does not belong to the specified workflow."
            )

        # Validate target node
        target_node = await self._node_repository.get_by_id(target_node_id)

        if target_node is None:
            raise EdgeValidationError(
                code="TARGET_NODE_NOT_FOUND",
                message="Target node not found."
            )

        if target_node.workflow_id != workflow_id:
            raise EdgeValidationError(
                code="TARGET_NODE_INVALID_WORKFLOW",
                message="Target node does not belong to the specified workflow."
            )

    async def create_edge(
        self,
        workflow_id: str,
        owner_uid: str,
        edge_data: EdgeCreate
    ) -> EdgeInDB:
        """Create a new edge within a workflow.

        Validates:
        - Workflow exists and user owns the project
        - Source node exists and belongs to the workflow
        - Target node exists and belongs to the workflow

        Args:
            workflow_id: Firestore document ID of the parent workflow.
            owner_uid: Firebase UID of the project owner (from auth).
            edge_data: Edge creation data.

        Returns:
            EdgeInDB: The created edge.

        Raises:
            EdgeAuthorizationError: If user does not own the project.
            EdgeValidationError: If edge data is invalid.
            EdgeServiceError: If creation fails.
        """
        try:
            # Validate workflow ownership chain
            await self._validate_workflow_ownership(workflow_id, owner_uid)

            # Validate nodes exist in workflow
            await self._validate_nodes_exist_in_workflow(
                workflow_id, edge_data.source_node_id, edge_data.target_node_id
            )

            # Ensure workflow_id matches
            validated_data = EdgeCreate(
                workflow_id=workflow_id,
                source_node_id=edge_data.source_node_id,
                target_node_id=edge_data.target_node_id,
                label=edge_data.label
            )

            edge = await self._edge_repository.create(validated_data)
            logger.info(
                f"Edge created: {edge.id} "
                f"in workflow: {workflow_id} by user: {owner_uid}"
            )
            return edge

        except (EdgeAuthorizationError, EdgeServiceError, EdgeValidationError):
            raise
        except ValueError as e:
            logger.warning(f"Edge validation failed: {e}")
            raise EdgeValidationError(
                code="EDGE_VALIDATION_ERROR",
                message=str(e)
            )
        except Exception as e:
            logger.error(f"Failed to create edge: {e}")
            raise EdgeServiceError(
                code="EDGE_CREATION_FAILED",
                message="Failed to create edge."
            )

    async def get_edge(
        self, edge_id: str, owner_uid: str
    ) -> EdgeInDB:
        """Get an edge by ID with ownership validation.

        Validates that the user owns the parent project (via workflow).

        Args:
            edge_id: Firestore document ID.
            owner_uid: Firebase UID of the requesting user.

        Returns:
            EdgeInDB: The edge data.

        Raises:
            EdgeNotFoundError: If edge does not exist.
            EdgeAuthorizationError: If user does not own the parent project.
            EdgeServiceError: If retrieval fails.
        """
        try:
            edge = await self._edge_repository.get_by_id(edge_id)

            if edge is None:
                logger.warning(f"Edge not found: {edge_id}")
                raise EdgeNotFoundError(
                    code="EDGE_NOT_FOUND",
                    message="Edge not found."
                )

            # Validate workflow ownership chain
            await self._validate_workflow_ownership(
                edge.workflow_id, owner_uid
            )

            logger.debug(f"Edge retrieved: {edge_id}")
            return edge

        except (EdgeNotFoundError, EdgeAuthorizationError, EdgeServiceError):
            raise
        except Exception as e:
            logger.error(f"Failed to get edge {edge_id}: {e}")
            raise EdgeServiceError(
                code="EDGE_RETRIEVAL_FAILED",
                message="Failed to retrieve edge."
            )

    async def update_edge(
        self,
        edge_id: str,
        owner_uid: str,
        update_data: EdgeUpdate
    ) -> EdgeInDB:
        """Update an edge with ownership validation.

        Args:
            edge_id: Firestore document ID.
            owner_uid: Firebase UID of the requesting user.
            update_data: Fields to update.

        Returns:
            EdgeInDB: The updated edge.

        Raises:
            EdgeNotFoundError: If edge does not exist.
            EdgeAuthorizationError: If user does not own the parent project.
            EdgeValidationError: If update data is invalid.
            EdgeServiceError: If update fails.
        """
        try:
            # Get existing edge
            existing_edge = await self._edge_repository.get_by_id(edge_id)

            if existing_edge is None:
                logger.warning(f"Edge not found for update: {edge_id}")
                raise EdgeNotFoundError(
                    code="EDGE_NOT_FOUND",
                    message="Edge not found."
                )

            # Validate workflow ownership chain
            await self._validate_workflow_ownership(
                existing_edge.workflow_id, owner_uid
            )

            # Perform update
            updated_edge = await self._edge_repository.update(
                edge_id, update_data
            )

            if updated_edge is None:
                raise EdgeServiceError(
                    code="EDGE_UPDATE_FAILED",
                    message="Failed to update edge."
                )

            logger.info(
                f"Edge updated: {edge_id} by user: {owner_uid}"
            )
            return updated_edge

        except (
            EdgeNotFoundError,
            EdgeAuthorizationError,
            EdgeValidationError,
            EdgeServiceError
        ):
            raise
        except ValueError as e:
            logger.warning(f"Edge update validation failed: {e}")
            raise EdgeValidationError(
                code="EDGE_VALIDATION_ERROR",
                message=str(e)
            )
        except Exception as e:
            logger.error(f"Failed to update edge {edge_id}: {e}")
            raise EdgeServiceError(
                code="EDGE_UPDATE_FAILED",
                message="Failed to update edge."
            )

    async def delete_edge(
        self, edge_id: str, owner_uid: str
    ) -> bool:
        """Delete an edge with ownership validation.

        Args:
            edge_id: Firestore document ID.
            owner_uid: Firebase UID of the requesting user.

        Returns:
            bool: True if edge was deleted.

        Raises:
            EdgeNotFoundError: If edge does not exist.
            EdgeAuthorizationError: If user does not own the parent project.
            EdgeServiceError: If deletion fails.
        """
        try:
            # Get existing edge
            existing_edge = await self._edge_repository.get_by_id(edge_id)

            if existing_edge is None:
                logger.warning(f"Edge not found for deletion: {edge_id}")
                raise EdgeNotFoundError(
                    code="EDGE_NOT_FOUND",
                    message="Edge not found."
                )

            # Validate workflow ownership chain
            await self._validate_workflow_ownership(
                existing_edge.workflow_id, owner_uid
            )

            # Perform deletion
            deleted = await self._edge_repository.delete(edge_id)

            if not deleted:
                raise EdgeServiceError(
                    code="EDGE_DELETION_FAILED",
                    message="Failed to delete edge."
                )

            logger.info(
                f"Edge deleted: {edge_id} by user: {owner_uid}"
            )
            return True

        except (EdgeNotFoundError, EdgeAuthorizationError, EdgeServiceError):
            raise
        except Exception as e:
            logger.error(f"Failed to delete edge {edge_id}: {e}")
            raise EdgeServiceError(
                code="EDGE_DELETION_FAILED",
                message="Failed to delete edge."
            )

    async def list_edges(
        self,
        workflow_id: str,
        owner_uid: str,
        limit: int = 50,
        offset: int = 0
    ) -> List[EdgeInDB]:
        """List all edges in a workflow.

        Validates that the user owns the parent project (via workflow).

        Args:
            workflow_id: Firestore document ID of the parent workflow.
            owner_uid: Firebase UID of the project owner.
            limit: Maximum number of edges to return (default: 50).
            offset: Number of edges to skip for pagination (default: 0).

        Returns:
            List[EdgeInDB]: List of edges in the workflow.

        Raises:
            EdgeAuthorizationError: If user does not own the project.
            EdgeServiceError: If listing fails.
        """
        try:
            # Validate workflow ownership chain
            await self._validate_workflow_ownership(workflow_id, owner_uid)

            edges = await self._edge_repository.list_by_workflow(
                workflow_id=workflow_id,
                limit=limit,
                offset=offset
            )

            logger.debug(
                f"Listed {len(edges)} edges for workflow: {workflow_id} "
                f"(limit={limit}, offset={offset})"
            )
            return edges

        except (EdgeAuthorizationError, EdgeServiceError):
            raise
        except Exception as e:
            logger.error(
                f"Failed to list edges for workflow {workflow_id}: {e}"
            )
            raise EdgeServiceError(
                code="EDGE_LIST_FAILED",
                message="Failed to list edges."
            )
