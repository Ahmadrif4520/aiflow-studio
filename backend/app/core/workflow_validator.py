"""Workflow Validator for AIFlow Studio.

Validates workflow graph structure before execution.
This validator does NOT run workflows or modify Firestore data.
It only performs structural checks on the graph.

Checks performed:
1. Exactly one START node
2. At least one END node
3. All edge references point to existing nodes
4. No self-loops (source == target)
5. No orphan nodes (must have incoming/outgoing edges)
6. No duplicate edges (same source+target)

Not implemented (future):
- DFS/BFS traversal validation
- Cycle detection
- Branch validation
- Unreachable path detection
- Execution simulation
"""

import logging
from dataclasses import dataclass, field
from typing import List

from app.models.edge import EdgeInDB
from app.models.node import NodeInDB, NodeType
from app.models.workflow import WorkflowInDB

logger = logging.getLogger(__name__)


class WorkflowValidationError(Exception):
    """Raised when workflow validation encounters an unexpected error."""

    def __init__(self, code: str, message: str) -> None:
        """Initialize WorkflowValidationError.

        Args:
            code: Error code for API response.
            message: Human-readable error message.
        """
        self.code = code
        self.message = message
        super().__init__(message)


@dataclass
class ValidationResult:
    """Result of workflow validation.

    Contains the validation status, list of errors, and warnings.

    Attributes:
        valid: True if no errors found, False otherwise.
        errors: List of validation errors (blocking).
        warnings: List of validation warnings (non-blocking).
    """

    valid: bool
    errors: List[str] = field(default_factory=list)
    warnings: List[str] = field(default_factory=list)


