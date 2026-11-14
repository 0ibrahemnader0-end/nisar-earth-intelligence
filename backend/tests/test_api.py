from unittest.mock import AsyncMock, MagicMock, patch
import httpx
import pytest
from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


def test_health_endpoint():
    """Verify that the health check endpoint returns 200 and expected schema fields."""
    response = client.get("/api/health")
    assert response.status_code == 200

    data = response.json()
    assert data["status"] == "operational"
    assert data["auth"] in ("ok", "missing", "failed")
    assert data["gemini"] in ("available", "unavailable")
    assert "version" in data


def test_services_endpoint():
    """Verify that exactly 5 NISAR services are exposed with their operational statuses."""
    response = client.get("/api/services")
    assert response.status_code == 200

    services = response.json()
    assert len(services) == 5

    status_by_id = {s["id"]: s["status"] for s in services}
    assert status_by_id["flood_monitoring"] == "available"
    assert status_by_id["urban_change"] == "available"
    assert status_by_id["land_subsidence"] == "available"
    assert status_by_id["earthquake_deformation"] == "in_development"
    assert status_by_id["soil_moisture"] == "in_development"


def test_geocode_endpoint():
    """Verify geocoding endpoint parses Nominatim responses into normalized geo payloads."""
    mock_nominatim_data = [
        {
            "name": "Riyadh",
            "display_name": "Riyadh, Riyadh Province, Saudi Arabia",
            "lat": "24.7136",
            "lon": "46.6753",
            "boundingbox": ["24.5", "24.9", "46.5", "46.9"],
            "type": "city",
        }
    ]

    mock_response = MagicMock()
    mock_response.status_code = 200
    mock_response.json.return_value = mock_nominatim_data
    mock_response.raise_for_status = MagicMock()

    with patch("httpx.AsyncClient.get", new_callable=AsyncMock) as mock_get:
        mock_get.return_value = mock_response
        response = client.get("/api/geocode", params={"q": "Riyadh"})

        assert response.status_code == 200
        results = response.json()
        assert len(results) == 1
        assert results[0]["name"] == "Riyadh"
        assert abs(results[0]["lat"] - 24.7136) < 1e-4
        assert abs(results[0]["lon"] - 46.6753) < 1e-4
        assert results[0]["bbox"] == [24.5, 24.9, 46.5, 46.9]


def test_create_job_invalid_service():
    """Verify that attempting to create a job with an unknown service yields HTTP 400."""
    payload = {
        "service": "non_existent_service",
        "aoi": {
            "type": "Polygon",
            "coordinates": [[[46.6, 24.6], [46.7, 24.6], [46.7, 24.7], [46.6, 24.7], [46.6, 24.6]]],
        },
        "start": "2026-05-01",
        "end": "2026-05-15",
        "lang": "en",
    }
    response = client.post("/api/jobs", json=payload)
    assert response.status_code == 400
    err = response.json()
    assert "Invalid service" in str(err) or "Unknown service" in str(err)


def test_create_job_in_development():
    """Verify that launching a job for an in-development service yields HTTP 400."""
    payload = {
        "service": "earthquake_deformation",
        "aoi": {
            "type": "Polygon",
            "coordinates": [[[46.6, 24.6], [46.7, 24.6], [46.7, 24.7], [46.6, 24.7], [46.6, 24.6]]],
        },
        "start": "2026-05-01",
        "end": "2026-05-15",
        "lang": "en",
    }
    response = client.post("/api/jobs", json=payload)
    assert response.status_code == 400
    err = response.json()
    assert "in development" in str(err).lower()
