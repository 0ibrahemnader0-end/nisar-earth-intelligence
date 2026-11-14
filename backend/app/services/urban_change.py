from datetime import date
import logging
from typing import Callable

import numpy as np
from scipy import ndimage
from shapely.geometry import Polygon

from app.data.access import NISARDataAccess
from app.data.search import NISARSearch
from app.models.schemas import (
    KPI,
    ClassificationLegend,
    ClassificationLegendItem,
    QualityMetrics,
    TimeSeriesPoint,
)
from app.services.base import (
    AnalysisResult,
    compute_quadrant_distribution,
    estimate_pixel_area_km2,
    rgba_to_png_bytes,
)

logger = logging.getLogger(__name__)


def compute_log_ratio(data_before: np.ndarray, data_after: np.ndarray) -> np.ndarray:
    """
    Compute SAR backscatter log-ratio in decibels: 10 * log10(after / before).
    Safely handles zeros, NaNs, and negative inputs.
    """
    valid = (
        ~np.isnan(data_before)
        & ~np.isnan(data_after)
        & (data_before > 0)
        & (data_after > 0)
    )
    ratio_db = np.full_like(data_before, np.nan, dtype=np.float32)
    safe_before = np.maximum(data_before[valid], 1e-10)
    safe_after = np.maximum(data_after[valid], 1e-10)
    ratio_db[valid] = 10.0 * np.log10(safe_after / safe_before)
    return ratio_db


def apply_change_threshold(
    log_ratio: np.ndarray, threshold_db: float = 3.0
) -> tuple[np.ndarray, np.ndarray]:
    """
    Threshold log-ratio into significant increase and decrease masks.
    Returns (increase_mask, decrease_mask).
    """
    valid = ~np.isnan(log_ratio) & ~np.isinf(log_ratio)
    increase = valid & (log_ratio > threshold_db)
    decrease = valid & (log_ratio < -threshold_db)
    return increase, decrease


def clean_change_mask(
    mask: np.ndarray, pixel_area_km2: float, min_area_km2: float = 0.01
) -> np.ndarray:
    """
    Apply morphological opening (erosion then dilation) followed by minimum area filter.
    Removes speckle noise and components smaller than min_area_km2.
    """
    if not np.any(mask):
        return np.zeros_like(mask, dtype=bool)

    # 1. Morphological opening (binary erosion then binary dilation)
    cleaned = ndimage.binary_opening(mask, structure=np.ones((3, 3), dtype=bool))

    if not np.any(cleaned):
        return np.zeros_like(mask, dtype=bool)

    # 2. Minimum area filter via connected components
    min_pixels = max(1, int(round(min_area_km2 / max(1e-8, pixel_area_km2))))
    labeled, num_features = ndimage.label(cleaned)
    if num_features == 0:
        return np.zeros_like(mask, dtype=bool)

    component_sizes = ndimage.sum(cleaned, labeled, range(1, num_features + 1))
    # Keep components that meet or exceed min_pixels
    keep_labels = set(np.where(np.array(component_sizes) >= min_pixels)[0] + 1)

    result_mask = np.isin(labeled, list(keep_labels))
    return result_mask


