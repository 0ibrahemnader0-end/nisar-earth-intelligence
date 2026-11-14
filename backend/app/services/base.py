import io
import math
from dataclasses import dataclass, field
from datetime import date
from typing import Callable, Literal, Protocol

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from shapely.geometry import Polygon

from app.models.schemas import KPI, ClassificationLegend, QualityMetrics, TimeSeriesPoint


@dataclass
class AnalysisResult:
    """Standardized output structure for all NISAR analysis services."""

    overlay_image: bytes | None  # PNG image bytes
    overlay_bounds: list[float]  # [min_lon, min_lat, max_lon, max_lat]
    legend: ClassificationLegend
    kpis: list[KPI]  # exactly 4 KPIs
    time_series: list[TimeSeriesPoint]
    quality: QualityMetrics
    methodology_en: str
    methodology_ar: str
    granule_ids: list[str]
    spatial_summary: dict  # for AI input
    classification_array: np.ndarray | None = None  # for internal use


class AnalysisService(Protocol):
    """Protocol defining the interface for NISAR analysis algorithms."""

    id: str
    name_en: str
    name_ar: str
    status: Literal["available", "in_development"]
    required_products: list[str]

    def check_availability(self, aoi: Polygon, start: date, end: date) -> dict:
        """Check availability of required satellite granules for the given AOI and period."""
        ...

    def run(
        self,
        aoi: Polygon,
        start: date,
        end: date,
        granules: list,
        progress_cb: Callable[[str, int], None] | None = None,
    ) -> AnalysisResult:
        """Execute scientific analysis and return standardized results."""
        ...


def rgba_to_png_bytes(rgba_array: np.ndarray) -> bytes:
    """Convert an RGBA numpy array (shape HxWx4, float 0-1 or uint8 0-255) to PNG bytes."""
    arr = rgba_array.copy()
    if arr.dtype != np.uint8:
        if np.max(arr) <= 1.0:
            arr = (arr * 255.0).clip(0, 255).astype(np.uint8)
        else:
            arr = arr.clip(0, 255).astype(np.uint8)

    buf = io.BytesIO()
    plt.imsave(buf, arr, format="png")
    buf.seek(0)
    return buf.getvalue()


def compute_quadrant_distribution(mask: np.ndarray) -> dict[str, float]:
    """Compute percentage distribution of True pixels across 4 quadrants (NW, NE, SW, SE)."""
    h, w = mask.shape
    total_marked = int(np.count_nonzero(mask))
    if total_marked == 0:
        return {"NW": 25.0, "NE": 25.0, "SW": 25.0, "SE": 25.0}

    mid_r, mid_c = h // 2, w // 2
    nw = int(np.count_nonzero(mask[:mid_r, :mid_c]))
    ne = int(np.count_nonzero(mask[:mid_r, mid_c:]))
    sw = int(np.count_nonzero(mask[mid_r:, :mid_c]))
    se = int(np.count_nonzero(mask[mid_r:, mid_c:]))

    return {
        "NW": round((nw / total_marked) * 100.0, 1),
        "NE": round((ne / total_marked) * 100.0, 1),
        "SW": round((sw / total_marked) * 100.0, 1),
        "SE": round((se / total_marked) * 100.0, 1),
    }


def estimate_pixel_area_km2(
    bounds: list[float] | None,
    shape: tuple[int, int],
    aoi: Polygon | None = None,
    meta: dict | None = None,
) -> float:
    """
    Estimate the physical area of a single pixel in km².
    Uses raster metadata transform if available, or geographic bounds via WGS84 geodesic calculation.
    """
    rows, cols = shape
    if rows <= 0 or cols <= 0:
        return 0.0001

    if meta and "transform" in meta:
        transform = meta["transform"]
        try:
            dx = abs(transform[0])
            dy = abs(transform[4])
            # If native CRS is projected in meters
            if dx > 1.0 and dy > 1.0:
                return (dx * dy) / 1_000_000.0
        except (IndexError, TypeError):
            pass

    if bounds and len(bounds) == 4:
        min_lon, min_lat, max_lon, max_lat = bounds
        mean_lat = (min_lat + max_lat) / 2.0
        lat_rad = math.radians(mean_lat)
        dx_km = abs(max_lon - min_lon) * 111.320 * math.cos(lat_rad) / max(1, cols)
        dy_km = abs(max_lat - min_lat) * 110.574 / max(1, rows)
        return max(1e-8, dx_km * dy_km)

    if aoi is not None:
        try:
            min_lon, min_lat, max_lon, max_lat = aoi.bounds
            mean_lat = (min_lat + max_lat) / 2.0
            lat_rad = math.radians(mean_lat)
            dx_km = abs(max_lon - min_lon) * 111.320 * math.cos(lat_rad) / max(1, cols)
            dy_km = abs(max_lat - min_lat) * 110.574 / max(1, rows)
            return max(1e-8, dx_km * dy_km)
        except Exception:
            pass

    # Default fallback: ~20m NISAR GCOV resolution = 0.0004 km²
    return 0.0004
