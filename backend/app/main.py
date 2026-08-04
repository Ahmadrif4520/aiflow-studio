"""AIFlow Studio FastAPI Application."""

import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.config.settings import get_settings
from app.config.validator import validate_environment
from app.core.firebase import firebase_service
from app.core.cloudinary_service import cloudinary_service
from app.api.health import router as health_router
from app.api.auth import router as auth_router
from app.api.projects import router as projects_router
from app.api.workflows import router as workflows_router
from app.api.nodes import router as nodes_router
from app.api.edges import router as edges_router
from app.api.executions import router as executions_router
from app.middleware.auth import AuthMiddleware
from app.middleware.project import ProjectMiddleware
from app.middleware.workflow import WorkflowMiddleware
from app.middleware.node import NodeMiddleware
from app.middleware.edge import EdgeMiddleware

# Configure logging with clean format
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    datefmt="%H:%M:%S"
)
logger = logging.getLogger(__name__)


def print_startup_banner(settings, firebase_status: str, cloudinary_status: str) -> None:
    """Print formatted startup banner with service status."""
    banner = f"""
{'=' * 60}
  AIFlow Studio
  Version: {settings.APP_VERSION}
{'=' * 60}
  
  Services:
    Firebase:    {firebase_status}
    Cloudinary:  {cloudinary_status}
  
  Server:
    Host:        0.0.0.0
    Port:        {settings.PORT}
    URL:         http://localhost:{settings.PORT}
    API Docs:    http://localhost:{settings.PORT}/docs
  
{'=' * 60}
"""
    print(banner)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application lifespan events."""
    settings = get_settings()
    
    # Validate environment
    validation = validate_environment()
    
    # Log warnings if any
    if validation["warnings"]:
        logger.warning("=" * 50)
        logger.warning("ENVIRONMENT WARNINGS:")
        for warning in validation["warnings"]:
            logger.warning(f"  ⚠  {warning}")
        logger.warning("=" * 50)
    
    # Initialize Firebase
    firebase_ok = firebase_service.initialize()
    firebase_status = "✓ ready" if firebase_ok else "✗ unavailable"
    
    # Initialize Cloudinary
    cloudinary_ok = cloudinary_service.initialize()
    cloudinary_status = "✓ ready" if cloudinary_ok else "✗ unavailable"
    
    # Print startup banner
    print_startup_banner(settings, firebase_status, cloudinary_status)
    
    yield
    
    # Shutdown
    logger.info("Shutting down AIFlow Studio...")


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
	
    # Authentication middleware
    app.add_middleware(AuthMiddleware)

    # Project middleware
    app.add_middleware(ProjectMiddleware)
    
    # Workflow context
    app.add_middleware(WorkflowMiddleware)

    # Node context
    app.add_middleware(NodeMiddleware)

    # Edge Management
    app.add_middleware(EdgeMiddleware)
    
    # Include routers
    app.include_router(health_router, prefix="/api", tags=["Health"])
    app.include_router(auth_router)
    app.include_router(projects_router)
    app.include_router(workflows_router) 
    app.include_router(nodes_router) 
    app.include_router(edges_router)
    app.include_router(executions_router)  
    return app


# Create application instance
app = create_app()
