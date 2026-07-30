"""Health check API endpoints."""

from fastapi import APIRouter

from app.config.settings import get_settings
from app.core.firebase import firebase_service
from app.core.cloudinary_service import cloudinary_service

router = APIRouter()


@router.get("/health")
async def health_check():
    """Health check endpoint.
    
    Returns:
        dict: Health status information.
    """
    settings = get_settings()
    
    return {
        "status": "ok",
        "version": settings.APP_VERSION,
        "services": {
            "firebase": firebase_service.get_status(),
            "cloudinary": cloudinary_service.get_status()
        }
    }
