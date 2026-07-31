"""Project dependencies for FastAPI endpoints.

Provides dependency functions that extract the current project
from request.state.current_project (populated by ProjectMiddleware).

This module does NOT:
- Access Firestore directly
- Use ProjectRepository
- Create ProjectService instances
- Perform project loading or authorization checks

It only reads request.state.current_project and provides
type-safe access for endpoint handlers.

Usage:
    from app.dependencies.project import get_current_project, get_optional_project

    @router.get("/api/projects/{project_id}")
    async def get_project(project: ProjectInDB = Depends(get_current_project)):
        return {"id": project.id, "name": project.name}

    @router.get("/api/projects/{project_id}/optional")
    async def maybe_project(project: ProjectInDB | None = Depends(get_optional_project)):
        if project:
            return {"id": project.id}
        return {"message": "No project context"}
"""

import logging
from typing import Annotated

from fastapi import Depends, HTTPException, Request, status

from app.models.project import ProjectInDB

logger = logging.getLogger(__name__)


async def get_current_project(request: Request) -> ProjectInDB:
    """FastAPI dependency to get the current project from request context.

    Reads request.state.current_project set by ProjectMiddleware.
    Raises HTTP 404 if no project is present in the context.

    The project is already validated for ownership by the middleware,
    so no additional authorization checks are needed here.

    Args:
        request: FastAPI Request object.

    Returns:
        ProjectInDB: The current project.

    Raises:
        HTTPException: 404 if project is not in request context.
    """
    project: ProjectInDB | None = getattr(request.state, "current_project", None)

    if project is None:
        logger.warning("get_current_project called but no project in request.state")
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={
                "success": False,
                "error": {
                    "code": "PROJECT_NOT_FOUND",
                    "message": "Project not found."
                }
            }
        )

    return project


async def get_optional_project(request: Request) -> ProjectInDB | None:
    """FastAPI dependency to optionally get the current project.

    Reads request.state.current_project set by ProjectMiddleware.
    Returns None if no project is present (no error raised).

    Useful for endpoints that can operate with or without a
    project context (e.g., listing all projects vs. project-scoped).

    Args:
        request: FastAPI Request object.

    Returns:
        ProjectInDB | None: The current project or None.
    """
    project: ProjectInDB | None = getattr(request.state, "current_project", None)

    if project is None:
        logger.debug("get_optional_project: no project in request.state, returning None")

    return project


# Type aliases for concise dependency injection in endpoint signatures
CurrentProject = Annotated[ProjectInDB, Depends(get_current_project)]
OptionalProject = Annotated[ProjectInDB | None, Depends(get_optional_project)]
