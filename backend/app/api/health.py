from fastapi import APIRouter
from ..core.config import get_settings
from ..data.auth import earthdata_auth
from ..models.schemas import HealthResponse

router = APIRouter(tags=["Health"])


@router.get("/health", response_model=HealthResponse)
async def check_health() -> HealthResponse:
    """Return system operational status, NASA auth status, and Gemini availability."""
    settings = get_settings()
    gemini_status = (
        "available"
        if bool(settings.GEMINI_API_KEY and settings.GEMINI_API_KEY.strip())
        else "unavailable"
    )

    return HealthResponse(
        status="operational",
        auth=earthdata_auth.status,
        gemini=gemini_status,
        version="1.0.0",
    )
