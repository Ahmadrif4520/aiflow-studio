"""Node model for AIFlow Studio.

This module defines the Node data model using Pydantic for validation
and serialization. Nodes are the building blocks of a Workflow in the
Workflow Builder. Each node represents a single step or action.

Firestore Collection: nodes
Document ID: Auto-generated Firestore ID
"""

from datetime import datetime
from enum import Enum
from typing import Optional

from pydantic import BaseModel, Field, field_validator


class NodeType(str, Enum):
    """Node type enumeration.

    Defines the available node types for the Workflow Builder.

    Attributes:
        START: Entry point of the workflow.
        END: Terminal node of the workflow.
        AI: AI-powered processing node.
        CONDITION: Conditional branching node.
        HTTP: HTTP request node.
        DELAY: Time delay node.
        FUNCTION: Custom function node.
    """

    START = "start"
    END = "end"
    AI = "ai"
    CONDITION = "condition"
    HTTP = "http"
    DELAY = "delay"
    FUNCTION = "function"


class NodeStatus(str, Enum):
    """Node status enumeration.

    Defines the operational state of a node.

    Attributes:
        ACTIVE: Node is active and will execute.
        DISABLED: Node is disabled and will be skipped.
    """

    ACTIVE = "active"
    DISABLED = "disabled"


class NodeBase(BaseModel):
    """Base Node model with shared fields.

    Contains the core node fields used across creation and read models.
    All fields have sensible defaults and validation rules.
    """

    workflow_id: str = Field(
        ...,
        min_length=1,
        max_length=128,
        description="Firestore document ID of the parent workflow"
    )

    type: NodeType = Field(
        ...,
        description="Type of the node (start, end, ai, condition, http, delay, function)"
    )

    name: str = Field(
        ...,
        min_length=1,
        max_length=256,
        description="Display name of the node"
    )

    description: Optional[str] = Field(
        default=None,
        max_length=4096,
        description="Optional description of the node"
    )

    position_x: float = Field(
        default=0.0,
        ge=0,
        description="X coordinate on the workflow canvas"
    )

    position_y: float = Field(
        default=0.0,
        ge=0,
        description="Y coordinate on the workflow canvas"
    )

    status: NodeStatus = Field(
        default=NodeStatus.ACTIVE,
        description="Operational status of the node"
    )

    @field_validator("name")
    @classmethod
    def validate_name(cls, v: str) -> str:
        """Validate and clean node name.

        Strips whitespace and ensures the name is not empty.

        Args:
            v: The node name value to validate.

        Returns:
            str: Cleaned node name.

        Raises:
            ValueError: If name is empty after stripping.
        """
        v = v.strip()
        if not v:
            raise ValueError("Node name cannot be empty")
        return v

    @field_validator("description")
    @classmethod
    def validate_description(cls, v: Optional[str]) -> Optional[str]:
        """Validate and clean node description.

        Strips whitespace and returns None if empty.

        Args:
            v: The description value to validate.

        Returns:
            Optional[str]: Cleaned description or None.
        """
        if v is not None:
            v = v.strip()
            if not v:
                return None
        return v


class NodeCreate(NodeBase):
    """Model for creating a new node.

    Inherits all fields from NodeBase.
    The 'id' field is NOT included — Firestore generates it automatically.
    The 'workflow_id' is required and typically set from the URL path.
    """

    pass


class NodeUpdate(BaseModel):
    """Model for updating node information.

    All fields are optional to support partial updates.
    Only provided fields will be persisted.
    The 'workflow_id' field cannot be changed via update.
    """

    type: Optional[NodeType] = Field(
        default=None,
        description="Type of the node"
    )

    name: Optional[str] = Field(
        default=None,
        min_length=1,
        max_length=256,
        description="Display name of the node"
    )

    description: Optional[str] = Field(
        default=None,
        max_length=4096,
        description="Optional description of the node"
    )

    position_x: Optional[float] = Field(
        default=None,
        ge=0,
        description="X coordinate on the workflow canvas"
    )

    position_y: Optional[float] = Field(
        default=None,
        ge=0,
        description="Y coordinate on the workflow canvas"
    )

    status: Optional[NodeStatus] = Field(
        default=None,
        description="Operational status of the node"
    )

    @field_validator("name")
    @classmethod
    def validate_name(cls, v: Optional[str]) -> Optional[str]:
        """Validate and clean node name."""
        if v is not None:
            v = v.strip()
            if not v:
                raise ValueError("Node name cannot be empty")
        return v

    @field_validator("description")
    @classmethod
    def validate_description(cls, v: Optional[str]) -> Optional[str]:
        """Validate and clean node description."""
        if v is not None:
            v = v.strip()
            if not v:
                return None
        return v


class NodeInDB(NodeBase):
    """Node model as stored in Firestore.

    Extends NodeBase with database-specific fields.
    Maps directly to Firestore document structure.
    """

    id: str = Field(
        ...,
        description="Firestore document ID (auto-generated)"
    )

    created_at: datetime = Field(
        default_factory=datetime.utcnow,
        description="Timestamp when node was created"
    )

    updated_at: datetime = Field(
        default_factory=datetime.utcnow,
        description="Timestamp of last node update"
    )

    class Config:
        """Pydantic model configuration."""

        from_attributes = True
        json_encoders = {
            datetime: lambda v: v.isoformat()
        }


class NodeResponse(NodeBase):
    """Node model for API responses.

    Includes all node fields plus timestamps.
    Serialized according to the Blueprint response contract.
    """

    id: str = Field(
        ...,
        description="Node unique identifier"
    )

    created_at: datetime = Field(
        ...,
        description="Timestamp when node was created"
    )

    updated_at: datetime = Field(
        ...,
        description="Timestamp of last node update"
    )

    class Config:
        """Pydantic model configuration."""

        from_attributes = True
        json_encoders = {
            datetime: lambda v: v.isoformat()
        }
