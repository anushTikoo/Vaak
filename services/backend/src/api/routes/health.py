from fastapi import APIRouter

from src.core.config import settings
from src.services.sarvam.client import sarvam_client

router = APIRouter(tags=["Health"])


@router.get("/health")
async def root_health():
    return {
        "status": "healthy",
        "service": "vaak-backend",
        "environment": settings.ENVIRONMENT,
    }


@router.get("/api/v1/health")
async def api_v1_health():
    return {
        "status": "healthy",
        "version": "v1",
        "integrations": {
            "sarvam": "configured"
            if sarvam_client.is_configured
            else "development_mock",
            "zepto_mcp": "ready",
            "database": "configured" if settings.DATABASE_URL else "unconfigured",
        },
    }
