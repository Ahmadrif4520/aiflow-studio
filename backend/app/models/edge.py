"""Edge model for AIFlow Studio.

This module defines the Edge data model using Pydantic for validation
and serialization. Edges represent connections between Nodes in a Workflow.
Each edge connects a source node to a target node.

Firestore Collection: edges
Document ID: Auto-generated Firestore ID
"""

from datetime import datetime
from typing import Optional

from pydantic import BaseModel, Field, field_validator


class EdgeBase(BaseModel):
    """Base Edge model with shared fields.

    Contains the core edge fields used across creation and read models.
    All fields have sensible defaults and validation rules.
    """

    workflow_id: str = Field(
        ...,
        min_length=1,
        max_length=128,
        description="Firestore document ID of the parent workflow"
    )

    source_node_id: str = Field(
        ...,
        min_length=1,
        max_length=128,
        description="Firestore document ID of the source node"
    )

    target_node_id: str = Field(
        ...,
        min_length=1,
        max_length=128,
        description="Firestore document ID of the target node"
    )

    label: Optional[str] = Field(
        default=None,
        max_length=256,
        description="Optional label displayed on the edge"
    )

    @field_validator("label")
    @classmethod
    def validate_label(cls, v: Optional[str]) -> Optional[str]:
        """Validate and clean edge label.

        Strips whitespace and returns None if empty.

        Args:
            v: The label value to validate.

        Returns:
            Optional[str]: Cleaned label or None.
        """
        if v is not None:
            v = v.strip()
            if not v:
                return None
        return v

    @field_validator("target_node_id")
    @classmethod
    def validate_no_self_loop(cls, v: str, info) -> str:
        """Validate that source and target nodes are different.

        Prevents self-loop edges where source == target.

        Args:
            v: The target_node_id value to validate.
            info: Pydantic validation info containing other field values.

        Returns:
            str: Validated target_node_id.

        Raises:
            ValueError: If source_node_id equals target_node_id.
        """
        source_node_id = info.data.get("source_node_id")
        if source_node_id and v == source_node_id:
            raise ValueError("source_node_id and target_node_id must be different")
        return v


class EdgeCreate(EdgeBase):
    """Model for creating a new edge.

    Inherits all fields from EdgeBase.
    The 'id' field is NOT included — Firestore generates it automatically.
    The 'workflow_id' is required and typically set from the URL path.
    """

    pass


class EdgeUpdate(BaseModel):
    """Model for updating edge information.

    All fields are optional to support partial updates.
    Only provided fields will be persisted.
    The 'workflow_id', 'source_node_id', and 'target_node_id'
    fields cannot be changed via update.
    """

    label: Optional[str] = Field(
        default=None,
        max_length=256,
        description="Optional label displayed on the edge"
    )

    @field_validator("label")
    @classmethod
    def validate_label(cls, v: Optional[str]) -> Optional[str]:
        """Validate and clean edge label."""
        if v is not None:
            v = v.strip()
            if not v:
                return None
        return v


class EdgeInDB(EdgeBase):
    """Edge model as stored in Firestore.

    Extends EdgeBase with database-specific fields.
    Maps directly to Firestore document structure.
    """

    id: str = Field(
        ...,
        description="Firestore document ID (auto-generated)"
    )

    created_at: datetime = Field(
        default_factory=datetime.utcnow,
        description="Timestamp when edge was created"
    )

    updated_at: datetime = Field(
        default_factory=datetime.utcnow,
        description="Timestamp of last edge update"
    )

    class Config:
        """Pydantic model configuration."""

        from_attributes = True
        json_encoders = {
            datetime: lambda v: v.isoformat()
        }


class EdgeResponse(EdgeBase):
    """Edge model for API responses.

    Includes all edge fields plus timestamps.
    Serialized according to the Blueprint response contract.
    """

    id: str = Field(
        ...,
        description="Edge unique identifier"
    )

    created_at: datetime = Field(
        ...,
        description="Timestamp when edge was created"
    )

    updated_at: datetime = Field(
        ...,
        description="Timestamp of last edge update"
    )

    class Config:
        """Pydantic model configuration."""

        from_attributes = True
        json_encoders = {
            datetime: lambda v: v.isoformat()
        }
