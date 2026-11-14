from fastapi import APIRouter, HTTPException, status
from ..core.config import get_settings
from ..data.search import geojson_to_wkt, nisar_search
from ..models.schemas import (
    AvailabilityRequest,
    AvailabilityResponse,
    calculate_polygon_area_km2,
)

from ..services.registry import canonical_service_id, SERVICES

router = APIRouter(tags=["Availability"])


@router.post("/availability", response_model=AvailabilityResponse)
async def check_nisar_availability(
    request: AvailabilityRequest,
) -> AvailabilityResponse:
    """
    Check NISAR granule availability for the given service, AOI polygon, and date window.
    """
    # 1. Validate service existence
    canonical_service = canonical_service_id(request.service)
    if canonical_service not in SERVICES:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail={
                "error": "Unknown service",
                "code": "UNKNOWN_SERVICE",
                "detail_en": f"Service '{request.service}' is not recognized.",
                "detail_ar": f"الخدمة '{request.service}' غير معروفة.",
            },
        )

    # 2. Validate AOI size
    try:
        poly = request.aoi.to_shapely()
        area_km2 = calculate_polygon_area_km2(poly)
        max_allowed = get_settings().MAX_AOI_KM2
        if area_km2 > max_allowed:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail={
                    "error": "AOI too large",
                    "code": "AOI_LIMIT_EXCEEDED",
                    "detail_en": f"Selected area ({area_km2:.1f} km²) exceeds maximum allowed limit of {max_allowed} km².",
                    "detail_ar": f"المساحة المحددة ({area_km2:.1f} كم²) تتجاوز الحد الأقصى المسموح به وهو {max_allowed} كم².",
                },
            )
    except ValueError as ve:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail={
                "error": "Invalid polygon",
                "code": "INVALID_GEOMETRY",
                "detail_en": str(ve),
                "detail_ar": "إحداثيات المضلع الجغرافي غير صالحة.",
            },
        )

    # 3. Convert AOI to WKT
    aoi_wkt = geojson_to_wkt(poly)

    # 4. Check availability via NISARSearch wrapper
    response = nisar_search.check_availability(
        service_id=canonical_service,
        aoi_wkt=aoi_wkt,
        start=request.start,
        end=request.end,
    )

    return response
