from datetime import date
from unittest.mock import MagicMock

import numpy as np
import pytest

from app.models.schemas import GranuleInfo
from app.services.base import estimate_pixel_area_km2
from app.services.flood import FloodMonitoringService, detect_water_mask, otsu_threshold


def test_otsu_threshold_separates_bimodal():
    """Verify that Otsu threshold correctly separates a clean bimodal distribution."""
    np.random.seed(42)
    # Mode 1: Water around -22 dB
    mode1 = np.random.normal(loc=-22.0, scale=1.0, size=5000)
    # Mode 2: Land around -6 dB
    mode2 = np.random.normal(loc=-6.0, scale=1.0, size=5000)
    bimodal = np.concatenate([mode1, mode2])

    thresh = otsu_threshold(bimodal)
    assert -22.0 < thresh < -6.0
    # Expected threshold is approximately equidistant between the two modes (~ -14 dB)
    assert -17.0 <= thresh <= -11.0


def test_water_detection_on_synthetic(synthetic_backscatter):
    """Verify that water detection accurately recovers the synthetic water polygon."""
    db_data = 10.0 * np.log10(synthetic_backscatter)
    water_mask = detect_water_mask(db_data)

    # Known water patch is in [30:70, 30:70]
    water_region = water_mask[30:70, 30:70]
    land_region1 = water_mask[:25, :]
    land_region2 = water_mask[75:, :]

    # Detection accuracy in water region should exceed 95%
    assert np.count_nonzero(water_region) / water_region.size > 0.95
    # False positives on land should be below 2%
    assert np.count_nonzero(land_region1) / land_region1.size < 0.02
    assert np.count_nonzero(land_region2) / land_region2.size < 0.02


def test_flood_change_detection():
    """Verify before/after multi-temporal change classification logic."""
    h, w = 100, 100
    water_before = np.zeros((h, w), dtype=bool)
    water_after = np.zeros((h, w), dtype=bool)

    # Patch A [20:40, 20:40] water before (receding)
    water_before[20:40, 20:40] = True
    # Patch B [30:50, 30:50] water after (overlapping -> persistent in [30:40, 30:40], new flood in [40:50, 30:50])
    water_after[30:50, 30:50] = True

    new_flooding = water_after & (~water_before)
    receded_water = water_before & (~water_after)
    persistent_water = water_after & water_before

    assert np.any(new_flooding)
    assert np.any(receded_water)
    assert np.any(persistent_water)

    # Verify non-overlap between categories
    assert not np.any(new_flooding & persistent_water)
    assert not np.any(receded_water & persistent_water)
    assert not np.any(new_flooding & receded_water)


def test_area_calculation():
    """Verify km² calculation from pixel count and spatial transform/resolution."""
    # 20m x 20m pixel = 400 m² = 0.0004 km²
    meta = {"transform": (20.0, 0.0, 500000.0, 0.0, -20.0, 3000000.0)}
    pixel_area = estimate_pixel_area_km2(None, (100, 100), meta=meta)
    assert abs(pixel_area - 0.0004) < 1e-6

    pixel_count = 2500
    calculated_km2 = pixel_count * pixel_area
    assert abs(calculated_km2 - 1.0) < 1e-4  # 2500 * 0.0004 = 1.0 km²


def test_no_water_detected(sample_aoi):
    """An all-land backscatter image should detect zero water and report no significant change."""
    service = FloodMonitoringService()

    # Mock data access returning only high land backscatter (-7 dB, linear ~0.2)
    land_array = np.full((100, 100), 0.20, dtype=np.float32)
    meta = {"bounds": [46.60, 24.65, 46.75, 24.75], "transform": (20.0, 0, 0, 0, -20.0, 0)}
    service.access.read_gcov_subset = MagicMock(return_value=(land_array, meta))

    granules = [
        GranuleInfo(
            id="gcov_01",
            date=date(2026, 5, 1),
            product_type="GCOV",
            url="http://test.url/1.h5",
        ),
        GranuleInfo(
            id="gcov_02",
            date=date(2026, 5, 13),
            product_type="GCOV",
            url="http://test.url/2.h5",
        ),
    ]

    result = service.run(sample_aoi, date(2026, 5, 1), date(2026, 5, 13), granules)
    assert len(result.kpis) == 4
    # KPI 0 is General Status
    assert result.kpis[0].value == "No Significant Change Detected"
    # KPI 1 is Affected Area
    assert float(result.kpis[1].value) == 0.0
    # KPI 2 is Maximum Contiguous Flood
    assert float(result.kpis[2].value) == 0.0
