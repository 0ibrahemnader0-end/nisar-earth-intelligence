import concurrent.futures
from datetime import date, datetime
import logging
import time
from typing import Any
import asf_search as asf
from shapely.geometry import Polygon, shape
from shapely import wkt

from ..core.logging import mask_sensitive_data
from ..models.schemas import AvailabilityResponse, GeoJSONPolygon, GranuleInfo
from .auth import earthdata_auth

logger = logging.getLogger("app.data.search")

SERVICE_PRODUCT_MAP: dict[str, list[str]] = {
    "flood_monitoring": ["GCOV"],
    "urban_change": ["GCOV"],
    "land_subsidence": ["GUNW"],
    "earthquake_deformation": ["GUNW", "GOFF"],
    "soil_moisture": [],
}


def geojson_to_wkt(geometry: GeoJSONPolygon | dict[str, Any] | Polygon) -> str:
    """Convert a GeoJSON polygon representation or Shapely geometry to WKT string."""
    if isinstance(geometry, GeoJSONPolygon):
        return geometry.to_shapely().wkt
    if isinstance(geometry, dict):
        return shape(geometry).wkt
    if isinstance(geometry, Polygon):
        return geometry.wkt
    raise ValueError(f"Unsupported geometry type: {type(geometry)}")


class NISARSearch:
    """Search wrapper for ASF DAAC NISAR products with retry, cache, and timeout."""

    def __init__(self) -> None:
        self._cache: dict[str, tuple[float, list[GranuleInfo]]] = {}
        self._cache_ttl_seconds: int = 300  # 5 minutes

    def search_granules(
        self,
        product_type: str,
        aoi_wkt: str,
        start: date,
        end: date,
        data_maturity: str = "PROVISIONAL",
    ) -> list[GranuleInfo]:
        """Search ASF DAAC for NISAR granules with retry and timeout."""
        cache_key = f"{product_type}:{aoi_wkt}:{start.isoformat()}:{end.isoformat()}:{data_maturity}"
        now = time.time()

        if cache_key in self._cache:
            cached_time, cached_data = self._cache[cache_key]
            if now - cached_time < self._cache_ttl_seconds:
                logger.debug(f"Returning cached search results for {cache_key}")
                return cached_data

        session = earthdata_auth.get_session()
        delays = [1.0, 2.0, 4.0]
        last_exception: Exception | None = None

        for attempt, delay in enumerate([0.0] + delays):
            if delay > 0:
                logger.info(f"Retrying ASF search after {delay}s backoff (attempt {attempt+1}/4)...")
                time.sleep(delay)

            try:
                with concurrent.futures.ThreadPoolExecutor(max_workers=1) as executor:
                    start_str = f"{start.isoformat()}T00:00:00Z"
                    end_str = f"{end.isoformat()}T23:59:59Z"

                    future = executor.submit(
                        asf.search,
                        dataset="NISAR",
                        processingLevel=product_type,
                        intersectsWith=aoi_wkt,
                        start=start_str,
                        end=end_str,
                        session=session,
                    )
                    results = future.result(timeout=30.0)

                granules: list[GranuleInfo] = []
                for res in results:
                    props = getattr(res, "properties", {})
                    granule_id = (
                        props.get("sceneName")
                        or props.get("fileID")
                        or getattr(res, "id", f"NISAR_{product_type}_{start.isoformat()}")
                    )
                    start_time_str = props.get("startTime") or props.get("stopTime")
                    g_date = start
                    if start_time_str:
                        try:
                            clean_time = start_time_str.split(".")[0].replace("Z", "")
                            g_date = datetime.fromisoformat(clean_time).date()
                        except Exception:
                            g_date = start

                    download_url = props.get("url") or (
                        props.get("additionalUrls", [None])[0] if props.get("additionalUrls") else ""
                    )
                    if not download_url:
                        download_url = f"https://datapool.asf.alaska.edu/NISAR/{product_type}/{granule_id}.h5"

                    geom = getattr(res, "geometry", None)
                    bounds: list[float] | None = None
                    if geom:
                        try:
                            s = shape(geom)
                            bounds = list(s.bounds)
                        except Exception:
                            bounds = None

                    granules.append(
                        GranuleInfo(
                            id=granule_id,
                            date=g_date,
                            product_type=product_type,
                            url=download_url,
                            bounds=bounds,
                        )
                    )

                granules.sort(key=lambda g: g.date)
                self._cache[cache_key] = (now, granules)
                return granules

            except concurrent.futures.TimeoutError:
                last_exception = TimeoutError("ASF DAAC search timed out after 30 seconds")
                logger.warning("ASF search timed out on attempt %d", attempt + 1)
            except Exception as exc:
                last_exception = exc
                logger.warning(
                    f"ASF search failed on attempt {attempt+1}: {mask_sensitive_data(str(exc))}"
                )

        logger.error(
            f"All ASF search attempts failed: {mask_sensitive_data(str(last_exception))}"
        )
        return []

    def check_availability(
        self,
        service_id: str,
        aoi_wkt: str,
        start: date,
        end: date,
    ) -> AvailabilityResponse:
        """Check granule availability for a specified service and AOI."""
        required_products = SERVICE_PRODUCT_MAP.get(service_id, [])
        warnings: list[str] = []

        if service_id == "soil_moisture":
            warnings.append(
                "Soil moisture service is in development. NISAR L3 SME2 integration is scheduled for v2."
            )
            return AvailabilityResponse(available=False, granules=[], dates=[], warnings=warnings)

        if service_id == "earthquake_deformation":
            warnings.append(
                "Earthquake deformation service is currently in development (preview mode)."
            )

        if not required_products:
            warnings.append(f"No satellite products mapped for service: {service_id}")
            return AvailabilityResponse(available=False, granules=[], dates=[], warnings=warnings)

        all_granules: list[GranuleInfo] = []
        unique_dates: set[date] = set()

        for product in required_products:
            granules = self.search_granules(product, aoi_wkt, start, end)
            all_granules.extend(granules)
            for g in granules:
                unique_dates.add(g.date)

        # Remove duplicates
        seen_ids = set()
        deduped_granules: list[GranuleInfo] = []
        for g in all_granules:
            if g.id not in seen_ids:
                seen_ids.add(g.id)
                deduped_granules.append(g)

        sorted_dates = sorted(list(unique_dates))

        # Check coverage and warnings
        if not deduped_granules:
            warnings.append(
                "No NISAR granules found for this area and date range. NISAR operates on a ~12-day repeat orbit."
            )
        else:
            if service_id in ("urban_change", "land_subsidence") and len(sorted_dates) < 2:
                warnings.append(
                    "Only one observation date found. Change detection and InSAR require at least two distinct passes."
                )
            warnings.append(
                "NISAR science operations data is in PROVISIONAL release maturity. Calibration is ongoing."
            )

        # Check partial coverage vs AOI polygon
        try:
            aoi_poly = wkt.loads(aoi_wkt)
            for g in deduped_granules:
                if g.bounds:
                    minx, miny, maxx, maxy = g.bounds
                    g_poly = Polygon([(minx, miny), (maxx, miny), (maxx, maxy), (minx, maxy)])
                    if not g_poly.contains(aoi_poly):
                        warnings.append(
                            f"Granule {g.id} provides partial coverage for the selected area of interest."
                        )
                        break
        except Exception:
            pass

        return AvailabilityResponse(
            available=len(deduped_granules) > 0,
            granules=deduped_granules,
            dates=sorted_dates,
            warnings=warnings,
        )


# Singleton search instance
nisar_search = NISARSearch()
