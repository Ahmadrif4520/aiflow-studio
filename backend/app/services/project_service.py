"""Project service for AIFlow Studio.

Provides business logic for project management operations.
All database access is through ProjectRepository — no direct Firestore access.

Business Rules:
- All CRUD operations use ProjectRepository.
- Validations are performed in the Service Layer.
- User can only access projects they own.
- Authorization checks before any mutation.
"""

import logging
from typing import List

from app.models.project import ProjectCreate, ProjectInDB, ProjectUpdate
from app.repositories.project_repository import ProjectRepository

logger = logging.getLogger(__name__)


class ProjectServiceError(Exception):
    """Base exception for ProjectService errors."""

    def __init__(self, code: str, message: str) -> None:
        """Initialize ProjectServiceError.

        Args:
            code: Error code for API response.
            message: Human-readable error message.
        """
        self.code = code
        self.message = message
        super().__init__(message)


class ProjectNotFoundError(ProjectServiceError):
    """Raised when a project is not found."""

    pass


class ProjectAuthorizationError(ProjectServiceError):
    """Raised when a user is not authorized to access a project."""

    pass


class ProjectValidationError(ProjectServiceError):
    """Raised when project data fails validation."""

    pass


class ProjectService:
    """Business logic service for project management.

    Orchestrates project operations including creation, retrieval,
    updates, and deletion with ownership validation.

    Attributes:
        _project_repository: Repository for project data operations.
    """

    def __init__(self) -> None:
        """Initialize ProjectService.

        Raises:
            RuntimeError: If Firebase is not initialized.
        """
        self._project_repository = ProjectRepository()

    async def create_project(
        self, owner_uid: str, project_data: ProjectCreate
    ) -> ProjectInDB:
        """Create a new project.

        Sets the owner_uid from the authenticated user, ignoring
        any owner_uid value in the request data.

        Args:
            owner_uid: Firebase UID of the project owner (from auth).
            project_data: Project creation data.

        Returns:
            ProjectInDB: The created project.

        Raises:
            ProjectValidationError: If project data is invalid.
            ProjectServiceError: If creation fails.
        """
        try:
            # Enforce owner_uid from authenticated user
            validated_data = ProjectCreate(
                name=project_data.name,
                description=project_data.description,
                owner_uid=owner_uid,
                visibility=project_data.visibility,
                status=project_data.status
            )

            project = await self._project_repository.create(validated_data)
            logger.info(f"Project created: {project.id} by user: {owner_uid}")
            return project

        except ValueError as e:
            logger.warning(f"Project validation failed: {e}")
            raise ProjectValidationError(
                code="PROJECT_VALIDATION_ERROR",
                message=str(e)
            )
        except Exception as e:
            logger.error(f"Failed to create project: {e}")
            raise ProjectServiceError(
                code="PROJECT_CREATION_FAILED",
                message="Failed to create project."
            )

    async def get_project(self, project_id: str, owner_uid: str) -> ProjectInDB:
        """Get a project by ID with ownership validation.

        Args:
            project_id: Firestore document ID.
            owner_uid: Firebase UID of the requesting user.

        Returns:
            ProjectInDB: The project data.

        Raises:
            ProjectNotFoundError: If project does not exist.
            ProjectAuthorizationError: If user is not the owner.
            ProjectServiceError: If retrieval fails.
        """
        try:
            project = await self._project_repository.get_by_id(project_id)

            if project is None:
                logger.warning(f"Project not found: {project_id}")
                raise ProjectNotFoundError(
                    code="PROJECT_NOT_FOUND",
                    message="Project not found."
                )

            # Validate ownership
            if project.owner_uid != owner_uid:
                logger.warning(
                    f"Authorization denied: user {owner_uid} "
                    f"cannot access project {project_id}"
                )
                raise ProjectAuthorizationError(
                    code="PROJECT_ACCESS_DENIED",
                    message="You do not have access to this project."
                )

            logger.debug(f"Project retrieved: {project_id}")
            return project

        except (ProjectNotFoundError, ProjectAuthorizationError):
            raise
        except Exception as e:
            logger.error(f"Failed to get project {project_id}: {e}")
            raise ProjectServiceError(
                code="PROJECT_RETRIEVAL_FAILED",
                message="Failed to retrieve project."
            )

    async def update_project(
        self,
        project_id: str,
        owner_uid: str,
        update_data: ProjectUpdate
    ) -> ProjectInDB:
        """Update a project with ownership validation.

        Args:
            project_id: Firestore document ID.
            owner_uid: Firebase UID of the requesting user.
            update_data: Fields to update.

        Returns:
            ProjectInDB: The updated project.

        Raises:
            ProjectNotFoundError: If project does not exist.
            ProjectAuthorizationError: If user is not the owner.
            ProjectValidationError: If update data is invalid.
            ProjectServiceError: If update fails.
        """
        try:
            # First, verify project exists and user is owner
            existing_project = await self._project_repository.get_by_id(project_id)

            if existing_project is None:
                logger.warning(f"Project not found for update: {project_id}")
                raise ProjectNotFoundError(
                    code="PROJECT_NOT_FOUND",
                    message="Project not found."
                )

            if existing_project.owner_uid != owner_uid:
                logger.warning(
                    f"Authorization denied: user {owner_uid} "
                    f"cannot update project {project_id}"
                )
                raise ProjectAuthorizationError(
                    code="PROJECT_ACCESS_DENIED",
                    message="You do not have permission to update this project."
                )

            # Perform update
            updated_project = await self._project_repository.update(
                project_id, update_data
            )

            if updated_project is None:
                raise ProjectServiceError(
                    code="PROJECT_UPDATE_FAILED",
                    message="Failed to update project."
                )

            logger.info(f"Project updated: {project_id} by user: {owner_uid}")
            return updated_project

        except (ProjectNotFoundError, ProjectAuthorizationError, ProjectValidationError):
            raise
        except ProjectServiceError:
            raise
        except ValueError as e:
            logger.warning(f"Project update validation failed: {e}")
            raise ProjectValidationError(
                code="PROJECT_VALIDATION_ERROR",
                message=str(e)
            )
        except Exception as e:
            logger.error(f"Failed to update project {project_id}: {e}")
            raise ProjectServiceError(
                code="PROJECT_UPDATE_FAILED",
                message="Failed to update project."
            )

    async def delete_project(self, project_id: str, owner_uid: str) -> bool:
        """Delete a project with ownership validation.

        Args:
            project_id: Firestore document ID.
            owner_uid: Firebase UID of the requesting user.

        Returns:
            bool: True if project was deleted.

        Raises:
            ProjectNotFoundError: If project does not exist.
            ProjectAuthorizationError: If user is not the owner.
            ProjectServiceError: If deletion fails.
        """
        try:
            # First, verify project exists and user is owner
            existing_project = await self._project_repository.get_by_id(project_id)

            if existing_project is None:
                logger.warning(f"Project not found for deletion: {project_id}")
                raise ProjectNotFoundError(
                    code="PROJECT_NOT_FOUND",
                    message="Project not found."
                )

            if existing_project.owner_uid != owner_uid:
                logger.warning(
                    f"Authorization denied: user {owner_uid} "
                    f"cannot delete project {project_id}"
                )
                raise ProjectAuthorizationError(
                    code="PROJECT_ACCESS_DENIED",
                    message="You do not have permission to delete this project."
                )

            # Perform deletion
            deleted = await self._project_repository.delete(project_id)

            if not deleted:
                raise ProjectServiceError(
                    code="PROJECT_DELETION_FAILED",
                    message="Failed to delete project."
                )

            logger.info(f"Project deleted: {project_id} by user: {owner_uid}")
            return True

        except (ProjectNotFoundError, ProjectAuthorizationError):
            raise
        except ProjectServiceError:
            raise
        except Exception as e:
            logger.error(f"Failed to delete project {project_id}: {e}")
            raise ProjectServiceError(
                code="PROJECT_DELETION_FAILED",
                message="Failed to delete project."
            )

    async def list_projects(
        self,
        owner_uid: str,
        limit: int = 50,
        offset: int = 0
    ) -> List[ProjectInDB]:
        """List all projects owned by a user.

        Args:
            owner_uid: Firebase UID of the project owner.
            limit: Maximum number of projects to return (default: 50).
            offset: Number of projects to skip for pagination (default: 0).

        Returns:
            List[ProjectInDB]: List of projects owned by the user.

        Raises:
            ProjectServiceError: If listing fails.
        """
        try:
            projects = await self._project_repository.list_by_owner(
                owner_uid=owner_uid,
                limit=limit,
                offset=offset
            )

            logger.debug(
                f"Listed {len(projects)} projects for user: {owner_uid} "
                f"(limit={limit}, offset={offset})"
            )
            return projects

        except Exception as e:
            logger.error(f"Failed to list projects for user {owner_uid}: {e}")
            raise ProjectServiceError(
                code="PROJECT_LIST_FAILED",
                message="Failed to list projects."
            )
