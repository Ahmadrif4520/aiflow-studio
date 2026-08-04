"""Execution Engine for AIFlow Studio.

Core runtime orchestrator responsible for running workflows.
This engine does NOT implement node execution — it only manages
the workflow execution flow and prepares the runtime context.

This is the foundation for the execution runtime.
Actual node execution, graph traversal, and AI integration
will be implemented in future milestones.

Dependencies:
- WorkflowRepository: Load workflow data
- NodeRepository: Load workflow nodes
- EdgeRepository: Load workflow edges
- ExecutionService: Manage execution lifecycle
"""

import logging
from dataclasses import dataclass, field
from typing import List

from app.models.execution import ExecutionInDB
from app.models.node import NodeInDB, NodeType
from app.models.edge import EdgeInDB
from app.models.workflow import WorkflowInDB
from app.repositories.edge_repository import EdgeRepository
from app.repositories.node_repository import NodeRepository
from app.repositories.workflow_repository import WorkflowRepository
from app.services.execution_service import (
    ExecutionService,
    ExecutionServiceError,
    ExecutionValidationError,
)

logger = logging.getLogger(__name__)


@dataclass
class WorkflowRuntimeContext:
    """Runtime context for a workflow execution.

    Contains all data needed to execute a workflow:
    the execution record, workflow, nodes, edges, and the start node.

    Attributes:
        execution: The execution record.
        workflow: The workflow being executed.
        nodes: All nodes in the workflow.
        edges: All edges in the workflow.
        start_node: The start node (entry point).
    """

    execution: ExecutionInDB
    workflow: WorkflowInDB
    nodes: List[NodeInDB]
    edges: List[EdgeInDB]
    start_node: NodeInDB


class ExecutionEngineError(Exception):
    """Base exception for ExecutionEngine errors."""

    def __init__(self, code: str, message: str) -> None:
        """Initialize ExecutionEngineError.

        Args:
            code: Error code for API response.
            message: Human-readable error message.
        """
        self.code = code
        self.message = message
        super().__init__(message)


