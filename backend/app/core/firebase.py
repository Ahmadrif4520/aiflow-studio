"""Firebase initialization and management."""

import logging
import os
from typing import Optional

import firebase_admin
from firebase_admin import credentials, firestore

from app.config.settings import get_settings

logger = logging.getLogger(__name__)


class FirebaseService:
    """Firebase service for managing Firebase connections.
    
    Requires a service account JSON file for authentication.
    Application Default Credentials (ADC) are not supported.
    """
    
    _instance: Optional['FirebaseService'] = None
    _app: Optional[firebase_admin.App] = None
    _db: Optional[firestore.Client] = None
    _initialized: bool = False
    _project_id: str = ""
    
    def __new__(cls) -> 'FirebaseService':
        """Singleton pattern for Firebase service."""
        if cls._instance is None:
            cls._instance = super().__new__(cls)
        return cls._instance
    
    def initialize(self) -> bool:
        """Initialize Firebase connection using service account.
        
        Requires:
            - FIREBASE_PROJECT_ID in environment
            - FIREBASE_CREDENTIAL_PATH pointing to service account JSON
        
        Returns:
            bool: True if initialization successful, False otherwise.
        """
        if self._initialized:
            return True
        
        settings = get_settings()
        self._project_id = settings.FIREBASE_PROJECT_ID
        
        # Validate required configuration
        if not settings.FIREBASE_PROJECT_ID:
            logger.warning("[Firebase] FIREBASE_PROJECT_ID not set - service disabled")
            return False
        
        if not settings.FIREBASE_CREDENTIAL_PATH:
            logger.warning("[Firebase] FIREBASE_CREDENTIAL_PATH not set - service disabled")
            logger.warning("[Firebase] Set FIREBASE_CREDENTIAL_PATH to your service account JSON file")
            return False
        
        # Validate credential file exists
        if not os.path.exists(settings.FIREBASE_CREDENTIAL_PATH):
            logger.error(f"[Firebase] Credential file not found: {settings.FIREBASE_CREDENTIAL_PATH}")
            return False
        
        try:
            # Initialize Firebase Admin SDK with service account
            cred = credentials.Certificate(settings.FIREBASE_CREDENTIAL_PATH)
            self._app = firebase_admin.initialize_app(cred, {
                'projectId': settings.FIREBASE_PROJECT_ID
            })
            
            # Initialize Firestore client
            self._db = firestore.client()
            self._initialized = True
            
            logger.info(f"[Firebase] Initialized with project: {settings.FIREBASE_PROJECT_ID}")
            return True
            
        except ValueError as e:
            logger.error(f"[Firebase] Invalid credential file: {e}")
            self._initialized = False
            return False
        except Exception as e:
            logger.error(f"[Firebase] Initialization failed: {e}")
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
            dict: Status information including connection state and project details.
        """
        return {
            "service": "firebase",
            "status": "ready" if self._initialized else "unavailable",
            "project_id": self._project_id or None,
            "has_credential": bool(get_settings().FIREBASE_CREDENTIAL_PATH)
        }


# Global Firebase service instance
firebase_service = FirebaseService()
