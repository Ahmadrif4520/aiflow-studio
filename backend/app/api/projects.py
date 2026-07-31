"""Project API endpoints for AIFlow Studio.

Provides REST API for project management:
- GET    /api/projects              - List all projects owned by user
- POST   /api/projects              - Create a new project
- GET    /api/projects/{project_id} - Get project details
- PATCH  /api/projects/{project_id} - Update project
- DELETE /api/projects/{project_id} - Delete project

All endpoints follow the Blueprint response format:
    Success: {"success": true, "data": {}, "message": "OK"}
    Error:   {"success": false, "error": {"code": "", "message": ""}}
"""

import logging

from fastapi import APIRouter, HTTPException, Query, status

from app.dependencies.auth import CurrentUser
from app.dependencies.project import CurrentProject
from app.models.project import ProjectCreate, ProjectInDB, ProjectUpdate
from app.models.user import UserInDB
from app.services.project_service import (
    ProjectAuthorizationError,
    ProjectNotFoundError,
    ProjectService,
    ProjectServiceError,
    ProjectValidationError,
)

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/projects", tags=["Projects"])


def _project_to_response(project: ProjectInDB) -> dict:
    """Convert ProjectInDB to API response data.

    Args:
        project: Project model from database.

    Returns:
        dict: Project data formatted for API response.
    """
    return {
        "id": project.id,
        "name": project.name,
        "description": project.description,
        "owner_uid": project.owner_uid,
        "visibility": project.visibility.value,
        "status": project.status.value,
        "created_at": project.created_at.isoformat() if project.created_at else None,
        "updated_at": project.updated_at.isoformat() if project.updated_at else None,
    }


@router.get("")
async def list_projects(
    current_user: CurrentUser,
    limit: int = Query(default=50, ge=1, le=100, description="Max results"),
    offset: int = Query(default=0, ge=0, description="Pagination offset"),
) -> dict:
    """List all projects owned by the current user.

    Args:
        current_user: Authenticated user from dependency injection.
        limit: Maximum number of projects to return (1-100).
        offset: Number of projects to skip for pagination.

    Returns:
        dict: Success response with list of projects.

    Raises:
        HTTPException: 500 if listing fails.
    """
    try:
        project_service = ProjectService()
        projects = await project_service.list_projects(
            owner_uid=current_user.uid,
            limit=limit,
            offset=offset
        )

        logger.info(f"Listed {len(projects)} projects for user: {current_user.uid}")

        return {
            "success": True,
            "data": [_project_to_response(p) for p in projects],
            "message": "OK"
        }

    except ProjectServiceError as e:
        logger.error(f"Failed to list projects: {e.code}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail={
                "success": False,
                "error": {
                    "code": e.code,
                    "message": e.message
                }
            }
        )

    except Exception as e:
        logger.error(f"Unexpected error listing projects: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail={
                "success": False,
                "error": {
                    "code": "INTERNAL_ERROR",
                    "message": "Failed to list projects."
                }
            }
        )


@router.post("", status_code=status.HTTP_201_CREATED)
async def create_project(
    current_user: CurrentUser,
    project_data: ProjectCreate,
) -> dict:
    """Create a new project.

    The owner_uid is set from the authenticated user, ignoring
    any owner_uid value in the request body.

    Args:
        current_user: Authenticated user from dependency injection.
        project_data: Project creation data from request body.

    Returns:
        dict: Success response with the created project.

    Raises:
        HTTPException: 400 if validation fails.
        HTTPException: 500 if creation fails.
    """
    try:
        project_service = ProjectService()
        project = await project_service.create_project(
            owner_uid=current_user.uid,
            project_data=project_data
        )

        logger.info(f"Project created: {project.id} by user: {current_user.uid}")

        return {
            "success": True,
            "data": _project_to_response(project),
            "message": "Project created successfully."
        }

    except ProjectValidationError as e:
        logger.warning(f"Project validation failed: {e.code}")
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail={
                "success": False,
                "error": {
                    "code": e.code,
                    "message": e.message
                }
            }
        )

    except ProjectServiceError as e:
        logger.error(f"Failed to create project: {e.code}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail={
                "success": False,
                "error": {
                    "code": e.code,
                    "message": e.message
                }
            }
        )

    except Exception as e:
        logger.error(f"Unexpected error creating project: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail={
                "success": False,
                "error": {
                    "code": "INTERNAL_ERROR",
                    "message": "Failed to create project."
                }
            }
        )


