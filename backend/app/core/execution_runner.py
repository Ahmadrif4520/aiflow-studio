"""Execution Runner for AIFlow Studio.

Runs workflows sequentially by combining:
- ExecutionEngine: Prepares workflow runtime context
- NodeExecutor: Executes individual nodes

This runner performs simple linear traversal.
No branching, no AI execution, no retry, no queue.

Flow:
1. Prepare runtime context via ExecutionEngine
2. Start at the start node
3. Execute current node via NodeExecutor
4. If node status is "completed", stop (reached END node)
5. Find next node via edges
6. If no next node, stop (dead end)
7. Move to next node and repeat

Dependencies:
- ExecutionEngine: Workflow setup and context preparation
- NodeExecutor: Individual node execution
"""

import logging
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional

from app.core.execution_engine import ExecutionEngine, ExecutionEngineError
from app.core.node_executor import NodeExecutionError, NodeExecutor
from app.models.edge import EdgeInDB
from app.models.execution import ExecutionInDB
from app.models.node import NodeInDB
from app.services.execution_service import ExecutionServiceError

logger = logging.getLogger(__name__)


@dataclass
class RunnerResult:
    """Result of a workflow execution run.

    Contains the execution record, list of visited nodes,
    and the result from the last executed node.

    Attributes:
        execution: The execution record from the database.
        visited_nodes: List of nodes that were executed (in order).
        last_result: Result from the last executed node.
    """

    execution: ExecutionInDB
    visited_nodes: List[NodeInDB] = field(default_factory=list)
    last_result: Optional[Dict[str, Any]] = None


class ExecutionRunnerError(Exception):
    """Raised when execution runner encounters an error."""

    def __init__(self, code: str, message: str) -> None:
        """Initialize ExecutionRunnerError.

        Args:
            code: Error code for API response.
            message: Human-readable error message.
        """
        self.code = code
        self.message = message
        super().__init__(message)


class ExecutionRunner:
    """Sequential workflow execution runner.

    Orchestrates workflow execution by traversing the node graph
    and executing each node in sequence.

    Uses ExecutionEngine for setup and NodeExecutor for node execution.

    Attributes:
        _engine: ExecutionEngine for workflow context preparation.
        _node_executor: NodeExecutor for individual node execution.
    """

    def __init__(self) -> None:
        """Initialize ExecutionRunner."""
        self._engine = ExecutionEngine()
        self._node_executor = NodeExecutor()

    def find_next_node(
        self,
        current_node: NodeInDB,
        nodes: List[NodeInDB],
        edges: List[EdgeInDB]
    ) -> Optional[NodeInDB]:
        """Find the next node to execute after the current node.

        Looks for an edge where source_node_id == current_node.id,
        then finds the target node.

        Args:
            current_node: The node that was just executed.
            nodes: All nodes in the workflow.
            edges: All edges in the workflow.

        Returns:
            Optional[NodeInDB]: The next node to execute, or None if dead end.
        """
        # Find edge from current node
        outgoing_edges = [
            e for e in edges
            if e.source_node_id == current_node.id
        ]

        if not outgoing_edges:
            logger.debug(f"No outgoing edges from node: {current_node.id}")
            return None

        # Take the first edge (simple traversal, no branching)
        target_edge = outgoing_edges[0]
        target_node_id = target_edge.target_node_id

        # Find the target node
        target_node = next(
            (n for n in nodes if n.id == target_node_id),
            None
        )

        if target_node is None:
            logger.warning(f"Target node not found: {target_node_id}")
            return None

        logger.debug(
            f"Next node found: {target_node.id} "
            f"(via edge: {target_edge.id})"
        )
        return target_node

    async def run(
        self,
        workflow_id: str,
        owner_uid: str
    ) -> RunnerResult:
        """Run a workflow execution.

        Executes the workflow from start to end by traversing nodes.

        Args:
            workflow_id: Firestore document ID of the workflow.
            owner_uid: Firebase UID of the user triggering execution.

        Returns:
            RunnerResult: Execution result with visited nodes and last result.

        Raises:
            ExecutionRunnerError: If execution fails.
        """
        visited_nodes: List[NodeInDB] = []
        last_result: Optional[Dict[str, Any]] = None

        logger.info(f"Starting workflow execution: {workflow_id}")

        try:
            # Step 1: Prepare runtime context
            context = await self._engine.run_workflow(
                workflow_id=workflow_id,
                owner_uid=owner_uid
            )

            execution = context.execution
            current_node = context.start_node

            logger.info(
                f"Runtime context prepared. "
                f"Execution: {execution.id}, "
                f"Start node: {current_node.id}"
            )

            # Step 2: Execute loop
            max_iterations = 1000  # Safety limit
            iteration = 0

            while current_node is not None and iteration < max_iterations:
                iteration += 1

                logger.info(
                    f"[{iteration}/{max_iterations}] "
                    f"Executing node: {current_node.id} "
                    f"(type={current_node.type.value}, name={current_node.name})"
                )

                try:
                    # Execute current node
                    last_result = await self._node_executor.execute(current_node)
                    visited_nodes.append(current_node)

                    status = last_result.get("status")
                    logger.info(
                        f"Node {current_node.id} executed: "
                        f"status={status}"
                    )

                    # If node completed (END node), stop
                    if status == "completed":
                        logger.info(f"Workflow completed at node: {current_node.id}")
                        break

                    # If node failed, stop
                    if status == "failed":
                        logger.warning(f"Node failed: {current_node.id}")
                        break

                except NodeExecutionError as e:
                    logger.error(f"Node execution error: {e.code} - {e.message}")
                    last_result = {
                        "status": "failed",
                        "error": e.message
                    }
                    break

                # Find next node
                next_node = self.find_next_node(
                    current_node=current_node,
                    nodes=context.nodes,
                    edges=context.edges
                )

                if next_node is None:
                    logger.info(
                        f"No next node after: {current_node.id}. "
                        f"Workflow ended (dead end)."
                    )
                    break

                current_node = next_node

            if iteration >= max_iterations:
                logger.error(f"Workflow execution exceeded max iterations: {max_iterations}")
                last_result = {
                    "status": "failed",
                    "error": "Workflow execution exceeded maximum iterations (possible infinite loop)."
                }

            logger.info(
                f"Workflow execution finished. "
                f"Visited {len(visited_nodes)} nodes."
            )

            return RunnerResult(
                execution=execution,
                visited_nodes=visited_nodes,
                last_result=last_result
            )

        except (ExecutionEngineError, ExecutionServiceError) as e:
            logger.error(f"Workflow execution failed: {e.code} - {e.message}")
            raise ExecutionRunnerError(
                code=e.code,
                message=e.message
            )
        except Exception as e:
            logger.error(f"Unexpected execution error: {e}")
            raise ExecutionRunnerError(
                code="EXECUTION_FAILED",
                message="An unexpected error occurred during workflow execution."
            )
