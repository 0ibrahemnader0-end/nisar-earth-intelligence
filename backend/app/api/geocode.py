import logging
from typing import Any
from fastapi import APIRouter, Depends, Query
import httpx

from ..core.security import RateLimiter

logger = logging.getLogger("app.api.geocode")
router = APIRouter(tags=["Geocoding"])

# Nominatim strictly requires max 1 request per second
nominatim_limiter = RateLimiter(max_requests=1, window_seconds=1)


@router.get("/geocode", response_model=list[dict[str, Any]])
async def geocode(
    q: str = Query(..., min_length=1, description="Location search query string"),
    _: None = Depends(nominatim_limiter.check),
) -> list[dict[str, Any]]:
    """
    Search locations and bounding boxes via OpenStreetMap Nominatim.
    Rate limited to 1 request per second per client.
    """
    clean_q = q.strip()
    if not clean_q:
        return []

    url = "https://nominatim.openstreetmap.org/search"
    headers = {
        "User-Agent": "NISAREarthIntelligence/1.0",
        "Accept": "application/json",
    }
    params = {
        "q": clean_q,
        "format": "jsonv2",
        "addressdetails": "1",
        "limit": "8",
    }

    try:
        async with httpx.AsyncClient(timeout=10.0) as client:
            response = await client.get(url, params=params, headers=headers)
            response.raise_for_status()
            raw_results = response.json()

        results: list[dict[str, Any]] = []
        for item in raw_results:
            try:
                raw_bbox = item.get("boundingbox", [])
                bbox: list[float] | None = None
                if len(raw_bbox) == 4:
                    # Nominatim returns [minlat, maxlat, minlon, maxlon]
                    bbox = [float(val) for val in raw_bbox]

                name = item.get("name")
                display_name = item.get("display_name", "")
                if not name and display_name:
                    name = display_name.split(",")[0].strip()

                results.append(
                    {
                        "name": name or clean_q,
                        "display_name": display_name,
                        "lat": float(item["lat"]),
                        "lon": float(item["lon"]),
                        "bbox": bbox,
                        "type": item.get("type", item.get("category", "place")),
                    }
                )
            except (ValueError, KeyError) as parse_err:
                logger.debug(f"Skipping malformed Nominatim entry: {parse_err}")
                continue

        return results

    except httpx.TimeoutException:
        logger.warning(f"Nominatim geocoding timed out for query: '{clean_q}'")
        return []
    except Exception as exc:
        logger.error(f"Geocoding error for query '{clean_q}': {exc}")
        return []
