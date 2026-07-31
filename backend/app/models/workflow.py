"""Workflow model for AIFlow Studio.

This module defines the Workflow data model using Pydantic for validation
and serialization. Workflows are the primary entity in AIFlow Studio and
always belong to a single Project.

Firestore Collection: workflows
Document ID: Auto-generated Firestore ID
"""

from datetime import datetime
from enum import Enum
from typing import Optional

from pydantic import BaseModel, Field, field_validator


class WorkflowStatus(str, Enum):
    """Workflow status enumeration.

    Defines the lifecycle state of a workflow.

    Attributes:
        DRAFT: Workflow is being edited and not yet active.
        ACTIVE: Workflow is live and can be executed.
        ARCHIVED: Workflow is archived (read-only).
    """

    DRAFT = "draft"
    ACTIVE = "active"
    ARCHIVED = "archived"


class WorkflowBase(BaseModel):
    """Base Workflow model with shared fields.

    Contains the core workflow fields used across creation and read models.
    All fields have sensible defaults and validation rules.
    """

    project_id: str = Field(
        ...,
        min_length=1,
        max_length=128,
        description="Firestore document ID of the parent project"
    )

    name: str = Field(
        ...,
        min_length=1,
        max_length=256,
        description="Workflow name"
    )

    description: Optional[str] = Field(
        default=None,
        max_length=4096,
        description="Workflow description"
    )

    status: WorkflowStatus = Field(
        default=WorkflowStatus.DRAFT,
        description="Workflow lifecycle status"
    )

    @field_validator("name")
    @classmethod
    def validate_name(cls, v: str) -> str:
        """Validate and clean workflow name.

        Strips whitespace and ensures the name is not empty.

        Args:
            v: The workflow name value to validate.

        Returns:
            str: Cleaned workflow name.

        Raises:
            ValueError: If name is empty after stripping.
        """
        v = v.strip()
        if not v:
            raise ValueError("Workflow name cannot be empty")
        return v

    @field_validator("description")
    @classmethod
    def validate_description(cls, v: Optional[str]) -> Optional[str]:
        """Validate and clean workflow description.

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


class WorkflowCreate(WorkflowBase):
    """Model for creating a new workflow.

    Inherits all fields from WorkflowBase.
    The 'id' field is NOT included — Firestore generates it automatically.
    The 'project_id' is required and typically set from the URL path.
    """

    pass


class WorkflowUpdate(BaseModel):
    """Model for updating workflow information.

    All fields are optional to support partial updates.
    Only provided fields will be persisted.
    The 'project_id' field cannot be changed via update.
    """

    name: Optional[str] = Field(
        default=None,
        min_length=1,
        max_length=256,
        description="Workflow name"
    )

    description: Optional[str] = Field(
        default=None,
        max_length=4096,
        description="Workflow description"
    )

    status: Optional[WorkflowStatus] = Field(
        default=None,
        description="Workflow lifecycle status"
    )

    @field_validator("name")
    @classmethod
    def validate_name(cls, v: Optional[str]) -> Optional[str]:
        """Validate and clean workflow name."""
        if v is not None:
            v = v.strip()
            if not v:
                raise ValueError("Workflow name cannot be empty")
        return v

    @field_validator("description")
    @classmethod
    def validate_description(cls, v: Optional[str]) -> Optional[str]:
        """Validate and clean workflow description."""
        if v is not None:
            v = v.strip()
            if not v:
                return None
        return v


class WorkflowInDB(WorkflowBase):
    """Workflow model as stored in Firestore.

    Extends WorkflowBase with database-specific fields.
    Maps directly to Firestore document structure.
    """

    id: str = Field(
        ...,
        description="Firestore document ID (auto-generated)"
    )

    created_at: datetime = Field(
        default_factory=datetime.utcnow,
        description="Timestamp when workflow was created"
    )

    updated_at: datetime = Field(
        default_factory=datetime.utcnow,
        description="Timestamp of last workflow update"
    )

    class Config:
        """Pydantic model configuration."""

        from_attributes = True
        json_encoders = {
            datetime: lambda v: v.isoformat()
        }


class WorkflowResponse(WorkflowBase):
    """Workflow model for API responses.

    Includes all workflow fields plus timestamps.
    Serialized according to the Blueprint response contract.
    """

    id: str = Field(
        ...,
        description="Workflow unique identifier"
    )

    created_at: datetime = Field(
        ...,
        description="Timestamp when workflow was created"
    )

    updated_at: datetime = Field(
        ...,
        description="Timestamp of last workflow update"
    )

    class Config:
        """Pydantic model configuration."""

        from_attributes = True
        json_encoders = {
            datetime: lambda v: v.isoformat()
        }
