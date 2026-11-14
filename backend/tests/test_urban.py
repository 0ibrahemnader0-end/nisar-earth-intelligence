from datetime import date
from unittest.mock import MagicMock

import numpy as np
import pytest

from app.models.schemas import GranuleInfo
from app.services.urban_change import (
    UrbanChangeService,
    apply_change_threshold,
    clean_change_mask,
    compute_log_ratio,
)


def test_log_ratio_computation():
    """Verify log-ratio decibel calculation matches physical formula: 10 * log10(after / before)."""
    before = np.array([[0.1, 0.2], [0.4, 1.0]], dtype=np.float32)
    after = np.array([[0.2, 0.2], [0.2, 10.0]], dtype=np.float32)

    ratio = compute_log_ratio(before, after)

    # 0.2 / 0.1 = 2 -> 10 * log10(2) ≈ 3.0103 dB
    assert abs(ratio[0, 0] - 3.0103) < 1e-3
    # 0.2 / 0.2 = 1 -> 0.0 dB
    assert abs(ratio[0, 1] - 0.0) < 1e-3
    # 0.2 / 0.4 = 0.5 -> 10 * log10(0.5) ≈ -3.0103 dB
    assert abs(ratio[1, 0] - (-3.0103)) < 1e-3
    # 10.0 / 1.0 = 10 -> 10 * log10(10) = 10.0 dB
    assert abs(ratio[1, 1] - 10.0) < 1e-3


def test_change_detection_threshold():
    """Verify 3 dB threshold correctly delineates increase, decrease, and stable backscatter."""
    log_ratio = np.array([[-4.0, -2.5], [1.5, 3.8]], dtype=np.float32)
    inc, dec = apply_change_threshold(log_ratio, threshold_db=3.0)

    # -4.0 dB is significant decrease (< -3.0)
    assert dec[0, 0] and not inc[0, 0]
    # -2.5 dB is stable / insignificant
    assert not dec[0, 1] and not inc[0, 1]
    # 1.5 dB is stable
    assert not dec[1, 0] and not inc[1, 0]
    # 3.8 dB is significant increase (> +3.0)
    assert inc[1, 1] and not dec[1, 1]


def test_morphological_cleaning():
    """Verify speckle filtering and minimum connected component area thresholding."""
    mask = np.zeros((100, 100), dtype=bool)

    # 1. Single isolated pixel (speckle noise)
    mask[10, 10] = True

    # 2. Small cluster of 2x2 = 4 pixels (area = 4 * 0.0004 = 0.0016 km² < 0.01 km²)
    mask[20:22, 20:22] = True

    # 3. Significant urban patch 10x10 = 100 pixels (area = 100 * 0.0004 = 0.04 km² > 0.01 km²)
    mask[50:60, 50:60] = True

    pixel_area_km2 = 0.0004
    cleaned = clean_change_mask(mask, pixel_area_km2=pixel_area_km2, min_area_km2=0.01)

    # Isolated pixel and small cluster must be removed
    assert not cleaned[10, 10]
    assert not np.any(cleaned[20:22, 20:22])

    # Significant patch must be preserved
    assert np.any(cleaned[50:60, 50:60])
    assert np.count_nonzero(cleaned[50:60, 50:60]) >= 60


def test_no_change_scenario(sample_aoi):
    """Identical before and after backscatter scenes must yield no detected changes."""
    service = UrbanChangeService()

    base_array = np.full((100, 100), 0.25, dtype=np.float32)
    meta = {"bounds": [46.60, 24.65, 46.75, 24.75], "transform": (20.0, 0, 0, 0, -20.0, 0)}

    # Mock access returning identical data for both dates
    service.access.read_gcov_subset = MagicMock(return_value=(base_array, meta))

    granules = [
        GranuleInfo(
            id="gcov_01",
            date=date(2026, 4, 1),
            product_type="GCOV",
            url="http://test.url/1.h5",
        ),
        GranuleInfo(
            id="gcov_02",
            date=date(2026, 4, 25),
            product_type="GCOV",
            url="http://test.url/2.h5",
        ),
    ]

    result = service.run(sample_aoi, date(2026, 4, 1), date(2026, 4, 25), granules)
    assert len(result.kpis) == 4
    assert result.kpis[0].value == "No Significant Change Detected"
    assert float(result.kpis[1].value) == 0.0
    assert float(result.kpis[2].value) == 0.0
