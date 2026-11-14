from datetime import date
import numpy as np
import pytest
from shapely.geometry import Polygon

from app.models.schemas import GranuleInfo


@pytest.fixture
def synthetic_backscatter() -> np.ndarray:
    """
    Generate a 100x100 linear backscatter power array with known water and land regions.
    Water: -20 dB (linear ~ 0.01) in center [30:70, 30:70].
    Land: -6 dB (linear ~ 0.25) elsewhere, with minor realistic noise.
    """
    np.random.seed(42)
    # Background land: -6 dB +/- 1 dB
    arr = np.random.normal(loc=0.25, scale=0.02, size=(100, 100)).clip(0.1, 0.5)

    # Water patch: -20 dB +/- 0.5 dB (linear ~ 0.01)
    water_patch = np.random.normal(loc=0.01, scale=0.001, size=(40, 40)).clip(0.005, 0.02)
    arr[30:70, 30:70] = water_patch
    return arr.astype(np.float32)


@pytest.fixture
def synthetic_phase() -> np.ndarray:
    """
    Generate a 100x100 unwrapped phase array with a known localized subsidence bowl.
    Center [35:65, 35:65] has negative phase (downward displacement).
    """
    arr = np.zeros((100, 100), dtype=np.float32)
    # Gaussian subsidence depression in center
    y, x = np.ogrid[-50:50, -50:50]
    r2 = x * x + y * y
    sigma2 = 15.0 ** 2
    # Peak unwrapped phase around -1.5 rad (corresponds to approx -28.5 mm subsidence)
    arr = -1.5 * np.exp(-r2 / (2 * sigma2))
    return arr.astype(np.float32)


@pytest.fixture
def synthetic_coherence() -> np.ndarray:
    """
    Generate a 100x100 interferometric coherence array (0.0 to 1.0).
    Most of image is high coherence (~0.85), with noisy low-coherence borders (<0.25).
    """
    np.random.seed(42)
    coh = np.random.normal(loc=0.85, scale=0.05, size=(100, 100)).clip(0.35, 0.99)
    # Low coherence border region
    coh[:15, :] = np.random.uniform(0.05, 0.25, size=(15, 100))
    return coh.astype(np.float32)


@pytest.fixture
def sample_aoi() -> Polygon:
    """Small test area of interest polygon (approx 10x10 km in Riyadh region)."""
    return Polygon([
        (46.60, 24.65),
        (46.75, 24.65),
        (46.75, 24.75),
        (46.60, 24.75),
        (46.60, 24.65),
    ])


@pytest.fixture
def mock_granule_info() -> GranuleInfo:
    """Mock GranuleInfo object for unit testing."""
    return GranuleInfo(
        id="NISAR_L2_PR_GCOV_001_001_A_045_20260501T120000",
        date=date(2026, 5, 1),
        product_type="GCOV",
        url="https://asf.alaska.edu/nisar/gcov_01.h5",
        bounds=[46.60, 24.65, 46.75, 24.75],
    )
