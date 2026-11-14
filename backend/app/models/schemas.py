from datetime import date, datetime
from typing import Any, Literal
import pyproj
from pydantic import BaseModel, Field, field_validator
from shapely.geometry import Polygon as ShapelyPolygon
from ..core.config import get_settings


class GeoJSONPolygon(BaseModel):
    """GeoJSON Polygon representation."""

    type: Literal["Polygon"] = "Polygon"
    coordinates: list[list[list[float]]]

    def to_shapely(self) -> ShapelyPolygon:
        """Convert coordinates to Shapely Polygon."""
        if not self.coordinates or len(self.coordinates[0]) < 3:
            raise ValueError("Polygon must have at least 3 coordinates in outer ring")
        # GeoJSON is [lon, lat]
        outer_ring = self.coordinates[0]
        return ShapelyPolygon(outer_ring)


def calculate_polygon_area_km2(poly: ShapelyPolygon) -> float:
    """Calculate geodesic surface area of a polygon in km² using WGS84 ellipsoid."""
    geod = pyproj.Geod(ellps="WGS84")
    area_m2, _ = geod.geometry_area_perimeter(poly)
    return abs(area_m2) / 1_000_000.0


class AOI(BaseModel):
    """Area of interest with maximum area validation."""

    geometry: GeoJSONPolygon

    @field_validator("geometry")
    @classmethod
    def validate_max_area(cls, v: GeoJSONPolygon) -> GeoJSONPolygon:
        poly = v.to_shapely()
        area_km2 = calculate_polygon_area_km2(poly)
        max_allowed = get_settings().MAX_AOI_KM2
        if area_km2 > max_allowed:
            raise ValueError(
                f"AOI area ({area_km2:.1f} km²) exceeds maximum allowed limit of {max_allowed} km²"
            )
        return v


class ServiceInfo(BaseModel):
    """Metadata describing a NISAR analysis service."""

    id: str
    name_en: str
    name_ar: str
    description_en: str
    description_ar: str
    status: Literal["available", "in_development"]
    required_products: list[str]
    legend: dict[str, Any] | None = None


class AvailabilityRequest(BaseModel):
    """Request payload to query NISAR data availability."""

    service: str
    aoi: GeoJSONPolygon
    start: date
    end: date

    @field_validator("end")
    @classmethod
    def validate_date_range(cls, end: date, info) -> date:
        start = info.data.get("start")
        if start and end < start:
            raise ValueError("End date must be greater than or equal to start date")
        return end


class GranuleInfo(BaseModel):
    """Metadata for an individual NISAR product granule."""

    id: str
    date: date
    product_type: str
    url: str
    bounds: list[float] | None = None


class AvailabilityResponse(BaseModel):
    """Result of NISAR data availability query."""

    available: bool
    granules: list[GranuleInfo]
    dates: list[date]
    warnings: list[str] = Field(default_factory=list)


class JobCreate(BaseModel):
    """Payload to launch a NISAR processing job."""

    service: str
    aoi: GeoJSONPolygon
    start: date
    end: date
    lang: Literal["ar", "en"] = "ar"

    @field_validator("aoi")
    @classmethod
    def validate_aoi_area(cls, v: GeoJSONPolygon) -> GeoJSONPolygon:
        poly = v.to_shapely()
        area_km2 = calculate_polygon_area_km2(poly)
        max_allowed = get_settings().MAX_AOI_KM2
        if area_km2 > max_allowed:
            raise ValueError(
                f"AOI area ({area_km2:.1f} km²) exceeds maximum allowed limit of {max_allowed} km²"
            )
        return v

    @field_validator("end")
    @classmethod
    def validate_dates(cls, end: date, info) -> date:
        start = info.data.get("start")
        if start and end < start:
            raise ValueError("End date must be greater than or equal to start date")
        return end


class JobStatus(BaseModel):
    """Job execution status and progress tracking."""

    job_id: str
    status: Literal[
        "queued",
        "searching",
        "fetching",
        "processing",
        "analyzing",
        "ai_interpretation",
        "completed",
        "failed",
        "cancelled",
    ]
    progress: int = Field(ge=0, le=100)
    stage_message_en: str | None = None
    stage_message_ar: str | None = None
    error: str | None = None
    created_at: datetime
    updated_at: datetime


class KPI(BaseModel):
    """Key performance indicator summary metric."""

    label_en: str
    label_ar: str
    value: float | str
    unit: str
    description_en: str
    description_ar: str


class TimeSeriesPoint(BaseModel):
    """Single point in a time series chart."""

    date: date
    value: float
    unit: str


class QualityMetrics(BaseModel):
    """Data quality and validity indicators."""

    valid_pixel_pct: float
    coherence_mean: float | None = None
    num_observations: int
    limitations: list[str] = Field(default_factory=list)


class AIInterpretation(BaseModel):
    """AI or template-generated interpretation and recommendations."""

    what_happened: str
    possible_explanation: str
    recommended_actions: list[str]
    is_ai_generated: bool
    model_used: str | None = None


class ClassificationLegendItem(BaseModel):
    """Single class entry in a visualization legend."""

    color: str
    label_en: str
    label_ar: str
    value_range: str | None = None


class ClassificationLegend(BaseModel):
    """Categorical or color classification legend."""

    items: list[ClassificationLegendItem] = Field(default_factory=list)


class AnalysisResultResponse(BaseModel):
    """Complete analysis result returned upon job completion."""

    kpis: list[KPI]
    time_series: list[TimeSeriesPoint] = Field(default_factory=list)
    quality: QualityMetrics
    ai_interpretation: AIInterpretation
    legend: ClassificationLegend
    methodology_en: str
    methodology_ar: str
    granule_ids: list[str] = Field(default_factory=list)
    overlay_url: str | None = None


class ErrorResponse(BaseModel):
    """Standardized API error response."""

    error: str
    code: str
    detail_en: str
    detail_ar: str


class HealthResponse(BaseModel):
    """System health check status."""

    status: str
    auth: Literal["ok", "missing", "failed"]
    gemini: Literal["available", "unavailable"]
    version: str
