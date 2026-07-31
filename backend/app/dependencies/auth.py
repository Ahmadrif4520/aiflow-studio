"""Authentication dependencies for FastAPI endpoints.

Provides dependency functions that extract the authenticated user
from request.state.current_user (populated by AuthMiddleware).

This module does NOT:
- Verify Firebase tokens
- Create AuthService instances
- Access Firestore or UserRepository
- Perform any authentication logic

It only reads request.state.current_user and provides
type-safe access for endpoint handlers.

Usage:
    from app.dependencies.auth import get_current_user, get_optional_user, get_current_admin

    @router.get("/protected")
    async def protected(user: UserInDB = Depends(get_current_user)):
        return {"uid": user.uid}

    @router.get("/admin-only")
    async def admin_only(user: UserInDB = Depends(get_current_admin)):
        return {"message": "admin access granted"}

    @router.get("/public-or-auth")
    async def flexible(user: UserInDB | None = Depends(get_optional_user)):
        return {"authenticated": user is not None}
"""

import logging
from typing import Annotated

from fastapi import Depends, HTTPException, Request, status

from app.models.user import UserInDB, UserRole

logger = logging.getLogger(__name__)


async def get_current_user(request: Request) -> UserInDB:
    """FastAPI dependency to get the current authenticated user.

    Reads request.state.current_user set by AuthMiddleware.
    Raises HTTP 401 if no user is present.

    Args:
        request: FastAPI Request object.

    Returns:
        UserInDB: The authenticated user.

    Raises:
        HTTPException: 401 if user is not authenticated.
    """
    user: UserInDB | None = getattr(request.state, "current_user", None)

    if user is None:
        logger.warning("get_current_user called but no user in request.state")
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail={
                "success": False,
                "error": {
                    "code": "NOT_AUTHENTICATED",
                    "message": "Authentication required."
                }
            },
            headers={"WWW-Authenticate": "Bearer"}
        )

    return user


async def get_optional_user(request: Request) -> UserInDB | None:
    """FastAPI dependency to optionally get the current user.

    Reads request.state.current_user set by AuthMiddleware.
    Returns None if no user is present (no error raised).

    Args:
        request: FastAPI Request object.

    Returns:
        UserInDB | None: The authenticated user or None.
    """
    user: UserInDB | None = getattr(request.state, "current_user", None)

    if user is None:
        logger.debug("get_optional_user: no user in request.state, returning None")

    return user


async def get_current_admin(request: Request) -> UserInDB:
    """FastAPI dependency to get the current user with admin role.

    Reads request.state.current_user set by AuthMiddleware.
    Raises HTTP 401 if not authenticated.
    Raises HTTP 403 if user does not have admin role.

    Args:
        request: FastAPI Request object.

    Returns:
        UserInDB: The authenticated admin user.

    Raises:
        HTTPException: 401 if user is not authenticated.
        HTTPException: 403 if user is not an admin.
    """
    user: UserInDB | None = getattr(request.state, "current_user", None)

    if user is None:
        logger.warning("get_current_admin called but no user in request.state")
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail={
                "success": False,
                "error": {
                    "code": "NOT_AUTHENTICATED",
                    "message": "Authentication required."
                }
            },
            headers={"WWW-Authenticate": "Bearer"}
        )

    if user.role != UserRole.ADMIN:
        logger.warning(f"Admin access denied for user: {user.uid} (role: {user.role.value})")
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail={
                "success": False,
                "error": {
                    "code": "INSUFFICIENT_PERMISSIONS",
                    "message": "Admin access required."
                }
            }
        )

    return user


# Type aliases for concise dependency injection in endpoint signatures
CurrentUser = Annotated[UserInDB, Depends(get_current_user)]
OptionalUser = Annotated[UserInDB | None, Depends(get_optional_user)]
CurrentAdmin = Annotated[UserInDB, Depends(get_current_admin)]
