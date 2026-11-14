from datetime import date
import logging
from typing import Callable

import numpy as np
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

# NISAR L-band wavelength: 0.2384 m = 238.4 mm (center frequency ~1.257 GHz)
NISAR_L_BAND_WAVELENGTH_M = 0.2384


def phase_to_displacement(
    phase: np.ndarray, wavelength_m: float = NISAR_L_BAND_WAVELENGTH_M
) -> np.ndarray:
    """
    Convert unwrapped InSAR phase (radians) to Line-Of-Sight (LOS) displacement in millimeters.
    Formula: displacement_mm = (phase * (wavelength_m * 1000.0)) / (4 * pi)
    """
    wavelength_mm = wavelength_m * 1000.0
    return (phase * wavelength_mm) / (4.0 * np.pi)


def apply_coherence_mask(
    displacement: np.ndarray, coherence: np.ndarray, threshold: float = 0.3
) -> np.ndarray:
    """Mask out displacement pixels where interferometric coherence is below threshold."""
    masked = displacement.copy()
    invalid = np.isnan(coherence) | (coherence < threshold)
    masked[invalid] = np.nan
    return masked


def apply_reference_point(
    displacement: np.ndarray, coherence: np.ndarray, top_percentile: float = 90.0
) -> np.ndarray:
    """
    Calibrate relative displacement to a stable local reference area.
    Selects pixels within the top coherence percentile and subtracts their median displacement.
    """
    valid = ~np.isnan(displacement) & ~np.isnan(coherence) & ~np.isinf(displacement)
    if not np.any(valid):
        return displacement

    valid_coherence = coherence[valid]
    thresh_val = np.percentile(valid_coherence, top_percentile)
    ref_mask = valid & (coherence >= thresh_val)

    if not np.any(ref_mask):
        ref_value = float(np.nanmedian(displacement[valid]))
    else:
        ref_value = float(np.nanmedian(displacement[ref_mask]))

    calibrated = displacement.copy()
    calibrated[valid] = displacement[valid] - ref_value
    return calibrated


def classify_displacement(disp: np.ndarray) -> np.ndarray:
    """
    Classify displacement (mm) into discrete categories:
    0 = Invalid / Unmeasured
    1 = > 20 mm subsidence (disp < -20.0)
    2 = 10-20 mm subsidence (-20.0 <= disp < -10.0)
    3 = 5-10 mm subsidence (-10.0 <= disp < -5.0)
    4 = 2-5 mm subsidence (-5.0 <= disp < -2.0)
    5 = -2 to 2 mm stable (-2.0 <= disp <= 2.0)
    6 = > 2 mm uplift (disp > 2.0)
    """
    classes = np.zeros_like(disp, dtype=np.uint8)
    valid = ~np.isnan(disp) & ~np.isinf(disp)

    classes[valid & (disp < -20.0)] = 1
    classes[valid & (disp >= -20.0) & (disp < -10.0)] = 2
    classes[valid & (disp >= -10.0) & (disp < -5.0)] = 3
    classes[valid & (disp >= -5.0) & (disp < -2.0)] = 4
    classes[valid & (disp >= -2.0) & (disp <= 2.0)] = 5
    classes[valid & (disp > 2.0)] = 6

    return classes


