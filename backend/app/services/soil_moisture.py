from datetime import date
from typing import Callable
from shapely.geometry import Polygon

from app.services.base import AnalysisResult


class SoilMoistureService:
    """
    NISAR Soil Moisture Service (In Development).
    NISAR L3 SME2 exists on 200m EASE-Grid but standard direct analysis algorithm is deferred to v2.
    """

    id = "soil_moisture"
    name_en = "Soil Moisture"
    name_ar = "رطوبة التربة"
    status = "in_development"
    required_products = []
    tooltip_en = "NISAR does not produce a standard soil moisture product suitable for direct analysis in this version."
    tooltip_ar = "لا ينتج نيسار منتجاً قياسياً لرطوبة التربة مناسباً للتحليل المباشر في هذا الإصدار."

    def check_availability(self, aoi: Polygon, start: date, end: date) -> dict:
        """Return notice that soil moisture is not yet operational in this version."""
        return {
            "available": False,
            "granules": [],
            "dates": [],
            "warnings": [self.tooltip_en, self.tooltip_ar],
        }

    def run(
        self,
        aoi: Polygon,
        start: date,
        end: date,
        granules: list,
        progress_cb: Callable[[str, int], None] | None = None,
    ) -> AnalysisResult:
        """Raise NotImplementedError explaining absence of standard v1 product."""
        raise NotImplementedError(
            f"{self.tooltip_en} / {self.tooltip_ar}"
        )
