"""Execution model for AIFlow Studio.

This module defines the Execution data model using Pydantic for validation
and serialization. An execution represents a single run of a workflow.
A workflow can have multiple executions over time.

Firestore Collection: executions
Document ID: Auto-generated Firestore ID
"""

from datetime import datetime
from enum import Enum
from typing import Optional

from pydantic import BaseModel, Field, field_validator


class ExecutionStatus(str, Enum):
    """Execution status enumeration.

    Defines the lifecycle state of a workflow execution.

    Attributes:
        PENDING: Execution is queued and waiting to start.
        RUNNING: Execution is currently running.
        COMPLETED: Execution finished successfully.
        FAILED: Execution failed with an error.
        CANCELLED: Execution was cancelled by the user.
    """

    PENDING = "pending"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"


class ExecutionBase(BaseModel):
    """Base Execution model with shared fields.

    Contains the core execution fields used across creation and read models.
    All fields have sensible defaults and validation rules.
    """

    workflow_id: str = Field(
        ...,
        min_length=1,
        max_length=128,
        description="Firestore document ID of the workflow being executed"
    )

    project_id: str = Field(
        ...,
        min_length=1,
        max_length=128,
        description="Firestore document ID of the parent project"
    )

    status: ExecutionStatus = Field(
        default=ExecutionStatus.PENDING,
        description="Current execution status"
    )

    started_at: Optional[datetime] = Field(
        default=None,
        description="Timestamp when execution started"
    )

    finished_at: Optional[datetime] = Field(
        default=None,
        description="Timestamp when execution finished"
    )

    duration_ms: Optional[int] = Field(
        default=None,
        ge=0,
        description="Execution duration in milliseconds"
    )

    triggered_by: str = Field(
        ...,
        min_length=1,
        max_length=128,
        description="UID of the user who triggered the execution"
    )

    error_message: Optional[str] = Field(
        default=None,
        max_length=8192,
        description="Error message if execution failed"
    )

    @field_validator("error_message")
    @classmethod
    def validate_error_message(cls, v: Optional[str]) -> Optional[str]:
        """Validate and clean error message.

        Strips whitespace and returns None if empty.

        Args:
            v: The error message value to validate.

        Returns:
            Optional[str]: Cleaned error message or None.
        """
        if v is not None:
            v = v.strip()
            if not v:
                return None
        return v


class ExecutionCreate(ExecutionBase):
    """Model for creating a new execution.

    Inherits all fields from ExecutionBase.
    The 'id' field is NOT included — Firestore generates it automatically.
    Typically created with status PENDING.
    """

    pass


class ExecutionUpdate(BaseModel):
    """Model for updating execution information.

    All fields are optional to support partial updates.
    Only provided fields will be persisted.
    The 'workflow_id', 'project_id', and 'triggered_by'
    fields cannot be changed via update.
    """

    status: Optional[ExecutionStatus] = Field(
        default=None,
        description="Execution status"
    )

    started_at: Optional[datetime] = Field(
        default=None,
        description="Timestamp when execution started"
    )

    finished_at: Optional[datetime] = Field(
        default=None,
        description="Timestamp when execution finished"
    )

    duration_ms: Optional[int] = Field(
        default=None,
        ge=0,
        description="Execution duration in milliseconds"
    )

    error_message: Optional[str] = Field(
        default=None,
        max_length=8192,
        description="Error message if execution failed"
    )

    @field_validator("error_message")
    @classmethod
    def validate_error_message(cls, v: Optional[str]) -> Optional[str]:
        """Validate and clean error message."""
        if v is not None:
            v = v.strip()
            if not v:
                return None
        return v


class ExecutionInDB(ExecutionBase):
    """Execution model as stored in Firestore.

    Extends ExecutionBase with database-specific fields.
    Maps directly to Firestore document structure.
    """

    id: str = Field(
        ...,
        description="Firestore document ID (auto-generated)"
    )

    created_at: datetime = Field(
        default_factory=datetime.utcnow,
        description="Timestamp when execution record was created"
    )

    updated_at: datetime = Field(
        default_factory=datetime.utcnow,
        description="Timestamp of last execution record update"
    )

    class Config:
        """Pydantic model configuration."""

        from_attributes = True
        json_encoders = {
            datetime: lambda v: v.isoformat()
        }


class ExecutionResponse(ExecutionBase):
    """Execution model for API responses.

    Includes all execution fields plus timestamps.
    Serialized according to the Blueprint response contract.
    """

    id: str = Field(
        ...,
        description="Execution unique identifier"
    )

    created_at: datetime = Field(
        ...,
        description="Timestamp when execution record was created"
    )

    updated_at: datetime = Field(
        ...,
        description="Timestamp of last execution record update"
    )

    class Config:
        """Pydantic model configuration."""

        from_attributes = True
        json_encoders = {
            datetime: lambda v: v.isoformat()
        }
