"""Cloudinary service for file storage management."""

import hashlib
import hmac
import logging
import time
from typing import Optional

import httpx

from app.config.settings import get_settings

logger = logging.getLogger(__name__)


class CloudinaryService:
    """Cloudinary service for managing file uploads and storage."""
    
    _instance: Optional['CloudinaryService'] = None
    _initialized: bool = False
    _connected: bool = False
    
    def __new__(cls) -> 'CloudinaryService':
        """Singleton pattern for Cloudinary service."""
        if cls._instance is None:
            cls._instance = super().__new__(cls)
        return cls._instance
    
    def initialize(self) -> bool:
        """Initialize Cloudinary connection.
        
        Returns:
            bool: True if initialization successful, False otherwise.
        """
        if self._initialized:
            return True
        
        try:
            settings = get_settings()
            
            if not all([
                settings.CLOUDINARY_CLOUD_NAME,
                settings.CLOUDINARY_API_KEY,
                settings.CLOUDINARY_API_SECRET
            ]):
                logger.warning("Cloudinary credentials not fully configured.")
                return False
            
            self._initialized = True
            logger.info("Cloudinary configuration loaded successfully.")
            return True
            
        except Exception as e:
            logger.error(f"Failed to initialize Cloudinary: {e}")
            return False
    
    async def test_connection(self) -> bool:
        """Test Cloudinary connection.
        
        Returns:
            bool: True if connection successful, False otherwise.
        """
        if not self._initialized:
            return False
        
        try:
            settings = get_settings()
            
            # Generate signature for authentication test
            timestamp = str(int(time.time()))
            params_to_sign = f"timestamp={timestamp}{settings.CLOUDINARY_API_SECRET}"
            signature = hashlib.sha1(params_to_sign.encode()).hexdigest()
            
            # Test with a simple API call
            async with httpx.AsyncClient() as client:
                response = await client.get(
                    f"https://api.cloudinary.com/v1_1/{settings.CLOUDINARY_CLOUD_NAME}/resources/image",
                    auth=(settings.CLOUDINARY_API_KEY, settings.CLOUDINARY_API_SECRET),
                    timeout=10.0
                )
                
                self._connected = response.status_code == 200
                return self._connected
                
        except Exception as e:
            logger.error(f"Cloudinary connection test failed: {e}")
            self._connected = False
            return False
    
    @property
    def is_initialized(self) -> bool:
        """Check if Cloudinary is initialized."""
        return self._initialized
    
    @property
    def is_connected(self) -> bool:
        """Check if Cloudinary is connected."""
        return self._connected
    
    def get_status(self) -> dict:
        """Get Cloudinary connection status.
        
        Returns:
            dict: Status information including connection state.
        """
        settings = get_settings()
        return {
            "service": "Cloudinary",
            "status": "connected" if self._connected else "disconnected",
            "cloud_name": settings.CLOUDINARY_CLOUD_NAME or "Not configured"
        }


# Global Cloudinary service instance
cloudinary_service = CloudinaryService()
