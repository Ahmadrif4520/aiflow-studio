"""AIFlow Studio FastAPI Application."""

import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.config.settings import get_settings
from app.core.firebase import firebase_service
from app.core.cloudinary_service import cloudinary_service
from app.api.health import router as health_router

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s"
)
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application lifespan events."""
    # Startup
    logger.info("Starting AIFlow Studio Backend...")
    
    # Initialize Firebase
    firebase_initialized = firebase_service.initialize()
    if firebase_initialized:
        logger.info("Firebase: Connected")
    else:
        logger.warning("Firebase: Not connected")
    
    # Initialize Cloudinary
    cloudinary_initialized = cloudinary_service.initialize()
    if cloudinary_initialized:
        logger.info("Cloudinary: Configuration loaded")
    else:
        logger.warning("Cloudinary: Not configured")
    
    yield
    
    # Shutdown
    logger.info("Shutting down AIFlow Studio Backend...")


def create_app() -> FastAPI:
    """Create and configure FastAPI application.
    
    Returns:
        FastAPI: Configured FastAPI application.
    """
    settings = get_settings()
    
    app = FastAPI(
        title=settings.APP_NAME,
        version=settings.APP_VERSION,
        description="AIFlow Studio Backend API",
        lifespan=lifespan
    )
    
    # Configure CORS
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.CORS_ORIGINS,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    
    # Include routers
    app.include_router(health_router, prefix="/api", tags=["Health"])
    
    return app


# Create application instance
app = create_app()
