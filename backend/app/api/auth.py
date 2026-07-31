"""Authentication API endpoints for AIFlow Studio.

Provides HTTP routes for authentication operations:
- GET /api/auth/me    - Get current user profile
- GET /api/auth/check - Check authentication status
- POST /api/auth/logout - Logout user (revoke refresh tokens)

All endpoints follow the Blueprint response format:
    Success: {"success": true, "data": {}, "message": "OK"}
    Error:   {"success": false, "error": {"code": "", "message": ""}}
"""

import logging
from datetime import datetime

from fastapi import APIRouter, HTTPException, status
from firebase_admin import auth as firebase_auth

from app.dependencies.auth import CurrentUser, OptionalUser
from app.models.user import UserInDB

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/auth", tags=["Authentication"])


def _user_to_response(user: UserInDB) -> dict:
    """Convert UserInDB to API response data.

    Args:
        user: User model from database.

    Returns:
        dict: User data formatted for API response.
    """
    return {
        "uid": user.uid,
        "email": user.email,
        "display_name": user.display_name,
        "photo_url": user.photo_url,
        "role": user.role.value,
        "status": user.status.value,
        "created_at": user.created_at.isoformat() if user.created_at else None,
        "updated_at": user.updated_at.isoformat() if user.updated_at else None,
        "last_login": user.last_login.isoformat() if user.last_login else None,
    }


@router.get("/me")
async def get_me(current_user: CurrentUser) -> dict:
    """Get current authenticated user's profile.

    Requires valid authentication token in Authorization header.

    Args:
        current_user: Authenticated user from dependency injection.

    Returns:
        dict: Success response with user profile data.
    """
    logger.info(f"Profile requested by user: {current_user.uid}")

    return {
        "success": True,
        "data": _user_to_response(current_user),
        "message": "OK"
    }


@router.get("/check")
async def check_auth(optional_user: OptionalUser) -> dict:
    """Check if the current request is authenticated.

    Does not require authentication. Returns user data if
    authenticated, or null if not.

    Args:
        optional_user: Optional authenticated user from dependency injection.

    Returns:
        dict: Success response with authentication status and optional user data.
    """
    if optional_user is not None:
        logger.debug(f"Auth check: authenticated ({optional_user.uid})")
        return {
            "success": True,
            "data": {
                "authenticated": True,
                "user": _user_to_response(optional_user)
            },
            "message": "OK"
        }

    logger.debug("Auth check: not authenticated")
    return {
        "success": True,
        "data": {
            "authenticated": False,
            "user": None
        },
        "message": "OK"
    }


@router.post("/logout")
async def logout(current_user: CurrentUser) -> dict:
    """Logout the current user.

    Revokes the user's Firebase refresh tokens. The client should
    also clear the ID token from local storage.

    Args:
        current_user: Authenticated user from dependency injection.

    Returns:
        dict: Success response confirming logout.

    Raises:
        HTTPException: 500 if token revocation fails.
    """
    try:
        # Revoke all refresh tokens for the user
        firebase_auth.revoke_refresh_tokens(current_user.uid)
        logger.info(f"User logged out, refresh tokens revoked: {current_user.uid}")

        return {
            "success": True,
            "data": {
                "uid": current_user.uid,
                "logged_out_at": datetime.utcnow().isoformat()
            },
            "message": "Logged out successfully."
        }

    except Exception as e:
        logger.error(f"Failed to revoke tokens for user {current_user.uid}: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail={
                "success": False,
                "error": {
                    "code": "LOGOUT_FAILED",
                    "message": "Failed to complete logout. Please try again."
                }
            }
        )