class SubsidenceService:
    """
    NISAR Land Subsidence Service using GUNW interferometric unwrapped phase,
    coherence masking, and reference calibration to measure ground deformation in mm.
    """

    id = "land_subsidence"
    name_en = "Land Subsidence"
    name_ar = "هبوط الأرض"
    status = "available"
    required_products = ["GUNW"]

    def __init__(self) -> None:
        self.access = NISARDataAccess()
        self.search = NISARSearch()

    def check_availability(self, aoi: Polygon, start: date, end: date) -> dict:
        """Check availability of GUNW interferogram products."""
        try:
            granules = self.search.search_granules("GUNW", aoi.wkt, start, end)
            dates = sorted(list({g.date for g in granules}))
            warnings: list[str] = []
            if len(granules) == 0:
                warnings.append("No GUNW interferogram granules found for this AOI and date range.")
            return {
                "available": len(granules) > 0,
                "granules": granules,
                "dates": dates,
                "warnings": warnings,
            }
        except Exception as e:
            logger.error(f"Error checking GUNW availability: {e}")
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
        """Execute InSAR displacement calculation and subsidence classification."""
        if not granules:
            raise ValueError("No granules provided for subsidence analysis.")

        if progress_cb:
            progress_cb("Reading GUNW interferogram phase and coherence layers...", 25)

        first_g = granules[0]
        url = getattr(first_g, "url", None) or (first_g.get("url") if isinstance(first_g, dict) else str(first_g))
        g_id = getattr(first_g, "id", None) or (first_g.get("id", "gunw_01") if isinstance(first_g, dict) else "gunw_01")

        phase, coherence, meta = self.access.read_gunw_subset(url, aoi)

        if progress_cb:
            progress_cb("Applying coherence threshold and calculating LOS displacement...", 50)

        # 1. Phase to displacement
        raw_disp = phase_to_displacement(phase, NISAR_L_BAND_WAVELENGTH_M)

        # 2. Coherence mask (< 0.3 discard)
        masked_disp = apply_coherence_mask(raw_disp, coherence, threshold=0.3)

        # 3. Reference calibration
        calibrated_disp = apply_reference_point(masked_disp, coherence, top_percentile=90.0)

        bounds = meta.get("bounds") if meta else None
        pixel_area_km2 = estimate_pixel_area_km2(bounds, calibrated_disp.shape, aoi=aoi, meta=meta)

        if progress_cb:
            progress_cb("Classifying deformation zones...", 75)

        class_arr = classify_displacement(calibrated_disp)

        # Deformation statistics
        valid_mask = ~np.isnan(calibrated_disp)
        total_pixels = float(calibrated_disp.size)
        total_aoi_km2 = total_pixels * pixel_area_km2

        # Affected area: deformation with |disp| > 5 mm
        affected_mask = valid_mask & (np.abs(calibrated_disp) > 5.0)
        affected_count = int(np.count_nonzero(affected_mask))
        affected_km2 = affected_count * pixel_area_km2
        pct_affected = (affected_km2 / max(1e-5, total_aoi_km2)) * 100.0

        # Maximum subsidence (most negative displacement)
        if np.any(valid_mask & (calibrated_disp < -2.0)):
            max_subsidence = abs(float(np.nanmin(calibrated_disp)))
        else:
            max_subsidence = 0.0

        # Build RGBA overlay
        # 1: Dark red (#CC0000): > 20mm
        # 2: Red (#FF3333): 10-20mm
        # 3: Orange (#FF8800): 5-10mm
        # 4: Yellow (#FFCC00): 2-5mm
        # 5: Green (#33CC66): -2 to 2mm (stable)
        # 6: Blue (#0066CC): > 2mm uplift
        rgba = np.zeros((calibrated_disp.shape[0], calibrated_disp.shape[1], 4), dtype=np.uint8)
        rgba[class_arr == 1] = [204, 0, 0, 230]
        rgba[class_arr == 2] = [255, 51, 51, 220]
        rgba[class_arr == 3] = [255, 136, 0, 210]
        rgba[class_arr == 4] = [255, 204, 0, 190]
        rgba[class_arr == 5] = [51, 204, 102, 160]
        rgba[class_arr == 6] = [0, 102, 204, 210]

        overlay_bytes = rgba_to_png_bytes(rgba)
        if bounds:
            overlay_bounds = [float(b) for b in bounds]
        else:
            min_lon, min_lat, max_lon, max_lat = aoi.bounds
            overlay_bounds = [float(min_lon), float(min_lat), float(max_lon), float(max_lat)]

        # Time series
        time_series = [
            TimeSeriesPoint(date=start, value=0.0, unit="mm"),
            TimeSeriesPoint(date=end, value=round(-max_subsidence if max_subsidence > 0 else 0.0, 1), unit="mm"),
        ]

        # Exactly 4 KPIs
        status_value = "Changes Detected" if max_subsidence > 5.0 else "No Significant Change Detected"
        status_value_ar = "تم رصد تغيرات" if max_subsidence > 5.0 else "لم يتم رصد تغيرات ملحوظة"
        period_days = max(1, (end - start).days)

        kpis = [
            KPI(
                label_en="General Status",
                label_ar="الحالة العامة",
                value=status_value,
                unit="",
                description_en="Status based on detectable ground subsidence exceeding 5 mm",
                description_ar="الحالة العامة بناءً على رصد هبوط أرضي يتجاوز 5 مم",
            ),
            KPI(
                label_en="Maximum Subsidence",
                label_ar="أقصى هبوط",
                value=round(max_subsidence, 1),
                unit="mm",
                description_en="Peak Line-Of-Sight ground displacement in the downward direction",
                description_ar="ذروة الإزاحة الأرضية المقاسة في اتجاه خط النظر نحو الأسفل",
            ),
            KPI(
                label_en="Affected Area",
                label_ar="المساحة المتأثرة",
                value=round(affected_km2, 2),
                unit="km²",
                description_en=f"{pct_affected:.1f}% of AOI exhibiting deformation exceeding 5 mm",
                description_ar=f"{pct_affected:.1f}٪ من منطقة الدراسة يظهر تشوهاً يتجاوز 5 مم",
            ),
            KPI(
                label_en="Analysis Period",
                label_ar="فترة التحليل",
                value=f"{period_days} days",
                unit="days",
                description_en=f"Interferometric temporal baseline from {start} to {end}",
                description_ar=f"الفاصل الزمني التداخلي من {start} إلى {end}",
            ),
        ]

        valid_count = int(np.count_nonzero(valid_mask))
        valid_pixel_pct = round((valid_count / max(1, calibrated_disp.size)) * 100.0, 1)
        mean_coh = float(np.nanmean(coherence[valid_mask])) if valid_count > 0 else 0.0

        quality = QualityMetrics(
            valid_pixel_pct=valid_pixel_pct,
            coherence_mean=round(mean_coh, 2),
            num_observations=len(granules),
            limitations=[
                "Single interferogram pair does not filter out tropospheric turbulence phase delay",
                "Decorrelation in vegetated terrain leads to localized data gaps (masked < 0.3 coherence)",
                "Displacement represents 1D line-of-sight component, not fully resolved 3D vector",
            ],
        )

        spatial_summary = {
            "total_aoi_km2": round(total_aoi_km2, 2),
            "max_subsidence_mm": round(max_subsidence, 1),
            "affected_area_km2": round(affected_km2, 2),
            "affected_pct": round(pct_affected, 1),
            "mean_coherence": round(mean_coh, 2),
            "quadrant_distribution": compute_quadrant_distribution(affected_mask),
        }

        legend = ClassificationLegend(
            items=[
                ClassificationLegendItem(
                    color="#CC0000",
                    label_en="Subsidence > 20 mm",
                    label_ar="هبوط شديد (> 20 مم)",
                    value_range="< -20 mm LOS",
                ),
                ClassificationLegendItem(
                    color="#FF3333",
                    label_en="Subsidence 10-20 mm",
                    label_ar="هبوط ملحوظ (10-20 مم)",
                    value_range="-20 to -10 mm LOS",
                ),
                ClassificationLegendItem(
                    color="#FF8800",
                    label_en="Subsidence 5-10 mm",
                    label_ar="هبوط متوسط (5-10 مم)",
                    value_range="-10 to -5 mm LOS",
                ),
                ClassificationLegendItem(
                    color="#FFCC00",
                    label_en="Subsidence 2-5 mm",
                    label_ar="هبوط طفيف (2-5 مم)",
                    value_range="-5 to -2 mm LOS",
                ),
                ClassificationLegendItem(
                    color="#33CC66",
                    label_en="Stable (-2 to 2 mm)",
                    label_ar="منطقة مستقرة (-2 إلى 2 مم)",
                    value_range="-2 to +2 mm LOS",
                ),
                ClassificationLegendItem(
                    color="#0066CC",
                    label_en="Uplift > 2 mm",
                    label_ar="ارتفاع سطحي (> 2 مم)",
                    value_range="> +2 mm LOS",
                ),
            ]
        )

        methodology_en = (
            "Differential InSAR using NISAR L-band GUNW unwrapped phase. Pixels with coherence < 0.3 are masked. "
            "Phase is converted to LOS displacement (wavelength 0.2384 m), calibrated against a high-coherence reference region."
        )
        methodology_ar = (
            "قياس التداخل الراداري التفاضلي (DInSAR) باستخدام الطور غير الملتف لبيانات نيسار GUNW بالحزمة L. "
            "يتم استبعاد البكسلات ذات الترابط الأقل من 0.3، وتحويل الطور لإزاحة على خط النظر (طول موجي 0.2384 م) ومعايرتها بالنسبة لمنطقة مرجعية مستقرة."
        )

        if progress_cb:
            progress_cb("Subsidence analysis complete.", 100)

        return AnalysisResult(
            overlay_image=overlay_bytes,
            overlay_bounds=overlay_bounds,
            legend=legend,
            kpis=kpis,
            time_series=time_series,
            quality=quality,
            methodology_en=methodology_en,
            methodology_ar=methodology_ar,
            granule_ids=[g_id],
            spatial_summary=spatial_summary,
            classification_array=class_arr,
        )
