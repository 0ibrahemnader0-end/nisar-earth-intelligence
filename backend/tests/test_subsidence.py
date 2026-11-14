import numpy as np
import pytest

from app.services.subsidence import (
    NISAR_L_BAND_WAVELENGTH_M,
    apply_coherence_mask,
    apply_reference_point,
    classify_displacement,
    phase_to_displacement,
)


def test_phase_to_displacement():
    """Verify phase-to-displacement conversion using NISAR L-band wavelength (0.2384 m)."""
    # 2*pi radians should correspond to exactly half wavelength in LOS: 238.4 / 2 = 119.2 mm
    phase_2pi = np.array([2.0 * np.pi], dtype=np.float32)
    disp = phase_to_displacement(phase_2pi, wavelength_m=NISAR_L_BAND_WAVELENGTH_M)
    assert abs(disp[0] - 119.2) < 1e-3

    # -pi radians -> -238.4 / 4 = -59.6 mm
    phase_minus_pi = np.array([-np.pi], dtype=np.float32)
    disp_neg = phase_to_displacement(phase_minus_pi, wavelength_m=NISAR_L_BAND_WAVELENGTH_M)
    assert abs(disp_neg[0] - (-59.6)) < 1e-3


def test_coherence_masking():
    """Verify that pixels below coherence threshold 0.3 are discarded (set to NaN)."""
    disp = np.array([10.0, 20.0, 30.0, 40.0], dtype=np.float32)
    coh = np.array([0.15, 0.29, 0.30, 0.85], dtype=np.float32)

    masked = apply_coherence_mask(disp, coh, threshold=0.3)

    assert np.isnan(masked[0])
    assert np.isnan(masked[1])
    assert not np.isnan(masked[2]) and abs(masked[2] - 30.0) < 1e-5
    assert not np.isnan(masked[3]) and abs(masked[3] - 40.0) < 1e-5


def test_reference_point_subtraction():
    """Verify relative displacement calibration against highest coherence reference zone."""
    # Create displacement with constant +15 mm bias
    disp = np.full((10, 10), 15.0, dtype=np.float32)
    disp[5, 5] = 5.0  # subsidence feature

    coh = np.full((10, 10), 0.5, dtype=np.float32)
    # Define stable reference area with very high coherence
    coh[0:2, 0:2] = 0.95

    calibrated = apply_reference_point(disp, coh, top_percentile=90.0)

    # Reference zone should now be calibrated around 0.0 mm
    ref_vals = calibrated[0:2, 0:2]
    assert np.all(np.abs(ref_vals) < 1e-4)

    # Feature at [5, 5] should now be 5.0 - 15.0 = -10.0 mm
    assert abs(calibrated[5, 5] - (-10.0)) < 1e-4


def test_classification_ranges():
    """Verify displacement values map accurately to the 6 discrete legend categories."""
    disp_samples = np.array([
        -25.0,  # Class 1: > 20 mm subsidence
        -15.0,  # Class 2: 10-20 mm subsidence
        -7.0,   # Class 3: 5-10 mm subsidence
        -3.5,   # Class 4: 2-5 mm subsidence
        0.5,    # Class 5: -2 to 2 mm stable
        6.0,    # Class 6: > 2 mm uplift
    ], dtype=np.float32)

    classes = classify_displacement(disp_samples)

    assert classes[0] == 1
    assert classes[1] == 2
    assert classes[2] == 3
    assert classes[3] == 4
    assert classes[4] == 5
    assert classes[5] == 6
