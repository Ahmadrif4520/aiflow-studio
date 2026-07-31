"""User model for AIFlow Studio.

This module defines the User data model using Pydantic for validation
and serialization. Used across authentication, profile management,
and access control systems.

Firestore Collection: users
Document ID: Firebase UID
"""

from datetime import datetime
from enum import Enum
from typing import Optional

from pydantic import BaseModel, EmailStr, Field, field_validator


class UserRole(str, Enum):
    """User role enumeration.

    Defines the available roles for access control.

    Attributes:
        ADMIN: Full access to all resources.
        USER: Standard user access.
        VIEWER: Read-only access.
    """

    ADMIN = "admin"
    USER = "user"
    VIEWER = "viewer"


class UserStatus(str, Enum):
    """User status enumeration.

    Defines the possible states of a user account.

    Attributes:
        ACTIVE: Account is active and usable.
        INACTIVE: Account is deactivated.
        SUSPENDED: Account is suspended by admin.
        PENDING: Account awaiting verification.
    """

    ACTIVE = "active"
    INACTIVE = "inactive"
    SUSPENDED = "suspended"
    PENDING = "pending"


class UserBase(BaseModel):
    """Base User model with shared fields.

    Contains the core user fields used across creation and read models.
    All fields have sensible defaults and validation rules.
    """

    uid: str = Field(
        ...,
        min_length=1,
        max_length=128,
        description="Unique identifier from Firebase Authentication"
    )

    email: EmailStr = Field(
        ...,
        description="User email address from Firebase Authentication"
    )

    display_name: Optional[str] = Field(
        default=None,
        max_length=256,
        description="User display name"
    )

    photo_url: Optional[str] = Field(
        default=None,
        max_length=2048,
        description="URL to user profile photo"
    )

    role: UserRole = Field(
        default=UserRole.USER,
        description="User role for access control"
    )

    status: UserStatus = Field(
        default=UserStatus.ACTIVE,
        description="Current account status"
    )

    @field_validator("display_name")
    @classmethod
    def validate_display_name(cls, v: Optional[str]) -> Optional[str]:
        """Validate and clean display name.

        Strips whitespace and returns None if empty.

        Args:
            v: The display name value to validate.

        Returns:
            Optional[str]: Cleaned display name or None.
        """
        if v is not None:
            v = v.strip()
            if not v:
                return None
        return v

    @field_validator("photo_url")
    @classmethod
    def validate_photo_url(cls, v: Optional[str]) -> Optional[str]:
        """Validate photo URL format.

        Ensures URL starts with http:// or https:// if provided.

        Args:
            v: The photo URL value to validate.

        Returns:
            Optional[str]: Validated URL or None.

        Raises:
            ValueError: If URL format is invalid.
        """
        if v is not None:
            v = v.strip()
            if not v:
                return None
            if not v.startswith(("http://", "https://")):
                raise ValueError("Photo URL must start with http:// or https://")
        return v


class UserCreate(UserBase):
    """Model for creating a new user.

    Inherits all fields from UserBase.
    Used when registering a new user after Firebase Authentication.
    Document ID in Firestore will be the uid field.
    """

    pass


class UserUpdate(BaseModel):
    """Model for updating user information.

    All fields are optional to support partial updates.
    Only provided fields will be persisted.
    """

    display_name: Optional[str] = Field(
        default=None,
        max_length=256,
        description="User display name"
    )

    photo_url: Optional[str] = Field(
        default=None,
        max_length=2048,
        description="URL to user profile photo"
    )

    role: Optional[UserRole] = Field(
        default=None,
        description="User role for access control"
    )

    status: Optional[UserStatus] = Field(
        default=None,
        description="Current account status"
    )

    @field_validator("display_name")
    @classmethod
    def validate_display_name(cls, v: Optional[str]) -> Optional[str]:
        """Validate and clean display name."""
        if v is not None:
            v = v.strip()
            if not v:
                return None
        return v

    @field_validator("photo_url")
    @classmethod
    def validate_photo_url(cls, v: Optional[str]) -> Optional[str]:
        """Validate photo URL format."""
        if v is not None:
            v = v.strip()
            if not v:
                return None
            if not v.startswith(("http://", "https://")):
                raise ValueError("Photo URL must start with http:// or https://")
        return v


class UserInDB(UserBase):
    """User model as stored in Firestore.

    Extends UserBase with database-specific fields.
    Maps directly to Firestore document structure.
    """

    created_at: datetime = Field(
        default_factory=datetime.utcnow,
        description="Timestamp when user document was created"
    )

    updated_at: datetime = Field(
        default_factory=datetime.utcnow,
        description="Timestamp of last document update"
    )

    last_login: Optional[datetime] = Field(
        default=None,
        description="Timestamp of last successful authentication"
    )

    class Config:
        """Pydantic model configuration."""

        from_attributes = True
        json_encoders = {
            datetime: lambda v: v.isoformat()
        }


class UserResponse(UserBase):
    """User model for API responses.

    Includes all user fields plus timestamps.
    Serialized according to the Blueprint response contract.
    """

    created_at: datetime = Field(
        ...,
        description="Timestamp when user was created"
    )

    updated_at: datetime = Field(
        ...,
        description="Timestamp of last update"
    )

    last_login: Optional[datetime] = Field(
        default=None,
        description="Timestamp of last successful login"
    )

    class Config:
        """Pydantic model configuration."""

        from_attributes = True
        json_encoders = {
            datetime: lambda v: v.isoformat()
        }
