from app.services.earthquake import EarthquakeService
from app.services.flood import FloodMonitoringService
from app.services.soil_moisture import SoilMoistureService
from app.services.subsidence import SubsidenceService
from app.services.urban_change import UrbanChangeService

SERVICES = {
    "flood_monitoring": FloodMonitoringService(),
    "urban_change": UrbanChangeService(),
    "land_subsidence": SubsidenceService(),
    "earthquake_deformation": EarthquakeService(),
    "soil_moisture": SoilMoistureService(),
}

SERVICE_ALIASES = {
    "flood": "flood_monitoring",
    "flood_monitoring": "flood_monitoring",
    "urban": "urban_change",
    "urban_change": "urban_change",
    "subsidence": "land_subsidence",
    "land_subsidence": "land_subsidence",
    "earthquake": "earthquake_deformation",
    "earthquake_deformation": "earthquake_deformation",
    "soil_moisture": "soil_moisture",
}


def canonical_service_id(service_id: str) -> str:
    """Normalize service ID (e.g., 'flood' -> 'flood_monitoring')."""
    return SERVICE_ALIASES.get(service_id.lower().strip(), service_id)


def get_service(service_id: str):
    """Retrieve an analysis service instance by unique ID or alias, or raise ValueError."""
    cid = canonical_service_id(service_id)
    service = SERVICES.get(cid)
    if not service:
        raise ValueError(f"Unknown service: {service_id}")
    return service


# Alias for compatibility with job runner
get_service_runner = get_service


def get_all_services():
    """Return all registered NISAR analysis services."""
    return list(SERVICES.values())