class WorkflowValidator:
    """Validator for workflow graph structure.

    Performs structural validation on a workflow's nodes and edges
    to ensure the graph is valid before execution.

    Usage:
        validator = WorkflowValidator()
        result = validator.validate(workflow, nodes, edges)
        if not result.valid:
            print(result.errors)
    """

    def validate(
        self,
        workflow: WorkflowInDB,
        nodes: List[NodeInDB],
        edges: List[EdgeInDB]
    ) -> ValidationResult:
        """Validate a workflow's graph structure.

        Runs all validation checks and returns the combined result.

        Args:
            workflow: The workflow to validate.
            nodes: All nodes in the workflow.
            edges: All edges in the workflow.

        Returns:
            ValidationResult: Validation result with errors and warnings.
        """
        errors: List[str] = []
        warnings: List[str] = []

        logger.info(
            f"Validating workflow: {workflow.id} "
            f"(nodes={len(nodes)}, edges={len(edges)})"
        )

        # Run all validation checks
        errors.extend(self._validate_start_node(nodes))
        errors.extend(self._validate_end_node(nodes))
        errors.extend(self._validate_node_references(nodes, edges))
        errors.extend(self._validate_self_loops(edges))
        errors.extend(self._validate_orphan_nodes(nodes, edges))
        errors.extend(self._validate_duplicate_edges(edges))

        # Determine overall validity
        valid = len(errors) == 0

        result = ValidationResult(
            valid=valid,
            errors=errors,
            warnings=warnings
        )

        if valid:
            logger.info(f"Workflow {workflow.id} validation passed")
        else:
            logger.warning(
                f"Workflow {workflow.id} validation failed "
                f"with {len(errors)} error(s)"
            )

        return result

    def _validate_start_node(self, nodes: List[NodeInDB]) -> List[str]:
        """Validate that the workflow has exactly one START node.

        Args:
            nodes: All nodes in the workflow.

        Returns:
            List[str]: List of validation errors.
        """
        errors: List[str] = []
        start_nodes = [n for n in nodes if n.type == NodeType.START]

        if len(start_nodes) == 0:
            errors.append(
                "Workflow has no START node. "
                "Add exactly one 'start' node."
            )
        elif len(start_nodes) > 1:
            errors.append(
                f"Workflow has {len(start_nodes)} START nodes. "
                f"Only one 'start' node is allowed."
            )

        return errors

    def _validate_end_node(self, nodes: List[NodeInDB]) -> List[str]:
        """Validate that the workflow has at least one END node.

        Args:
            nodes: All nodes in the workflow.

        Returns:
            List[str]: List of validation errors.
        """
        errors: List[str] = []
        end_nodes = [n for n in nodes if n.type == NodeType.END]

        if len(end_nodes) == 0:
            errors.append(
                "Workflow has no END node. "
                "Add at least one 'end' node."
            )

        return errors

    def _validate_node_references(
        self,
        nodes: List[NodeInDB],
        edges: List[EdgeInDB]
    ) -> List[str]:
        """Validate that all edge references point to existing nodes.

        Args:
            nodes: All nodes in the workflow.
            edges: All edges in the workflow.

        Returns:
            List[str]: List of validation errors.
        """
        errors: List[str] = []
        node_ids = {n.id for n in nodes}

        for edge in edges:
            if edge.source_node_id not in node_ids:
                errors.append(
                    f"Edge '{edge.id}' references non-existent "
                    f"source node: {edge.source_node_id}"
                )

            if edge.target_node_id not in node_ids:
                errors.append(
                    f"Edge '{edge.id}' references non-existent "
                    f"target node: {edge.target_node_id}"
                )

        return errors

    def _validate_self_loops(self, edges: List[EdgeInDB]) -> List[str]:
        """Validate that no edge connects a node to itself.

        Args:
            edges: All edges in the workflow.

        Returns:
            List[str]: List of validation errors.
        """
        errors: List[str] = []

        for edge in edges:
            if edge.source_node_id == edge.target_node_id:
                errors.append(
                    f"Edge '{edge.id}' is a self-loop "
                    f"(node {edge.source_node_id} connects to itself)."
                )

        return errors

    def _validate_orphan_nodes(
        self,
        nodes: List[NodeInDB],
        edges: List[EdgeInDB]
    ) -> List[str]:
        """Validate that no node is orphaned (disconnected from the graph).

        Rules:
        - All nodes except START must have at least one incoming edge.
        - All nodes except END must have at least one outgoing edge.

        Args:
            nodes: All nodes in the workflow.
            edges: All edges in the workflow.

        Returns:
            List[str]: List of validation errors.
        """
        errors: List[str] = []

        # Build sets of nodes with incoming/outgoing edges
        nodes_with_incoming = {e.target_node_id for e in edges}
        nodes_with_outgoing = {e.source_node_id for e in edges}

        for node in nodes:
            # START node doesn't need incoming edges
            if node.type != NodeType.START:
                if node.id not in nodes_with_incoming:
                    errors.append(
                        f"Node '{node.name}' ({node.id}) has no incoming edges. "
                        f"All nodes except START must have at least one incoming edge."
                    )

            # END node doesn't need outgoing edges
            if node.type != NodeType.END:
                if node.id not in nodes_with_outgoing:
                    errors.append(
                        f"Node '{node.name}' ({node.id}) has no outgoing edges. "
                        f"All nodes except END must have at least one outgoing edge."
                    )

        return errors

    def _validate_duplicate_edges(
        self,
        edges: List[EdgeInDB]
    ) -> List[str]:
        """Validate that no duplicate edges exist.

        A duplicate edge has the same source_node_id and target_node_id.

        Args:
            edges: All edges in the workflow.

        Returns:
            List[str]: List of validation errors.
        """
        errors: List[str] = []
        seen_pairs: set[tuple[str, str]] = set()

        for edge in edges:
            pair = (edge.source_node_id, edge.target_node_id)

            if pair in seen_pairs:
                errors.append(
                    f"Duplicate edge found: "
                    f"source={edge.source_node_id}, "
                    f"target={edge.target_node_id}."
                )
            else:
                seen_pairs.add(pair)

        return errors