class UrbanChangeService:
    """
    NISAR Urban Change Detection Service using multi-temporal GCOV log-ratio analysis
    and morphological post-filtering to identify infrastructure growth and clearing.
    """

    id = "urban_change"
    name_en = "Urban Change Detection"
    name_ar = "كشف التغير العمراني"
    status = "available"
    required_products = ["GCOV"]

    def __init__(self) -> None:
        self.access = NISARDataAccess()
        self.search = NISARSearch()

    def check_availability(self, aoi: Polygon, start: date, end: date) -> dict:
        """Check availability of at least two GCOV observations."""
        try:
            granules = self.search.search_granules("GCOV", aoi.wkt, start, end)
            dates = sorted(list({g.date for g in granules}))
            warnings: list[str] = []
            if len(granules) == 0:
                warnings.append("No GCOV granules found for this AOI and date range.")
            elif len(dates) < 2:
                warnings.append("Urban change detection requires at least two distinct observation dates.")
            return {
                "available": len(dates) >= 2,
                "granules": granules,
                "dates": dates,
                "warnings": warnings,
            }
        except Exception as e:
            logger.error(f"Error checking urban change availability: {e}")
            return {
                "available": False,
                "granules": [],
                "dates": [],
                "warnings": [f"Availability check failed: {str(e)}"],
            }

    def run(
        self,
        aoi: Polygon,
        start: date,
        end: date,
        granules: list,
        progress_cb: Callable[[str, int], None] | None = None,
    ) -> AnalysisResult:
        """Run two-date urban change detection with log-ratio thresholding and morphological filtering."""
        if not granules:
            raise ValueError("No granules provided for urban change analysis.")

        def get_granule_date(g):
            if hasattr(g, "date"):
                return g.date
            if isinstance(g, dict) and "date" in g:
                d = g["date"]
                if isinstance(d, str):
                    return date.fromisoformat(d)
                return d
            return start

        def get_granule_url(g):
            if hasattr(g, "url"):
                return g.url
            if isinstance(g, dict):
                return g.get("url", "")
            return str(g)

        def get_granule_id(g):
            if hasattr(g, "id"):
                return g.id
            if isinstance(g, dict):
                return g.get("id", "unknown")
            return str(g)

        sorted_granules = sorted(granules, key=get_granule_date)
        if len(sorted_granules) < 2:
            raise ValueError("Urban change detection requires at least two distinct observation dates.")

        earliest_g = sorted_granules[0]
        latest_g = sorted_granules[-1]

        date_before = get_granule_date(earliest_g)
        date_after = get_granule_date(latest_g)

        if date_before == date_after:
            raise ValueError("Urban change detection requires two distinct dates; provided granules share the same date.")

        if progress_cb:
            progress_cb("Reading baseline GCOV backscatter data...", 20)

        data_before, meta_before = self.access.read_gcov_subset(get_granule_url(earliest_g), aoi, "HHHH")

        if progress_cb:
            progress_cb("Reading comparison GCOV backscatter data...", 45)

        data_after, meta_after = self.access.read_gcov_subset(get_granule_url(latest_g), aoi, "HHHH")

        if progress_cb:
            progress_cb("Computing backscatter log-ratio in decibels...", 60)

        log_ratio = compute_log_ratio(data_before, data_after)
        bounds = meta_after.get("bounds") if meta_after else meta_before.get("bounds")
        pixel_area_km2 = estimate_pixel_area_km2(bounds, log_ratio.shape, aoi=aoi, meta=meta_after or meta_before)

        if progress_cb:
            progress_cb("Applying 3 dB threshold and morphological cleaning...", 75)

        raw_inc, raw_dec = apply_change_threshold(log_ratio, threshold_db=3.0)
        clean_inc = clean_change_mask(raw_inc, pixel_area_km2, min_area_km2=0.01)
        clean_dec = clean_change_mask(raw_dec, pixel_area_km2, min_area_km2=0.01)

        inc_count = int(np.count_nonzero(clean_inc))
        dec_count = int(np.count_nonzero(clean_dec))
        inc_km2 = inc_count * pixel_area_km2
        dec_km2 = dec_count * pixel_area_km2
        total_changed_km2 = inc_km2 + dec_km2

        total_pixels = float(log_ratio.size)
        total_aoi_km2 = total_pixels * pixel_area_km2
        pct_changed = (total_changed_km2 / max(1e-5, total_aoi_km2)) * 100.0

        # Maximum change dB
        valid_lr = log_ratio[~np.isnan(log_ratio) & ~np.isinf(log_ratio)]
        max_db = float(np.max(np.abs(valid_lr))) if len(valid_lr) > 0 else 0.0

        if progress_cb:
            progress_cb("Generating overlay image...", 85)

        # Classification array: 0=none, 1=increase (orange), 2=decrease (purple)
        class_arr = np.zeros(log_ratio.shape, dtype=np.uint8)
        class_arr[clean_inc] = 1
        class_arr[clean_dec] = 2

        # RGBA image: Orange (#FF8800) for increase, Purple (#8800CC) for decrease
        rgba = np.zeros((log_ratio.shape[0], log_ratio.shape[1], 4), dtype=np.uint8)
        rgba[clean_inc] = [255, 136, 0, 220]
        rgba[clean_dec] = [136, 0, 204, 220]

        overlay_bytes = rgba_to_png_bytes(rgba)
        if bounds:
            overlay_bounds = [float(b) for b in bounds]
        else:
            min_lon, min_lat, max_lon, max_lat = aoi.bounds
            overlay_bounds = [float(min_lon), float(min_lat), float(max_lon), float(max_lat)]

        # Time series: 2 points
        time_series = [
            TimeSeriesPoint(date=date_before, value=0.0, unit="km²"),
            TimeSeriesPoint(date=date_after, value=round(total_changed_km2, 2), unit="km²"),
        ]

        # Exactly 4 KPIs
        status_value = "Changes Detected" if total_changed_km2 > 0.01 else "No Significant Change Detected"
        status_value_ar = "تم رصد تغيرات" if total_changed_km2 > 0.01 else "لم يتم رصد تغيرات ملحوظة"
        period_days = max(1, (date_after - date_before).days)

        kpis = [
            KPI(
                label_en="General Status",
                label_ar="الحالة العامة",
                value=status_value,
                unit="",
                description_en="Status based on significant backscatter changes exceeding 3 dB",
                description_ar="الحالة العامة استناداً إلى تغيرات الارتداد الراداري المتجاوزة لـ 3 ديسيبل",
            ),
            KPI(
                label_en="Changed Area",
                label_ar="المساحة المتغيرة",
                value=round(total_changed_km2, 2),
                unit="km²",
                description_en=f"{pct_changed:.1f}% of AOI ({inc_km2:.2f} km² increase, {dec_km2:.2f} km² decrease)",
                description_ar=f"{pct_changed:.1f}٪ من منطقة الدراسة ({inc_km2:.2f} كم² زيادة، {dec_km2:.2f} كم² انخفاض)",
            ),
            KPI(
                label_en="Maximum Change",
                label_ar="أقصى تغير",
                value=round(max_db, 1),
                unit="dB",
                description_en="Maximum absolute backscatter amplitude variation observed",
                description_ar="أقصى تغير مطلق في شدة الارتداد الراداري المسجل",
            ),
            KPI(
                label_en="Analysis Period",
                label_ar="فترة التحليل",
                value=f"{period_days} days",
                unit="days",
                description_en=f"Observation span from {date_before} to {date_after}",
                description_ar=f"الفاصل الزمني للرصد من {date_before} إلى {date_after}",
            ),
        ]

        valid_count = int(np.count_nonzero(~np.isnan(data_before) & ~np.isnan(data_after)))
        valid_pixel_pct = round((valid_count / max(1, data_before.size)) * 100.0, 1)

        quality = QualityMetrics(
            valid_pixel_pct=valid_pixel_pct,
            coherence_mean=None,
            num_observations=2,
            limitations=[
                "Agricultural crop cycles or soil moisture fluctuations can induce backscatter variations",
                "SAR geometric distortion (layover and shadow) occurs near tall building clusters",
                "Requires identical beam orbit pass direction (ascending vs descending) for rigorous calibration",
            ],
        )

        spatial_summary = {
            "total_aoi_km2": round(total_aoi_km2, 2),
            "increase_km2": round(inc_km2, 2),
            "decrease_km2": round(dec_km2, 2),
            "total_changed_km2": round(total_changed_km2, 2),
            "pct_changed": round(pct_changed, 1),
            "quadrant_distribution": compute_quadrant_distribution(clean_inc | clean_dec),
        }

        legend = ClassificationLegend(
            items=[
                ClassificationLegendItem(
                    color="#FF8800",
                    label_en="Backscatter Increase (Possible Construction)",
                    label_ar="زيادة في الارتداد الراداري (احتمال بناء جديد)",
                    value_range="> +3 dB log-ratio",
                ),
                ClassificationLegendItem(
                    color="#8800CC",
                    label_en="Backscatter Decrease (Possible Demolition/Clearing)",
                    label_ar="انخفاض في الارتداد الراداري (احتمال إزالة أو تجريف)",
                    value_range="< -3 dB log-ratio",
                ),
            ]
        )

        methodology_en = (
            "Two-date SAR log-ratio change detection using NISAR L-band GCOV (HHHH polarization). "
            "A 3 dB threshold isolates significant surface alteration, refined by morphological opening "
            "and minimum area filtering (>= 0.01 km²) to reject speckle noise."
        )
        methodology_ar = (
            "كشف التغير بنسبة اللوغاريتم لبيانات نيسار الرادارية GCOV (استقطاب HHHH) بين تاريخين. "
            "تُطبق عتبة 3 ديسيبل لعزل التغيرات السطحية الملموسة، تليها معالجة مورفولوجية وتصفية مساحية "
            "(>= 0.01 كم²) لإزالة الضوضاء الرادارية العشوائية."
        )

        if progress_cb:
            progress_cb("Urban change analysis complete.", 100)

        return AnalysisResult(
            overlay_image=overlay_bytes,
            overlay_bounds=overlay_bounds,
            legend=legend,
            kpis=kpis,
            time_series=time_series,
            quality=quality,
            methodology_en=methodology_en,
            methodology_ar=methodology_ar,
            granule_ids=[get_granule_id(earliest_g), get_granule_id(latest_g)],
            spatial_summary=spatial_summary,
            classification_array=class_arr,
        )
