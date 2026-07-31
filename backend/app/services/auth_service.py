"""Authentication service for AIFlow Studio.

Provides business logic for authentication operations including
Firebase ID token verification and user profile management.

Uses UserRepository for Firestore operations.
Uses firebase_admin.auth for token verification.
"""

import logging
from typing import Optional

from firebase_admin import auth
from firebase_admin.auth import InvalidIdTokenError, ExpiredIdTokenError, RevokedIdTokenError

from app.core.firebase import firebase_service
from app.models.user import UserCreate, UserInDB, UserRole, UserStatus
from app.repositories.user_repository import UserRepository

logger = logging.getLogger(__name__)


class AuthServiceError(Exception):
    """Base exception for AuthService errors."""

    def __init__(self, code: str, message: str) -> None:
        """Initialize AuthServiceError.

        Args:
            code: Error code for API response.
            message: Human-readable error message.
        """
        self.code = code
        self.message = message
        super().__init__(message)


class TokenVerificationError(AuthServiceError):
    """Raised when Firebase ID token verification fails."""
    pass


class UserNotFoundError(AuthServiceError):
    """Raised when user is not found in Firestore."""
    pass


class AuthService:
    """Authentication business logic service.

    Orchestrates authentication flows including token verification,
    user creation, and profile management.

    Attributes:
        _user_repository: Repository for user data operations.
    """

    def __init__(self) -> None:
        """Initialize AuthService.

        Raises:
            RuntimeError: If Firebase is not initialized.
        """
        if not firebase_service.is_initialized:
            raise RuntimeError(
                "Firebase not initialized. "
                "AuthService requires Firebase to be initialized."
            )
        self._user_repository = UserRepository()

    async def verify_token(self, id_token: str) -> dict:
        """Verify a Firebase ID token.

        Validates the token signature, expiration, and revocation status.
        Returns the decoded token claims.

        Args:
            id_token: Firebase ID token from client.

        Returns:
            dict: Decoded token claims including 'uid', 'email', etc.

        Raises:
            TokenVerificationError: If token is invalid, expired, or revoked.
        """
        try:
            # Verify the ID token
            # check_revoked=True checks if the token has been revoked
            decoded_token = auth.verify_id_token(id_token, check_revoked=True)

            uid = decoded_token.get("uid")
            logger.info(f"Token verified for user: {uid}")

            return decoded_token

        except ExpiredIdTokenError:
            logger.warning("Token verification failed: token expired")
            raise TokenVerificationError(
                code="TOKEN_EXPIRED",
                message="The provided token has expired. Please sign in again."
            )
        except RevokedIdTokenError:
            logger.warning("Token verification failed: token revoked")
            raise TokenVerificationError(
                code="TOKEN_REVOKED",
                message="The provided token has been revoked. Please sign in again."
            )
        except InvalidIdTokenError as e:
            logger.warning(f"Token verification failed: invalid token - {e}")
            raise TokenVerificationError(
                code="TOKEN_INVALID",
                message="The provided token is invalid."
            )
        except Exception as e:
            logger.error(f"Token verification failed: unexpected error - {e}")
            raise TokenVerificationError(
                code="TOKEN_VERIFICATION_FAILED",
                message="Failed to verify authentication token."
            )

    async def get_or_create_user(self, id_token: str) -> UserInDB:
        """Get existing user or create new user from Firebase token.

        Verifies the token, then either retrieves the existing user
        from Firestore or creates a new user document.

        Args:
            id_token: Firebase ID token from client.

        Returns:
            UserInDB: The user profile from Firestore.

        Raises:
            TokenVerificationError: If token verification fails.
            AuthServiceError: If user creation fails.
        """
        # Verify token first
        decoded_token = await self.verify_token(id_token)

        uid = decoded_token.get("uid")
        email = decoded_token.get("email", "")
        display_name = decoded_token.get("name")
        photo_url = decoded_token.get("picture")

        if not uid:
            raise TokenVerificationError(
                code="TOKEN_INVALID",
                message="Token does not contain a valid user ID."
            )

        # Try to get existing user
        existing_user = await self._user_repository.get_by_uid(uid)

        if existing_user:
            # Update last login timestamp
            await self._user_repository.update_last_login(uid)
            logger.info(f"Existing user logged in: {uid}")
            return existing_user

        # Create new user
        try:
            user_data = UserCreate(
                uid=uid,
                email=email,
                display_name=display_name,
                photo_url=photo_url,
                role=UserRole.USER,
                status=UserStatus.ACTIVE
            )

            new_user = await self._user_repository.create(user_data)
            logger.info(f"New user created: {uid}")
            return new_user

        except ValueError as e:
            # User already exists (race condition)
            logger.warning(f"User creation race condition: {e}")
            user = await self._user_repository.get_by_uid(uid)
            if user is None:
                raise AuthServiceError(
                    code="USER_CREATION_FAILED",
                    message="Failed to create or retrieve user profile."
                )
            return user
        except Exception as e:
            logger.error(f"Failed to create user: {e}")
            raise AuthServiceError(
                code="USER_CREATION_FAILED",
                message="Failed to create user profile."
            )

    async def load_profile(self, uid: str) -> UserInDB:
        """Load user profile by UID.

        Args:
            uid: Firebase Authentication UID.

        Returns:
            UserInDB: The user profile from Firestore.

        Raises:
            UserNotFoundError: If user does not exist.
            AuthServiceError: If Firestore operation fails.
        """
        try:
            user = await self._user_repository.get_by_uid(uid)

            if user is None:
                logger.warning(f"Profile not found for user: {uid}")
                raise UserNotFoundError(
                    code="USER_NOT_FOUND",
                    message="User profile not found."
                )

            logger.debug(f"Profile loaded for user: {uid}")
            return user

        except UserNotFoundError:
            raise
        except Exception as e:
            logger.error(f"Failed to load profile for {uid}: {e}")
            raise AuthServiceError(
                code="PROFILE_LOAD_FAILED",
                message="Failed to load user profile."
            )

    async def update_last_login(self, uid: str) -> None:
        """Update the last login timestamp for a user.

        Args:
            uid: Firebase Authentication UID.

        Raises:
            UserNotFoundError: If user does not exist.
            AuthServiceError: If Firestore operation fails.
        """
        try:
            # Check if user exists first
            exists = await self._user_repository.exists(uid)

            if not exists:
                logger.warning(f"Cannot update last_login: user not found ({uid})")
                raise UserNotFoundError(
                    code="USER_NOT_FOUND",
                    message="User not found."
                )

            await self._user_repository.update_last_login(uid)
            logger.debug(f"Last login updated for user: {uid}")

        except UserNotFoundError:
            raise
        except Exception as e:
            logger.error(f"Failed to update last login for {uid}: {e}")
            raise AuthServiceError(
                code="UPDATE_FAILED",
                message="Failed to update last login timestamp."
            )
