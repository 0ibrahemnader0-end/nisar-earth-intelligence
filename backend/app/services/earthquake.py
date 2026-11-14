from datetime import date
from typing import Callable
from shapely.geometry import Polygon

from app.services.base import AnalysisResult


class EarthquakeService:
    """
    NISAR Earthquake & Tectonic Deformation Service (In Development).
    Planned for co-seismic displacement mapping combining GUNW interferometry and GOFF pixel offsets.
    """

    id = "earthquake_deformation"
    name_en = "Earthquake & Deformation"
    name_ar = "الزلازل والتشوهات التكتونية"
    status = "in_development"
    required_products = ["GUNW", "GOFF"]

    def check_availability(self, aoi: Polygon, start: date, end: date) -> dict:
        """Return development status notice for earthquake deformation service."""
        return {
            "available": False,
            "granules": [],
            "dates": [],
            "warnings": [
                "The Earthquake & Deformation service is currently under active scientific development.",
                "خدمة الزلازل والتشوهات التكتونية قيد التطوير العلمي حالياً.",
            ],
        }

    def run(
        self,
        aoi: Polygon,
        start: date,
        end: date,
        granules: list,
        progress_cb: Callable[[str, int], None] | None = None,
    ) -> AnalysisResult:
        """Raise NotImplementedError indicating this service is in development."""
        raise NotImplementedError(
            "Earthquake & Deformation service is currently in development. / "
            "خدمة الزلازل والتشوهات التكتونية قيد التطوير حالياً."
        )
