"""Node service for AIFlow Studio.

Provides business logic for node management operations.
All database access is through repositories — no direct Firestore access.

Business Rules:
- All CRUD operations use NodeRepository.
- Workflow existence is validated before any node operation.
- Project ownership is validated before any node operation.
- User can only access nodes within workflows they own (via project).
"""

import logging
from typing import List

from app.models.node import NodeCreate, NodeInDB, NodeUpdate
from app.repositories.node_repository import NodeRepository
from app.repositories.project_repository import ProjectRepository
from app.repositories.workflow_repository import WorkflowRepository

logger = logging.getLogger(__name__)


class NodeServiceError(Exception):
    """Base exception for NodeService errors."""

    def __init__(self, code: str, message: str) -> None:
        """Initialize NodeServiceError.

        Args:
            code: Error code for API response.
            message: Human-readable error message.
        """
        self.code = code
        self.message = message
        super().__init__(message)


class NodeNotFoundError(NodeServiceError):
    """Raised when a node is not found."""

    pass


class NodeAuthorizationError(NodeServiceError):
    """Raised when a user is not authorized to access a node."""

    pass


class NodeValidationError(NodeServiceError):
    """Raised when node data fails validation."""

    pass


class NodeService:
    """Business logic service for node management.

    Orchestrates node operations including creation, retrieval,
    updates, and deletion with workflow and project ownership validation.

    Validation chain:
        Node -> Workflow -> Project -> Owner (user)

    Attributes:
        _node_repository: Repository for node data operations.
        _workflow_repository: Repository for workflow validation.
        _project_repository: Repository for project ownership validation.
    """

    def __init__(self) -> None:
        """Initialize NodeService.

        Raises:
            RuntimeError: If Firebase is not initialized.
        """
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
            NodeServiceError: If workflow does not exist.
            NodeAuthorizationError: If user does not own the parent project.
        """
        workflow = await self._workflow_repository.get_by_id(workflow_id)

        if workflow is None:
            logger.warning(f"Workflow not found: {workflow_id}")
            raise NodeServiceError(
                code="WORKFLOW_NOT_FOUND",
                message="Parent workflow not found."
            )

        project = await self._project_repository.get_by_id(workflow.project_id)

        if project is None:
            logger.warning(f"Project not found: {workflow.project_id}")
            raise NodeServiceError(
                code="PROJECT_NOT_FOUND",
                message="Parent project not found."
            )

        if project.owner_uid != owner_uid:
            logger.warning(
                f"Authorization denied: user {owner_uid} "
                f"does not own project {project.id}"
            )
            raise NodeAuthorizationError(
                code="PROJECT_ACCESS_DENIED",
                message="You do not have access to this project."
            )

    async def create_node(
        self,
        workflow_id: str,
        owner_uid: str,
        node_data: NodeCreate
    ) -> NodeInDB:
        """Create a new node within a workflow.

        Validates that the user owns the parent project before creation.

        Args:
            workflow_id: Firestore document ID of the parent workflow.
            owner_uid: Firebase UID of the project owner (from auth).
            node_data: Node creation data.

        Returns:
            NodeInDB: The created node.

        Raises:
            NodeAuthorizationError: If user does not own the project.
            NodeValidationError: If node data is invalid.
            NodeServiceError: If creation fails.
        """
        try:
            # Validate workflow ownership chain
            await self._validate_workflow_ownership(workflow_id, owner_uid)

            # Ensure workflow_id matches
            validated_data = NodeCreate(
                workflow_id=workflow_id,
                type=node_data.type,
                name=node_data.name,
                description=node_data.description,
                position_x=node_data.position_x,
                position_y=node_data.position_y,
                status=node_data.status
            )

            node = await self._node_repository.create(validated_data)
            logger.info(
                f"Node created: {node.id} "
                f"in workflow: {workflow_id} by user: {owner_uid}"
            )
            return node

        except (NodeAuthorizationError, NodeServiceError):
            raise
        except ValueError as e:
            logger.warning(f"Node validation failed: {e}")
            raise NodeValidationError(
                code="NODE_VALIDATION_ERROR",
                message=str(e)
            )
        except Exception as e:
            logger.error(f"Failed to create node: {e}")
            raise NodeServiceError(
                code="NODE_CREATION_FAILED",
                message="Failed to create node."
            )

    async def get_node(
        self, node_id: str, owner_uid: str
    ) -> NodeInDB:
        """Get a node by ID with ownership validation.

        Validates that the user owns the parent project (via workflow).

        Args:
            node_id: Firestore document ID.
            owner_uid: Firebase UID of the requesting user.

        Returns:
            NodeInDB: The node data.

        Raises:
            NodeNotFoundError: If node does not exist.
            NodeAuthorizationError: If user does not own the parent project.
            NodeServiceError: If retrieval fails.
        """
        try:
            node = await self._node_repository.get_by_id(node_id)

            if node is None:
                logger.warning(f"Node not found: {node_id}")
                raise NodeNotFoundError(
                    code="NODE_NOT_FOUND",
                    message="Node not found."
                )

            # Validate workflow ownership chain
            await self._validate_workflow_ownership(
                node.workflow_id, owner_uid
            )

            logger.debug(f"Node retrieved: {node_id}")
            return node

        except (NodeNotFoundError, NodeAuthorizationError, NodeServiceError):
            raise
        except Exception as e:
            logger.error(f"Failed to get node {node_id}: {e}")
            raise NodeServiceError(
                code="NODE_RETRIEVAL_FAILED",
                message="Failed to retrieve node."
            )

    async def update_node(
        self,
        node_id: str,
        owner_uid: str,
        update_data: NodeUpdate
    ) -> NodeInDB:
        """Update a node with ownership validation.

        Args:
            node_id: Firestore document ID.
            owner_uid: Firebase UID of the requesting user.
            update_data: Fields to update.

        Returns:
            NodeInDB: The updated node.

        Raises:
            NodeNotFoundError: If node does not exist.
            NodeAuthorizationError: If user does not own the parent project.
            NodeValidationError: If update data is invalid.
            NodeServiceError: If update fails.
        """
        try:
            # Get existing node
            existing_node = await self._node_repository.get_by_id(node_id)

            if existing_node is None:
                logger.warning(f"Node not found for update: {node_id}")
                raise NodeNotFoundError(
                    code="NODE_NOT_FOUND",
                    message="Node not found."
                )

            # Validate workflow ownership chain
            await self._validate_workflow_ownership(
                existing_node.workflow_id, owner_uid
            )

            # Perform update
            updated_node = await self._node_repository.update(
                node_id, update_data
            )

            if updated_node is None:
                raise NodeServiceError(
                    code="NODE_UPDATE_FAILED",
                    message="Failed to update node."
                )

            logger.info(
                f"Node updated: {node_id} by user: {owner_uid}"
            )
            return updated_node

        except (
            NodeNotFoundError,
            NodeAuthorizationError,
            NodeValidationError,
            NodeServiceError
        ):
            raise
        except ValueError as e:
            logger.warning(f"Node update validation failed: {e}")
            raise NodeValidationError(
                code="NODE_VALIDATION_ERROR",
                message=str(e)
            )
        except Exception as e:
            logger.error(f"Failed to update node {node_id}: {e}")
            raise NodeServiceError(
                code="NODE_UPDATE_FAILED",
                message="Failed to update node."
            )

    async def delete_node(
        self, node_id: str, owner_uid: str
    ) -> bool:
        """Delete a node with ownership validation.

        Args:
            node_id: Firestore document ID.
            owner_uid: Firebase UID of the requesting user.

        Returns:
            bool: True if node was deleted.

        Raises:
            NodeNotFoundError: If node does not exist.
            NodeAuthorizationError: If user does not own the parent project.
            NodeServiceError: If deletion fails.
        """
        try:
            # Get existing node
            existing_node = await self._node_repository.get_by_id(node_id)

            if existing_node is None:
                logger.warning(f"Node not found for deletion: {node_id}")
                raise NodeNotFoundError(
                    code="NODE_NOT_FOUND",
                    message="Node not found."
                )

            # Validate workflow ownership chain
            await self._validate_workflow_ownership(
                existing_node.workflow_id, owner_uid
            )

            # Perform deletion
            deleted = await self._node_repository.delete(node_id)

            if not deleted:
                raise NodeServiceError(
                    code="NODE_DELETION_FAILED",
                    message="Failed to delete node."
                )

            logger.info(
                f"Node deleted: {node_id} by user: {owner_uid}"
            )
            return True

        except (NodeNotFoundError, NodeAuthorizationError, NodeServiceError):
            raise
        except Exception as e:
            logger.error(f"Failed to delete node {node_id}: {e}")
            raise NodeServiceError(
                code="NODE_DELETION_FAILED",
                message="Failed to delete node."
            )

    async def list_nodes(
        self,
        workflow_id: str,
        owner_uid: str,
        limit: int = 50,
        offset: int = 0
    ) -> List[NodeInDB]:
        """List all nodes in a workflow.

        Validates that the user owns the parent project (via workflow).

        Args:
            workflow_id: Firestore document ID of the parent workflow.
            owner_uid: Firebase UID of the project owner.
            limit: Maximum number of nodes to return (default: 50).
            offset: Number of nodes to skip for pagination (default: 0).

        Returns:
            List[NodeInDB]: List of nodes in the workflow.

        Raises:
            NodeAuthorizationError: If user does not own the project.
            NodeServiceError: If listing fails.
        """
        try:
            # Validate workflow ownership chain
            await self._validate_workflow_ownership(workflow_id, owner_uid)

            nodes = await self._node_repository.list_by_workflow(
                workflow_id=workflow_id,
                limit=limit,
                offset=offset
            )

            logger.debug(
                f"Listed {len(nodes)} nodes for workflow: {workflow_id} "
                f"(limit={limit}, offset={offset})"
            )
            return nodes

        except (NodeAuthorizationError, NodeServiceError):
            raise
        except Exception as e:
            logger.error(
                f"Failed to list nodes for workflow {workflow_id}: {e}"
            )
            raise NodeServiceError(
                code="NODE_LIST_FAILED",
                message="Failed to list nodes."
            )