class ExecutionEngine:
    """Runtime orchestrator for workflow execution.

    Manages the workflow execution lifecycle:
    1. Create execution record
    2. Load workflow data (nodes, edges)
    3. Find start node
    4. Prepare runtime context

    Does NOT execute nodes — that responsibility belongs to NodeExecutor.

    Attributes:
        _workflow_repository: Repository for workflow data.
        _node_repository: Repository for node data.
        _edge_repository: Repository for edge data.
        _execution_service: Service for execution lifecycle.
    """

    def __init__(self) -> None:
        """Initialize ExecutionEngine.

        Raises:
            RuntimeError: If Firebase is not initialized.
        """
        self._workflow_repository = WorkflowRepository()
        self._node_repository = NodeRepository()
        self._edge_repository = EdgeRepository()
        self._execution_service = ExecutionService()

    async def load_workflow(self, workflow_id: str) -> WorkflowInDB:
        """Load a workflow by ID.

        Args:
            workflow_id: Firestore document ID of the workflow.

        Returns:
            WorkflowInDB: The workflow data.

        Raises:
            ExecutionEngineError: If workflow not found.
        """
        workflow = await self._workflow_repository.get_by_id(workflow_id)

        if workflow is None:
            raise ExecutionEngineError(
                code="WORKFLOW_NOT_FOUND",
                message="Workflow not found."
            )

        logger.debug(f"Workflow loaded: {workflow_id}")
        return workflow

    async def load_nodes(self, workflow_id: str) -> List[NodeInDB]:
        """Load all nodes in a workflow.

        Args:
            workflow_id: Firestore document ID of the workflow.

        Returns:
            List[NodeInDB]: All nodes in the workflow.

        Raises:
            ExecutionEngineError: If nodes cannot be loaded.
        """
        try:
            nodes = await self._node_repository.list_by_workflow(
                workflow_id=workflow_id,
                limit=500,
                offset=0
            )

            logger.debug(f"Loaded {len(nodes)} nodes for workflow: {workflow_id}")
            return nodes

        except Exception as e:
            logger.error(f"Failed to load nodes for workflow {workflow_id}: {e}")
            raise ExecutionEngineError(
                code="NODES_LOAD_FAILED",
                message="Failed to load workflow nodes."
            )

    async def load_edges(self, workflow_id: str) -> List[EdgeInDB]:
        """Load all edges in a workflow.

        Args:
            workflow_id: Firestore document ID of the workflow.

        Returns:
            List[EdgeInDB]: All edges in the workflow.

        Raises:
            ExecutionEngineError: If edges cannot be loaded.
        """
        try:
            edges = await self._edge_repository.list_by_workflow(
                workflow_id=workflow_id,
                limit=500,
                offset=0
            )

            logger.debug(f"Loaded {len(edges)} edges for workflow: {workflow_id}")
            return edges

        except Exception as e:
            logger.error(f"Failed to load edges for workflow {workflow_id}: {e}")
            raise ExecutionEngineError(
                code="EDGES_LOAD_FAILED",
                message="Failed to load workflow edges."
            )

    def find_start_node(self, nodes: List[NodeInDB]) -> NodeInDB:
        """Find the start node in a list of nodes.

        A workflow must have exactly one start node.

        Args:
            nodes: List of all nodes in the workflow.

        Returns:
            NodeInDB: The start node.

        Raises:
            ExecutionEngineError: If no start node found or multiple start nodes exist.
        """
        start_nodes = [n for n in nodes if n.type == NodeType.START]

        if len(start_nodes) == 0:
            raise ExecutionEngineError(
                code="NO_START_NODE",
                message="Workflow has no start node. Add a 'start' node to the workflow."
            )

        if len(start_nodes) > 1:
            raise ExecutionEngineError(
                code="MULTIPLE_START_NODES",
                message="Workflow has multiple start nodes. Only one 'start' node is allowed."
            )

        start_node = start_nodes[0]
        logger.debug(f"Start node found: {start_node.id}")
        return start_node

    async def run_workflow(
        self,
        workflow_id: str,
        owner_uid: str
    ) -> WorkflowRuntimeContext:
        """Run a workflow execution.

        Orchestrates the initial setup for workflow execution:
        1. Create execution record (status: running)
        2. Load workflow
        3. Load all nodes
        4. Load all edges
        5. Find start node
        6. Return runtime context

        Does NOT execute nodes — only prepares the context.

        Args:
            workflow_id: Firestore document ID of the workflow.
            owner_uid: Firebase UID of the user triggering the execution.

        Returns:
            WorkflowRuntimeContext: Runtime context with all execution data.

        Raises:
            ExecutionEngineError: If workflow is invalid or cannot be loaded.
            ExecutionServiceError: If execution cannot be created.
        """
        logger.info(f"Starting workflow execution: {workflow_id} by user: {owner_uid}")

        try:
            # Step 1: Create execution record
            from app.models.execution import ExecutionCreate, ExecutionStatus

            # Get workflow to get project_id
            workflow = await self.load_workflow(workflow_id)

            execution_data = ExecutionCreate(
                workflow_id=workflow_id,
                project_id=workflow.project_id,
                status=ExecutionStatus.PENDING,
                triggered_by=owner_uid
            )

            execution = await self._execution_service.start_execution(
                workflow_id=workflow_id,
                owner_uid=owner_uid,
                execution_data=execution_data
            )

            logger.info(f"Execution record created: {execution.id}")

            try:
                # Step 3: Load all nodes
                nodes = await self.load_nodes(workflow_id)

                # Step 4: Load all edges
                edges = await self.load_edges(workflow_id)

                # Step 5: Find start node
                start_node = self.find_start_node(nodes)

                # Build runtime context
                context = WorkflowRuntimeContext(
                    execution=execution,
                    workflow=workflow,
                    nodes=nodes,
                    edges=edges,
                    start_node=start_node
                )

                logger.info(
                    f"Workflow runtime context prepared: "
                    f"workflow={workflow_id}, "
                    f"nodes={len(nodes)}, "
                    f"edges={len(edges)}, "
                    f"start_node={start_node.id}"
                )

                return context

            except ExecutionEngineError as e:
                # If workflow is invalid, fail the execution
                logger.error(f"Workflow validation failed: {e.code} - {e.message}")
                await self._execution_service.fail_execution(
                    execution_id=execution.id,
                    owner_uid=owner_uid,
                    error_message=e.message
                )
                raise

        except (ExecutionServiceError, ExecutionEngineError):
            raise
        except Exception as e:
            logger.error(f"Failed to run workflow {workflow_id}: {e}")
            raise ExecutionEngineError(
                code="EXECUTION_FAILED",
                message="Failed to start workflow execution."
            )
