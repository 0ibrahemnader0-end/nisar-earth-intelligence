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


def otsu_threshold(data: np.ndarray) -> float:
    """
    Compute Otsu's threshold on numeric array, ignoring NaNs and infinities.
    Maximizes between-class variance on 256-bin histogram.
    When multiple bins achieve the maximum variance (a flat plateau/valley),
    their midpoint is selected.
    """
    valid = data[~np.isnan(data) & ~np.isinf(data)]
    if len(valid) == 0:
        return -15.0

    histogram, bin_edges = np.histogram(valid, bins=256)
    total = int(histogram.sum())
    if total == 0:
        return -15.0

    current_max = 0.0
    max_indices: list[int] = []
    sum_total = 0.0
    sum_bg = 0.0
    weight_bg = 0

    for i, count in enumerate(histogram):
        sum_total += i * count

    for i, count in enumerate(histogram):
        weight_bg += int(count)
        if weight_bg == 0:
            continue
        weight_fg = total - weight_bg
        if weight_fg == 0:
            break

        sum_bg += i * count
        mean_bg = sum_bg / weight_bg
        mean_fg = (sum_total - sum_bg) / weight_fg
        variance = float(weight_bg) * float(weight_fg) * ((mean_bg - mean_fg) ** 2)

        if variance > current_max + 1e-12:
            current_max = variance
            max_indices = [i]
        elif abs(variance - current_max) <= 1e-12 and current_max > 0:
            max_indices.append(i)

    if not max_indices:
        return -15.0

    optimal_bin = float(np.mean(max_indices))
    bin_centers = (bin_edges[:-1] + bin_edges[1:]) / 2.0
    threshold = float(np.interp(optimal_bin, np.arange(len(bin_centers)), bin_centers))
    return threshold


def detect_water_mask(db_data: np.ndarray) -> np.ndarray:
    """
    Detect water pixels from SAR backscatter in dB.
    Uses Otsu thresholding bounded by realistic physical L-band SAR water backscatter ceiling (-12.0 dB).
    """
    valid_mask = ~np.isnan(db_data) & ~np.isinf(db_data)
    if not np.any(valid_mask):
        return np.zeros_like(db_data, dtype=bool)

    raw_thresh = otsu_threshold(db_data)
    # Physically, SAR water backscatter is specular and low (typically < -15 dB).
    # We cap the threshold at -12.0 dB so all-land areas are not arbitrarily split.
    effective_thresh = min(raw_thresh, -12.0)
    return valid_mask & (db_data < effective_thresh)