@router.get("/{project_id}")
async def get_project(
    current_project: CurrentProject,
) -> dict:
    """Get project details.

    The project is already loaded and ownership validated
    by ProjectMiddleware via CurrentProject dependency.

    Args:
        current_project: Project from dependency injection (already validated).

    Returns:
        dict: Success response with project details.
    """
    logger.debug(f"Project details requested: {current_project.id}")

    return {
        "success": True,
        "data": _project_to_response(current_project),
        "message": "OK"
    }


@router.patch("/{project_id}")
async def update_project(
    current_user: CurrentUser,
    current_project: CurrentProject,
    update_data: ProjectUpdate,
) -> dict:
    """Update a project.

    Only provided fields will be updated (partial update).
    Ownership is validated by both middleware and service.

    Args:
        current_user: Authenticated user from dependency injection.
        current_project: Project from dependency injection (already validated).
        update_data: Fields to update from request body.

    Returns:
        dict: Success response with the updated project.

    Raises:
        HTTPException: 400 if validation fails.
        HTTPException: 500 if update fails.
    """
    try:
        project_service = ProjectService()
        updated_project = await project_service.update_project(
            project_id=current_project.id,
            owner_uid=current_user.uid,
            update_data=update_data
        )

        logger.info(f"Project updated: {current_project.id} by user: {current_user.uid}")

        return {
            "success": True,
            "data": _project_to_response(updated_project),
            "message": "Project updated successfully."
        }

    except ProjectValidationError as e:
        logger.warning(f"Project update validation failed: {e.code}")
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail={
                "success": False,
                "error": {
                    "code": e.code,
                    "message": e.message
                }
            }
        )

    except ProjectServiceError as e:
        logger.error(f"Failed to update project: {e.code}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail={
                "success": False,
                "error": {
                    "code": e.code,
                    "message": e.message
                }
            }
        )

    except Exception as e:
        logger.error(f"Unexpected error updating project: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail={
                "success": False,
                "error": {
                    "code": "INTERNAL_ERROR",
                    "message": "Failed to update project."
                }
            }
        )


@router.delete("/{project_id}")
async def delete_project(
    current_user: CurrentUser,
    current_project: CurrentProject,
) -> dict:
    """Delete a project.

    Ownership is validated by both middleware and service.

    Args:
        current_user: Authenticated user from dependency injection.
        current_project: Project from dependency injection (already validated).

    Returns:
        dict: Success response confirming deletion.

    Raises:
        HTTPException: 500 if deletion fails.
    """
    try:
        project_service = ProjectService()
        await project_service.delete_project(
            project_id=current_project.id,
            owner_uid=current_user.uid
        )

        logger.info(f"Project deleted: {current_project.id} by user: {current_user.uid}")

        return {
            "success": True,
            "data": {
                "id": current_project.id,
                "deleted": True
            },
            "message": "Project deleted successfully."
        }

    except ProjectServiceError as e:
        logger.error(f"Failed to delete project: {e.code}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail={
                "success": False,
                "error": {
                    "code": e.code,
                    "message": e.message
                }
            }
        )

    except Exception as e:
        logger.error(f"Unexpected error deleting project: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail={
                "success": False,
                "error": {
                    "code": "INTERNAL_ERROR",
                    "message": "Failed to delete project."
                }
            }
        )
