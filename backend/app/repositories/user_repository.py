"""User repository for Firestore operations.

Provides data access methods for the 'users' collection in Firestore.
All operations use Firebase UID as the document ID.

Firestore Collection: users
Document ID: Firebase UID
"""

import logging
from datetime import datetime
from typing import Optional

from google.cloud.firestore_v1.base_document import DocumentSnapshot

from app.core.firebase import firebase_service
from app.models.user import UserCreate, UserInDB, UserUpdate

logger = logging.getLogger(__name__)

COLLECTION_NAME = "users"


class UserRepository:
    """Repository for user data in Firestore.

    Handles all CRUD operations for the users collection.
    Uses the firebase_service singleton for Firestore client access.

    Attributes:
        _collection: Reference to the Firestore 'users' collection.
    """

    def __init__(self) -> None:
        """Initialize UserRepository.

        Raises:
            RuntimeError: If Firebase is not initialized.
        """
        db = firebase_service.db
        if db is None:
            raise RuntimeError(
                "Firestore client not available. "
                "Ensure Firebase is initialized before creating UserRepository."
            )
        self._collection = db.collection(COLLECTION_NAME)

    async def get_by_uid(self, uid: str) -> Optional[UserInDB]:
        """Retrieve a user document by Firebase UID.

        Args:
            uid: Firebase Authentication UID.

        Returns:
            Optional[UserInDB]: User model if found, None otherwise.

        Raises:
            Exception: If Firestore read operation fails.
        """
        try:
            doc_ref = self._collection.document(uid)
            doc: DocumentSnapshot = doc_ref.get()

            if not doc.exists:
                logger.debug(f"User not found: {uid}")
                return None

            data = doc.to_dict()
            if data is None:
                logger.warning(f"User document exists but has no data: {uid}")
                return None

            user = UserInDB(**data)
            logger.debug(f"User retrieved: {uid}")
            return user

        except Exception as e:
            logger.error(f"Failed to get user {uid}: {e}")
            raise

    async def create(self, user_data: UserCreate) -> UserInDB:
        """Create a new user document in Firestore.

        Uses Firebase UID as the document ID.

        Args:
            user_data: User creation data.

        Returns:
            UserInDB: The created user with timestamps.

        Raises:
            ValueError: If user with UID already exists.
            Exception: If Firestore write operation fails.
        """
        try:
            doc_ref = self._collection.document(user_data.uid)

            # Check if document already exists
            if doc_ref.get().exists:
                raise ValueError(f"User already exists: {user_data.uid}")

            now = datetime.utcnow()

            # Build document data
            user_dict = user_data.model_dump()
            user_dict["created_at"] = now
            user_dict["updated_at"] = now
            user_dict["last_login"] = None

            # Convert enum values to strings for Firestore
            user_dict["role"] = user_dict["role"].value
            user_dict["status"] = user_dict["status"].value

            # Write to Firestore
            doc_ref.set(user_dict)

            user = UserInDB(**user_data.model_dump(), created_at=now, updated_at=now)
            logger.info(f"User created: {user_data.uid}")
            return user

        except ValueError:
            raise
        except Exception as e:
            logger.error(f"Failed to create user {user_data.uid}: {e}")
            raise

    async def update(self, uid: str, update_data: UserUpdate) -> Optional[UserInDB]:
        """Update an existing user document in Firestore.

        Only updates fields that are provided (not None).

        Args:
            uid: Firebase Authentication UID.
            update_data: Fields to update.

        Returns:
            Optional[UserInDB]: Updated user if found, None otherwise.

        Raises:
            Exception: If Firestore write operation fails.
        """
        try:
            doc_ref = self._collection.document(uid)

            # Check if document exists
            if not doc_ref.get().exists:
                logger.warning(f"Cannot update non-existent user: {uid}")
                return None

            # Build update dict, excluding None values
            update_dict = update_data.model_dump(exclude_none=True)

            if not update_dict:
                logger.debug(f"No fields to update for user: {uid}")
                return await self.get_by_uid(uid)

            # Add updated timestamp
            update_dict["updated_at"] = datetime.utcnow()

            # Convert enum values to strings for Firestore
            if "role" in update_dict:
                update_dict["role"] = update_dict["role"].value
            if "status" in update_dict:
                update_dict["status"] = update_dict["status"].value

            # Update Firestore document
            doc_ref.update(update_dict)

            logger.info(f"User updated: {uid}")
            return await self.get_by_uid(uid)

        except Exception as e:
            logger.error(f"Failed to update user {uid}: {e}")
            raise

    async def exists(self, uid: str) -> bool:
        """Check if a user document exists in Firestore.

        Args:
            uid: Firebase Authentication UID.

        Returns:
            bool: True if user exists, False otherwise.

        Raises:
            Exception: If Firestore read operation fails.
        """
        try:
            doc_ref = self._collection.document(uid)
            doc: DocumentSnapshot = doc_ref.get()

            exists = doc.exists
            logger.debug(f"User exists check ({uid}): {exists}")
            return exists

        except Exception as e:
            logger.error(f"Failed to check user existence {uid}: {e}")
            raise

    async def update_last_login(self, uid: str) -> None:
        """Update the last_login timestamp for a user.

        Args:
            uid: Firebase Authentication UID.

        Raises:
            Exception: If Firestore write operation fails.
        """
        try:
            doc_ref = self._collection.document(uid)

            # Only update if document exists
            if not doc_ref.get().exists:
                logger.warning(f"Cannot update last_login for non-existent user: {uid}")
                return

            doc_ref.update({
                "last_login": datetime.utcnow(),
                "updated_at": datetime.utcnow()
            })

            logger.debug(f"Last login updated: {uid}")

        except Exception as e:
            logger.error(f"Failed to update last_login for {uid}: {e}")
            raise
