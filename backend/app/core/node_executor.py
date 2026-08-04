"""Node Executor for AIFlow Studio.

Responsible for executing a single node in a workflow.
This executor does NOT perform graph traversal or know about edges.
It only executes one node and returns the result.

ExecutionEngine calls NodeExecutor for each node.

Node execution implementations:
- START: Immediate success (entry point)
- END: Immediate completion (exit point)
- AI: Not yet implemented
- HTTP: Not yet implemented
- CONDITION: Not yet implemented
- DELAY: Not yet implemented
- FUNCTION: Not yet implemented
"""

import logging
from typing import Any, Dict

from app.models.node import NodeInDB, NodeType

logger = logging.getLogger(__name__)


class NodeExecutionError(Exception):
    """Raised when node execution fails."""

    def __init__(self, code: str, message: str) -> None:
        """Initialize NodeExecutionError.

        Args:
            code: Error code for API response.
            message: Human-readable error message.
        """
        self.code = code
        self.message = message
        super().__init__(message)


class NodeExecutor:
    """Executor for individual nodes.

    Dispatches execution to the appropriate handler based on NodeType.
    Each node type has its own execution method.

    Usage:
        executor = NodeExecutor()
        result = await executor.execute(node)
    """

    async def execute(self, node: NodeInDB) -> Dict[str, Any]:
        """Execute a node based on its type.

        Dispatches to the appropriate handler method.

        Args:
            node: The node to execute.

        Returns:
            Dict[str, Any]: Execution result with 'status' and other fields.

        Raises:
            NodeExecutionError: If execution fails or node type is unknown.
        """
        logger.info(f"Executing node: {node.id} (type={node.type.value}, name={node.name})")

        try:
            # Dispatch based on node type
            dispatch_map = {
                NodeType.START: self.execute_start,
                NodeType.END: self.execute_end,
                NodeType.AI: self.execute_ai,
                NodeType.HTTP: self.execute_http,
                NodeType.CONDITION: self.execute_condition,
                NodeType.DELAY: self.execute_delay,
                NodeType.FUNCTION: self.execute_function,
            }

            handler = dispatch_map.get(node.type)

            if handler is None:
                raise NodeExecutionError(
                    code="UNKNOWN_NODE_TYPE",
                    message=f"Unknown node type: {node.type.value}"
                )

            result = await handler(node)
            logger.info(f"Node executed: {node.id} -> status={result.get('status')}")
            return result

        except NodeExecutionError:
            raise
        except Exception as e:
            logger.error(f"Failed to execute node {node.id}: {e}")
            raise NodeExecutionError(
                code="NODE_EXECUTION_FAILED",
                message=f"Failed to execute node '{node.name}': {str(e)}"
            )

    async def execute_start(self, node: NodeInDB) -> Dict[str, Any]:
        """Execute a START node.

        START nodes are entry points and always succeed immediately.

        Args:
            node: The start node.

        Returns:
            Dict[str, Any]: Success result.
        """
        logger.debug(f"Start node executed: {node.id}")
        return {
            "status": "success",
            "output": None
        }

    async def execute_end(self, node: NodeInDB) -> Dict[str, Any]:
        """Execute an END node.

        END nodes are exit points and always complete immediately.

        Args:
            node: The end node.

        Returns:
            Dict[str, Any]: Completed result.
        """
        logger.debug(f"End node executed: {node.id}")
        return {
            "status": "completed",
            "output": None
        }

    async def execute_ai(self, node: NodeInDB) -> Dict[str, Any]:
        """Execute an AI node.

        Not yet implemented. Placeholder for future AI integration.

        Args:
            node: The AI node.

        Returns:
            Dict[str, Any]: Not implemented result.
        """
        logger.debug(f"AI node not yet implemented: {node.id}")
        return {
            "status": "not_implemented",
            "node_type": "ai"
        }

    async def execute_http(self, node: NodeInDB) -> Dict[str, Any]:
        """Execute an HTTP node.

        Not yet implemented. Placeholder for future HTTP request execution.

        Args:
            node: The HTTP node.

        Returns:
            Dict[str, Any]: Not implemented result.
        """
        logger.debug(f"HTTP node not yet implemented: {node.id}")
        return {
            "status": "not_implemented",
            "node_type": "http"
        }

    async def execute_condition(self, node: NodeInDB) -> Dict[str, Any]:
        """Execute a CONDITION node.

        Not yet implemented. Placeholder for future conditional logic.

        Args:
            node: The condition node.

        Returns:
            Dict[str, Any]: Not implemented result.
        """
        logger.debug(f"Condition node not yet implemented: {node.id}")
        return {
            "status": "not_implemented",
            "node_type": "condition"
        }

    async def execute_delay(self, node: NodeInDB) -> Dict[str, Any]:
        """Execute a DELAY node.

        Not yet implemented. Placeholder for future delay execution.

        Args:
            node: The delay node.

        Returns:
            Dict[str, Any]: Not implemented result.
        """
        logger.debug(f"Delay node not yet implemented: {node.id}")
        return {
            "status": "not_implemented",
            "node_type": "delay"
        }

    async def execute_function(self, node: NodeInDB) -> Dict[str, Any]:
        """Execute a FUNCTION node.

        Not yet implemented. Placeholder for future custom function execution.

        Args:
            node: The function node.

        Returns:
            Dict[str, Any]: Not implemented result.
        """
        logger.debug(f"Function node not yet implemented: {node.id}")
        return {
            "status": "not_implemented",
            "node_type": "function"
        }
