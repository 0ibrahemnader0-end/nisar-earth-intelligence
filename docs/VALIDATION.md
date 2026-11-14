# Validation Plans

This document describes how to validate each analysis service against known reference events.

## General Validation Approach

1. **Synthetic Data Testing**: Unit tests use synthetic numpy arrays with known patterns to verify algorithm correctness (thresholding, area calculation, classification). These are clearly labeled as test fixtures and never shown in the product.

2. **Known Event Validation**: Each service should be validated against at least one well-documented event where ground truth or trusted reference data exists.

3. **Cross-Reference**: Results should be compared with established tools (e.g., SNAP, ISCE2) and published studies when possible.

---

## Flood Monitoring

### Algorithm
- Water detection via Otsu adaptive thresholding on GCOV HH backscatter (dB)
- Water bodies have characteristically low radar backscatter (< -15 to -20 dB in L-band)

### Validation Plan

#### Test Case 1: Known Flood Event
- **Event**: Select a well-documented flood event (e.g., Pakistan 2025-2026 monsoon floods, or any major river flood during NISAR operational period)
- **Reference Data**: Copernicus Emergency Management Service (CEMS) flood delineation maps, Sentinel-1 based flood maps
- **Metrics**: 
  - Overall accuracy (% correctly classified pixels)
  - Commission error (false positive flood detections)
  - Omission error (missed flooded areas)
  - IoU (Intersection over Union) with reference flood extent

#### Test Case 2: Permanent Water Bodies
- **Location**: A large lake or reservoir (e.g., Lake Mead, Dead Sea)
- **Expected Result**: Consistent water detection across all dates
- **Metric**: Temporal stability of water extent (< 5% variation for stable water bodies)

#### Test Case 3: No-Flood Baseline
- **Location**: Desert area (e.g., Arabian Peninsula interior)
- **Expected Result**: No water detected
- **Metric**: Zero false positive rate in known dry areas

### Known Limitations
- L-band penetrates vegetation → may miss flooding under dense forest canopy
- Wind roughening of water surface increases backscatter → possible false negatives
- Urban flooding detection is challenging due to double-bounce effects

---

## Urban Change Detection

### Algorithm
- Log-ratio change detection between two GCOV acquisitions
- Threshold: |log-ratio| > 3 dB considered significant change
- Morphological cleaning and minimum area filter (0.01 km²)

### Validation Plan

#### Test Case 1: Known Construction Site
- **Location**: A large development project visible in optical imagery (e.g., NEOM in Saudi Arabia, new airport construction)
- **Reference Data**: High-resolution optical imagery (Google Earth timeline), construction records
- **Metrics**:
  - Detection rate of known construction areas
  - Spatial accuracy of change boundaries

#### Test Case 2: Stable Urban Area
- **Location**: Established city center with no significant construction
- **Expected Result**: No significant change detected
- **Metric**: False positive rate < 1%

#### Test Case 3: Agricultural Change (negative test)
- **Location**: Agricultural area with seasonal crop changes
- **Expected Result**: System should distinguish urban change from seasonal vegetation patterns
- **Note**: L-band is less sensitive to vegetation changes than C-band, which helps

### Known Limitations
- 3 dB threshold is empirical; may need adjustment for different land cover types
- Cannot distinguish construction from demolition without additional context
- Temporal baseline between acquisitions affects sensitivity

---

## Land Subsidence

### Algorithm
- Line-of-sight displacement from GUNW unwrapped phase
- Wavelength: 24.0 cm (L-band, 1.257 GHz)
- Displacement = (phase × wavelength) / (4π)
- Coherence masking (threshold: 0.3)
- Reference point subtraction (stable area with highest coherence)

### Validation Plan

#### Test Case 1: Known Subsidence Area
- **Location**: Central Valley, California (well-documented groundwater-driven subsidence)
- **Reference Data**: USGS subsidence monitoring, GPS/GNSS station data, published InSAR studies
- **Metrics**:
  - Displacement magnitude accuracy (compare with GPS)
  - Spatial pattern correlation with reference subsidence maps

#### Test Case 2: Tectonic Deformation
- **Location**: Area with known tectonic displacement (if a notable earthquake occurs during NISAR operation)
- **Reference Data**: USGS earthquake reports, GNSS displacement measurements
- **Metric**: Peak displacement magnitude within 20% of reference

#### Test Case 3: Stable Terrain
- **Location**: Bedrock outcrop area with no expected deformation
- **Expected Result**: Displacement < 2 mm (within noise level)
- **Metric**: Standard deviation of displacement in stable area

### Known Limitations
- Single-pair InSAR: atmospheric phase delay is not removed → systematic errors of 5-10 mm possible
- Coherence loss in vegetated areas limits spatial coverage
- Unwrapping errors possible in areas of rapid deformation
- LOS displacement ≠ vertical displacement (incidence angle correction needed for vertical component)

---

## Cross-Service Validation

### Area Calculation Accuracy
- Define a known polygon (e.g., country/state boundary) and verify area calculation matches reference
- Compare km² output with shapely area calculation on the same geometry

### Map Overlay Alignment
- Verify overlay PNG aligns correctly with basemap by checking known landmarks
- Test at multiple zoom levels

### KPI Consistency
- Verify that "Affected Area" percentage matches the ratio of changed pixels to total valid pixels
- Verify that "Maximum Change" value exists in the actual data (not invented)

---

## Running Validation Tests

```bash
cd backend
pytest tests/ -v --tb=long

# Specific service tests
pytest tests/test_flood.py -v
pytest tests/test_urban.py -v
pytest tests/test_subsidence.py -v
pytest tests/test_ai.py -v
```

## Reporting Issues

When reporting validation issues, include:
1. Service type and parameters (AOI, date range)
2. Expected vs. actual results
3. Reference data source
4. Screenshots of overlay alignment (if applicable)
