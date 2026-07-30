"""Cloudinary service for file storage management."""

import logging
from typing import Optional

from app.config.settings import get_settings

logger = logging.getLogger(__name__)


class CloudinaryService:
    """Cloudinary service for managing file uploads and storage."""
    
    _instance: Optional['CloudinaryService'] = None
    _initialized: bool = False
    _cloud_name: str = ""
    
    def __new__(cls) -> 'CloudinaryService':
        """Singleton pattern for Cloudinary service."""
        if cls._instance is None:
            cls._instance = super().__new__(cls)
        return cls._instance
    
    def initialize(self) -> bool:
        """Initialize Cloudinary configuration.
        
        Validates that all required credentials are present.
        Does not make network calls during initialization.
        
        Returns:
            bool: True if configuration loaded successfully, False otherwise.
        """
        if self._initialized:
            return True
        
        settings = get_settings()
        self._cloud_name = settings.CLOUDINARY_CLOUD_NAME
        
        # Check for missing credentials
        missing = []
        if not settings.CLOUDINARY_CLOUD_NAME:
            missing.append("CLOUDINARY_CLOUD_NAME")
        if not settings.CLOUDINARY_API_KEY:
            missing.append("CLOUDINARY_API_KEY")
        if not settings.CLOUDINARY_API_SECRET:
            missing.append("CLOUDINARY_API_SECRET")
        
        if missing:
            logger.warning(f"[Cloudinary] Missing credentials: {', '.join(missing)} - service disabled")
            return False
        
        # All credentials present - configuration is ready
        self._initialized = True
        logger.info(f"[Cloudinary] Configuration loaded for cloud: {settings.CLOUDINARY_CLOUD_NAME}")
        return True
    
    @property
    def is_initialized(self) -> bool:
        """Check if Cloudinary is initialized."""
        return self._initialized
    
    def get_status(self) -> dict:
        """Get Cloudinary connection status.
        
        Returns:
            dict: Status information including configuration state.
        """
        return {
            "service": "cloudinary",
            "status": "ready" if self._initialized else "unavailable",
            "cloud_name": self._cloud_name or None,
            "is_configured": self._initialized
        }


# Global Cloudinary service instance
cloudinary_service = CloudinaryService()
