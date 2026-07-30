"""Environment variable validation for AIFlow Studio."""

import logging
from dataclasses import dataclass
from typing import Optional

from app.config.settings import get_settings

logger = logging.getLogger(__name__)


@dataclass
class EnvVar:
    """Environment variable definition."""
    name: str
    required: bool
    service: str
    description: str


# Define all environment variables
ENV_VARS = [
    # Application
    EnvVar(
        name="PORT",
        required=False,
        service="Application",
        description="Server port (default: 8000)"
    ),
    
    # Firebase
    EnvVar(
        name="FIREBASE_PROJECT_ID",
        required=False,
        service="Firebase",
        description="Firebase project ID"
    ),
    EnvVar(
        name="FIREBASE_CREDENTIAL_PATH",
        required=False,
        service="Firebase",
        description="Path to Firebase service account JSON"
    ),
    
    # Cloudinary
    EnvVar(
        name="CLOUDINARY_CLOUD_NAME",
        required=False,
        service="Cloudinary",
        description="Cloudinary cloud name"
    ),
    EnvVar(
        name="CLOUDINARY_API_KEY",
        required=False,
        service="Cloudinary",
        description="Cloudinary API key"
    ),
    EnvVar(
        name="CLOUDINARY_API_SECRET",
        required=False,
        service="Cloudinary",
        description="Cloudinary API secret"
    ),
]


def validate_environment() -> dict:
    """Validate environment variables and return summary.
    
    Returns:
        dict: Validation results with warnings and service readiness.
    """
    settings = get_settings()
    warnings = []
    
    # Check Firebase configuration
    firebase_vars_present = all([
        settings.FIREBASE_PROJECT_ID,
        settings.FIREBASE_CREDENTIAL_PATH
    ])
    
    if not firebase_vars_present:
        missing = []
        if not settings.FIREBASE_PROJECT_ID:
            missing.append("FIREBASE_PROJECT_ID")
        if not settings.FIREBASE_CREDENTIAL_PATH:
            missing.append("FIREBASE_CREDENTIAL_PATH")
        warnings.append(f"Firebase: Missing {', '.join(missing)}")
    
    # Check Cloudinary configuration
    cloudinary_vars_present = all([
        settings.CLOUDINARY_CLOUD_NAME,
        settings.CLOUDINARY_API_KEY,
        settings.CLOUDINARY_API_SECRET
    ])
    
    if not cloudinary_vars_present:
        missing = []
        if not settings.CLOUDINARY_CLOUD_NAME:
            missing.append("CLOUDINARY_CLOUD_NAME")
        if not settings.CLOUDINARY_API_KEY:
            missing.append("CLOUDINARY_API_KEY")
        if not settings.CLOUDINARY_API_SECRET:
            missing.append("CLOUDINARY_API_SECRET")
        warnings.append(f"Cloudinary: Missing {', '.join(missing)}")
    
    return {
        "firebase_ready": firebase_vars_present,
        "cloudinary_ready": cloudinary_vars_present,
        "warnings": warnings
    }


def log_environment_status() -> None:
    """Log environment variable status at startup."""
    validation = validate_environment()
    
    if validation["warnings"]:
        logger.warning("=" * 50)
        logger.warning("ENVIRONMENT WARNINGS:")
        for warning in validation["warnings"]:
            logger.warning(f"  ⚠ {warning}")
        logger.warning("=" * 50)
