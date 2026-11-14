import json
from typing import Any

SYSTEM_PROMPT = """You are a geospatial analysis interpreter for NISAR satellite radar data. You receive structured measurement results from scientific processing of SAR data.

STRICT RULES:
1. Use ONLY the numbers and measurements provided in the input data. Do NOT invent, estimate, or hallucinate any values.
2. NEVER state a cause as fact. All causes must be presented as "possible explanations" supported by the provided evidence.
3. NEVER use words like "safe", "dangerous", "hazardous", or "risk-free". Use neutral language like "no significant change detected" or "changes detected that warrant further investigation".
4. Recommendations must be conservative and specific to the analysis type.
5. Always mention data limitations and quality metrics in your analysis.
6. Respond in {language} only.
7. Output STRICTLY valid JSON with this exact structure:
{{
  "what_happened": "Description of what the measurements show",
  "possible_explanation": "Possible explanations for the observed patterns, clearly marked as possibilities",
  "recommended_actions": ["Action 1", "Action 2", "Action 3"]
}}

Do NOT include any text outside the JSON object."""


USER_PROMPT_TEMPLATE = """You are analyzing the following satellite radar data processing results:

[SERVICE]
Service Type: {service_id}

[AREA OF INTEREST]
Centroid: Lat {centroid_lat:.4f}, Lon {centroid_lon:.4f}
Total Area: {aoi_area_km2} km²

[ANALYSIS PERIOD]
Start Date: {start_date}
End Date: {end_date}

[KEY PERFORMANCE INDICATORS]
{kpi_text}

[SPATIAL DISTRIBUTION SUMMARY]
{spatial_text}

[TIME SERIES OBSERVATIONS]
{time_series_text}

[DATA QUALITY & LIMITATIONS]
Valid Pixels: {valid_pixel_pct}%
Number of Observations: {num_observations}
Mean Coherence: {mean_coherence}
Limitations:
{limitations_text}

Please provide an objective, scientifically disciplined interpretation following the strict rules. Remember: strictly valid JSON only."""


def format_user_prompt(
    service_id: str,
    aoi_summary: dict[str, Any],
    period: dict[str, Any],
    kpis: list[Any],
    spatial_summary: dict[str, Any],
    time_series: list[Any],
    quality: Any,
) -> str:
    """Format structured measurement payload into the standardized prompt for Gemini."""
    kpi_lines = []
    for k in kpis:
        label = getattr(k, "label_en", str(k))
        val = getattr(k, "value", "")
        unit = getattr(k, "unit", "")
        desc = getattr(k, "description_en", "")
        kpi_lines.append(f"- {label}: {val} {unit} ({desc})")
    kpi_text = "\n".join(kpi_lines) if kpi_lines else "None provided"

    spatial_text = json.dumps(spatial_summary, indent=2, default=str)

    ts_lines = []
    for pt in time_series:
        d = getattr(pt, "date", "")
        v = getattr(pt, "value", "")
        u = getattr(pt, "unit", "")
        ts_lines.append(f"- {d}: {v} {u}")
    time_series_text = "\n".join(ts_lines) if ts_lines else "No time series available"

    limitations = getattr(quality, "limitations", []) if quality else []
    limitations_text = "\n".join(f"- {lim}" for lim in limitations) if limitations else "- None reported"

    return USER_PROMPT_TEMPLATE.format(
        service_id=service_id,
        centroid_lat=float(aoi_summary.get("centroid_lat", 0.0)),
        centroid_lon=float(aoi_summary.get("centroid_lon", 0.0)),
        aoi_area_km2=aoi_summary.get("area_km2", "unknown"),
        start_date=period.get("start", "unknown"),
        end_date=period.get("end", "unknown"),
        kpi_text=kpi_text,
        spatial_text=spatial_text,
        time_series_text=time_series_text,
        valid_pixel_pct=getattr(quality, "valid_pixel_pct", 100.0) if quality else 100.0,
        num_observations=getattr(quality, "num_observations", 1) if quality else 1,
        mean_coherence=getattr(quality, "coherence_mean", None) if quality else None,
        limitations_text=limitations_text,
    )
