"""Firebase initialization and management."""

import logging
from typing import Optional

import firebase_admin
from firebase_admin import credentials, firestore

from app.config.settings import get_settings

logger = logging.getLogger(__name__)


class FirebaseService:
    """Firebase service for managing Firebase connections."""
    
    _instance: Optional['FirebaseService'] = None
    _app: Optional[firebase_admin.App] = None
    _db: Optional[firestore.Client] = None
    _initialized: bool = False
    
    def __new__(cls) -> 'FirebaseService':
        """Singleton pattern for Firebase service."""
        if cls._instance is None:
            cls._instance = super().__new__(cls)
        return cls._instance
    
    def initialize(self) -> bool:
        """Initialize Firebase connection.
        
        Returns:
            bool: True if initialization successful, False otherwise.
        """
        if self._initialized:
            return True
        
        try:
            settings = get_settings()
            
            if not settings.FIREBASE_PROJECT_ID:
                logger.warning("FIREBASE_PROJECT_ID not set. Firebase disabled.")
                return False
            
            # Initialize Firebase Admin SDK
            if settings.FIREBASE_CREDENTIALS_PATH:
                cred = credentials.Certificate(settings.FIREBASE_CREDENTIALS_PATH)
                self._app = firebase_admin.initialize_app(cred)
            else:
                # Use default credentials (for cloud environments)
                self._app = firebase_admin.initialize_app(
                    options={'projectId': settings.FIREBASE_PROJECT_ID}
                )
            
            # Initialize Firestore
            self._db = firestore.client()
            self._initialized = True
            
            logger.info("Firebase initialized successfully.")
            return True
            
        except Exception as e:
            logger.error(f"Failed to initialize Firebase: {e}")
            self._initialized = False
            return False
    
    @property
    def is_initialized(self) -> bool:
        """Check if Firebase is initialized."""
        return self._initialized
    
    @property
    def db(self) -> Optional[firestore.Client]:
        """Get Firestore client."""
        return self._db
    
    def get_status(self) -> dict:
        """Get Firebase connection status.
        
        Returns:
            dict: Status information including connection state.
        """
        return {
            "service": "Firebase",
            "status": "connected" if self._initialized else "disconnected",
            "project_id": get_settings().FIREBASE_PROJECT_ID or "Not configured"
        }


# Global Firebase service instance
firebase_service = FirebaseService()