class FloodMonitoringService:
    """
    NISAR Flood Monitoring Service using GCOV backscatter thresholding and multi-temporal change detection.
    """

    id = "flood_monitoring"
    name_en = "Flood Monitoring"
    name_ar = "مراقبة الفيضانات"
    status = "available"
    required_products = ["GCOV"]

    def __init__(self) -> None:
        self.access = NISARDataAccess()
        self.search = NISARSearch()

    def check_availability(self, aoi: Polygon, start: date, end: date) -> dict:
        """Query ASF DAAC for GCOV granules covering the AOI in the date range."""
        try:
            granules = self.search.search_granules("GCOV", aoi.wkt, start, end)
            dates = sorted(list({g.date for g in granules}))
            warnings: list[str] = []
            if len(granules) == 0:
                warnings.append("No GCOV granules found for the specified AOI and date range.")
            elif len(dates) < 2:
                warnings.append("Only a single observation date is available. Temporal change detection requires at least two dates.")
            return {
                "available": len(granules) > 0,
                "granules": granules,
                "dates": dates,
                "warnings": warnings,
            }
        except Exception as e:
            logger.error(f"Error checking GCOV availability: {e}")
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
        """Run flood detection and multi-temporal change analysis."""
        if not granules:
            raise ValueError("No granules provided for flood analysis.")

        if progress_cb:
            progress_cb("Sorting granules and initializing flood analysis...", 10)

        # Sort granules chronologically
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
        granule_ids = [get_granule_id(g) for g in sorted_granules]

        water_masks: list[np.ndarray] = []
        valid_masks: list[np.ndarray] = []
        dates_list: list[date] = []
        last_meta: dict | None = None
        last_bounds: list[float] | None = None

        total_g = len(sorted_granules)
        for idx, g in enumerate(sorted_granules):
            url = get_granule_url(g)
            g_date = get_granule_date(g)
            dates_list.append(g_date)

            if progress_cb:
                step_pct = 15 + int((idx / total_g) * 45)
                progress_cb(f"Reading backscatter for granule {idx+1}/{total_g}...", step_pct)

            data, meta = self.access.read_gcov_subset(url, aoi, "HHHH")
            last_meta = meta
            if meta and "bounds" in meta:
                last_bounds = meta["bounds"]

            # Convert linear backscatter power to dB: 10 * log10(power)
            valid = ~np.isnan(data) & (data > 0)
            valid_masks.append(valid)
            db_data = np.full_like(data, np.nan, dtype=np.float32)
            db_data[valid] = 10.0 * np.log10(np.maximum(data[valid], 1e-10))

            water = detect_water_mask(db_data)
            water_masks.append(water)

        if not water_masks:
            raise ValueError("Failed to extract backscatter data from provided granules.")

        if progress_cb:
            progress_cb("Computing multi-temporal water classification...", 65)

        ref_shape = water_masks[0].shape
        pixel_area_km2 = estimate_pixel_area_km2(
            last_bounds, ref_shape, aoi=aoi, meta=last_meta
        )

        # Multi-temporal comparison
        if len(water_masks) >= 2:
            water_before = water_masks[0]
            water_now = water_masks[-1]
            new_flooding = water_now & (~water_before)
            receded_water = water_before & (~water_now)
            persistent_water = water_now & water_before
        else:
            persistent_water = water_masks[0]
            new_flooding = np.zeros_like(persistent_water, dtype=bool)
            receded_water = np.zeros_like(persistent_water, dtype=bool)

        total_pixels = float(ref_shape[0] * ref_shape[1])
        persistent_count = int(np.count_nonzero(persistent_water))
        new_flood_count = int(np.count_nonzero(new_flooding))
        receded_count = int(np.count_nonzero(receded_water))

        persistent_km2 = persistent_count * pixel_area_km2
        new_flood_km2 = new_flood_count * pixel_area_km2
        receded_km2 = receded_count * pixel_area_km2
        total_flooded_km2 = persistent_km2 + new_flood_km2
        aoi_total_km2 = total_pixels * pixel_area_km2
        pct_of_aoi = (total_flooded_km2 / aoi_total_km2 * 100.0) if aoi_total_km2 > 0 else 0.0

        # Maximum contiguous change (connected component analysis on new flooding)
        max_contiguous_km2 = 0.0
        if new_flood_count > 0:
            labeled, num_features = ndimage.label(new_flooding)
            if num_features > 0:
                sizes = ndimage.sum(new_flooding, labeled, range(1, num_features + 1))
                max_contiguous_km2 = float(np.max(sizes)) * pixel_area_km2

        if progress_cb:
            progress_cb("Generating classification overlay image...", 80)

        # Build classification array:
        # 0 = No change / dry land, 1 = Persistent water, 2 = New flooding, 3 = Receded water
        class_arr = np.zeros(ref_shape, dtype=np.uint8)
        class_arr[persistent_water] = 1
        class_arr[new_flooding] = 2
        class_arr[receded_water] = 3

        # Generate RGBA image
        rgba = np.zeros((ref_shape[0], ref_shape[1], 4), dtype=np.uint8)
        # Blue (#0066CC): persistent water
        rgba[persistent_water] = [0, 102, 204, 210]
        # Red (#CC3333): new flooding
        rgba[new_flooding] = [204, 51, 51, 230]
        # Green (#33CC66): receded water
        rgba[receded_water] = [51, 204, 102, 210]

        overlay_bytes = rgba_to_png_bytes(rgba)
        if last_bounds:
            overlay_bounds = [float(b) for b in last_bounds]
        else:
            min_lon, min_lat, max_lon, max_lat = aoi.bounds
            overlay_bounds = [float(min_lon), float(min_lat), float(max_lon), float(max_lat)]

        # Time series points
        time_series: list[TimeSeriesPoint] = []
        for d, mask in zip(dates_list, water_masks):
            w_km2 = round(float(np.count_nonzero(mask)) * pixel_area_km2, 2)
            time_series.append(TimeSeriesPoint(date=d, value=w_km2, unit="km²"))

        # Exactly 4 KPIs
        status_value = "Changes Detected" if new_flood_km2 > 0.05 else "No Significant Change Detected"
        status_value_ar = "تم رصد تغيرات" if new_flood_km2 > 0.05 else "لم يتم رصد تغيرات ملحوظة"

        period_days = max(1, (end - start).days)

        kpis = [
            KPI(
                label_en="General Status",
                label_ar="الحالة العامة",
                value=status_value,
                unit="",
                description_en="Overall change detection status based on new flooded areas",
                description_ar="مؤشر رصد التغير العام بناءً على مساحات الغمر الجديدة",
            ),
            KPI(
                label_en="Affected Area",
                label_ar="المساحة المتأثرة",
                value=round(total_flooded_km2, 2),
                unit="km²",
                description_en=f"Total water extent ({pct_of_aoi:.1f}% of AOI)",
                description_ar=f"إجمالي الامتداد المائي ({pct_of_aoi:.1f}٪ من منطقة الدراسة)",
            ),
            KPI(
                label_en="Maximum Contiguous Flood",
                label_ar="أكبر مساحة غمر متصلة",
                value=round(max_contiguous_km2, 2),
                unit="km²",
                description_en="Largest single contiguous cluster of new flood water",
                description_ar="أكبر كتلة جغرافية متصلة من مياه الفيضانات الجديدة",
            ),
            KPI(
                label_en="Analysis Period",
                label_ar="فترة التحليل",
                value=f"{period_days} days",
                unit="days",
                description_en=f"{len(dates_list)} observations from {start} to {end}",
                description_ar=f"{len(dates_list)} رصدات رادارية من {start} إلى {end}",
            ),
        ]

        # Quality metrics
        valid_pixel_pct = 100.0
        if valid_masks:
            total_valid = sum(int(np.count_nonzero(vm)) for vm in valid_masks)
            total_all = sum(vm.size for vm in valid_masks)
            valid_pixel_pct = round((total_valid / max(1, total_all)) * 100.0, 1)

        quality = QualityMetrics(
            valid_pixel_pct=valid_pixel_pct,
            coherence_mean=None,
            num_observations=len(dates_list),
            limitations=[
                "Vegetation canopy penetration limits backscatter contrast in heavily forested wetlands",
                "Wind-induced surface capillary waves on water bodies can mimic rough land backscatter",
                "12-day orbital repeat cycle constrains detection of transient, sub-weekly flash floods",
            ],
        )

        # Spatial summary for AI interpretation
        spatial_summary = {
            "total_aoi_km2": round(aoi_total_km2, 2),
            "persistent_water_km2": round(persistent_km2, 2),
            "persistent_water_pct": round((persistent_km2 / max(1e-5, aoi_total_km2)) * 100.0, 1),
            "new_flooding_km2": round(new_flood_km2, 2),
            "new_flooding_pct": round((new_flood_km2 / max(1e-5, aoi_total_km2)) * 100.0, 1),
            "receded_water_km2": round(receded_km2, 2),
            "receded_water_pct": round((receded_km2 / max(1e-5, aoi_total_km2)) * 100.0, 1),
            "quadrant_distribution": compute_quadrant_distribution(
                new_flooding if new_flood_count > 0 else persistent_water
            ),
        }

        legend = ClassificationLegend(
            items=[
                ClassificationLegendItem(
                    color="#CC3333",
                    label_en="New Flooding",
                    label_ar="مياه فيضانات جديدة",
                    value_range="SAR backscatter drop > threshold",
                ),
                ClassificationLegendItem(
                    color="#0066CC",
                    label_en="Persistent Water",
                    label_ar="مسطحات مائية دائمة",
                    value_range="Consistent low backscatter (< -15 dB)",
                ),
                ClassificationLegendItem(
                    color="#33CC66",
                    label_en="Receded Water",
                    label_ar="مياه منحسرة",
                    value_range="SAR backscatter recovery to land levels",
                ),
            ]
        )

        methodology_en = (
            "Multi-temporal SAR backscatter thresholding using Otsu's method on NISAR L-band GCOV (HHHH polarization). "
            "Specular water surfaces exhibit low backscatter. Change detection isolates persistent water, new inundation, "
            "and recession."
        )
        methodology_ar = (
            "تحديد عتبة الارتداد الراداري متعدد الفترات باستخدام طريقة أوتسو (Otsu) على بيانات نيسار GCOV بالحزمة L "
            "(استقطاب HHHH). تعكس المسطحات المائية الساكنة ارتداداً منخفضاً، ويتيح كشف التغير الزمني عزل المياه الدائمة "
            "ومناطق الغمر الجديدة والمياه المنحسرة."
        )

        if progress_cb:
            progress_cb("Flood analysis complete.", 100)

        return AnalysisResult(
            overlay_image=overlay_bytes,
            overlay_bounds=overlay_bounds,
            legend=legend,
            kpis=kpis,
            time_series=time_series,
            quality=quality,
            methodology_en=methodology_en,
            methodology_ar=methodology_ar,
            granule_ids=granule_ids,
            spatial_summary=spatial_summary,
            classification_array=class_arr,
        )
