"""Project model for AIFlow Studio.

This module defines the Project data model using Pydantic for validation
and serialization. Projects are the top-level resource container in
AIFlow Studio. All other resources (workflows, chat, knowledge base, etc.)
belong to a project.

Firestore Collection: projects
Document ID: Auto-generated Firestore ID
"""

from datetime import datetime
from enum import Enum
from typing import Optional

from pydantic import BaseModel, Field, field_validator


class ProjectVisibility(str, Enum):
    """Project visibility enumeration.

    Controls who can access the project.

    Attributes:
        PRIVATE: Only the owner (and future members) can access.
        PUBLIC: Anyone with the link can view.
    """

    PRIVATE = "private"
    PUBLIC = "public"


class ProjectStatus(str, Enum):
    """Project status enumeration.

    Defines the lifecycle state of a project.

    Attributes:
        ACTIVE: Project is active and usable.
        ARCHIVED: Project is archived (read-only).
    """

    ACTIVE = "active"
    ARCHIVED = "archived"


class ProjectBase(BaseModel):
    """Base Project model with shared fields.

    Contains the core project fields used across creation and read models.
    All fields have sensible defaults and validation rules.
    """

    name: str = Field(
        ...,
        min_length=1,
        max_length=256,
        description="Project name"
    )

    description: Optional[str] = Field(
        default=None,
        max_length=4096,
        description="Project description"
    )

    owner_uid: str = Field(
        ...,
        min_length=1,
        max_length=128,
        description="Firebase UID of the project owner"
    )

    visibility: ProjectVisibility = Field(
        default=ProjectVisibility.PRIVATE,
        description="Project visibility setting"
    )

    status: ProjectStatus = Field(
        default=ProjectStatus.ACTIVE,
        description="Project lifecycle status"
    )

    @field_validator("name")
    @classmethod
    def validate_name(cls, v: str) -> str:
        """Validate and clean project name.

        Strips whitespace and ensures the name is not empty.

        Args:
            v: The project name value to validate.

        Returns:
            str: Cleaned project name.

        Raises:
            ValueError: If name is empty after stripping.
        """
        v = v.strip()
        if not v:
            raise ValueError("Project name cannot be empty")
        return v

    @field_validator("description")
    @classmethod
    def validate_description(cls, v: Optional[str]) -> Optional[str]:
        """Validate and clean project description.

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


class ProjectCreate(ProjectBase):
    """Model for creating a new project.

    Inherits all fields from ProjectBase.
    The 'id' field is NOT included — Firestore generates it automatically.
    The 'owner_uid' is required and typically set from the authenticated user.
    """

    pass


class ProjectUpdate(BaseModel):
    """Model for updating project information.

    All fields are optional to support partial updates.
    Only provided fields will be persisted.
    The 'owner_uid' field cannot be changed via update.
    """

    name: Optional[str] = Field(
        default=None,
        min_length=1,
        max_length=256,
        description="Project name"
    )

    description: Optional[str] = Field(
        default=None,
        max_length=4096,
        description="Project description"
    )

    visibility: Optional[ProjectVisibility] = Field(
        default=None,
        description="Project visibility setting"
    )

    status: Optional[ProjectStatus] = Field(
        default=None,
        description="Project lifecycle status"
    )

    @field_validator("name")
    @classmethod
    def validate_name(cls, v: Optional[str]) -> Optional[str]:
        """Validate and clean project name."""
        if v is not None:
            v = v.strip()
            if not v:
                raise ValueError("Project name cannot be empty")
        return v

    @field_validator("description")
    @classmethod
    def validate_description(cls, v: Optional[str]) -> Optional[str]:
        """Validate and clean project description."""
        if v is not None:
            v = v.strip()
            if not v:
                return None
        return v


class ProjectInDB(ProjectBase):
    """Project model as stored in Firestore.

    Extends ProjectBase with database-specific fields.
    Maps directly to Firestore document structure.
    """

    id: str = Field(
        ...,
        description="Firestore document ID (auto-generated)"
    )

    created_at: datetime = Field(
        default_factory=datetime.utcnow,
        description="Timestamp when project was created"
    )

    updated_at: datetime = Field(
        default_factory=datetime.utcnow,
        description="Timestamp of last project update"
    )

    class Config:
        """Pydantic model configuration."""

        from_attributes = True
        json_encoders = {
            datetime: lambda v: v.isoformat()
        }


class ProjectResponse(ProjectBase):
    """Project model for API responses.

    Includes all project fields plus timestamps.
    Serialized according to the Blueprint response contract.
    """

    id: str = Field(
        ...,
        description="Project unique identifier"
    )

    created_at: datetime = Field(
        ...,
        description="Timestamp when project was created"
    )

    updated_at: datetime = Field(
        ...,
        description="Timestamp of last project update"
    )

    class Config:
        """Pydantic model configuration."""

        from_attributes = True
        json_encoders = {
            datetime: lambda v: v.isoformat()
        }
