import React, { useEffect } from 'react';
import {
  MapContainer,
  TileLayer,
  GeoJSON,
  ScaleControl,
  useMap,
} from 'react-leaflet';
import L, { LatLngBoundsExpression } from 'leaflet';
import DrawTools from './DrawTools';
import ResultOverlay from './ResultOverlay';
import { ClassificationLegendItem } from '../../api/types';

// Fix default Leaflet icon paths in Vite
delete (L.Icon.Default.prototype as any)._getIconUrl;
L.Icon.Default.mergeOptions({
  iconRetinaUrl: 'https://unpkg.com/leaflet@1.9.4/dist/images/marker-icon-2x.png',
  iconUrl: 'https://unpkg.com/leaflet@1.9.4/dist/images/marker-icon.png',
  shadowUrl: 'https://unpkg.com/leaflet@1.9.4/dist/images/marker-shadow.png',
});

interface MapBoundsUpdaterProps {
  aoi?: GeoJSON.Feature | GeoJSON.FeatureCollection | GeoJSON.Polygon | null;
  bounds?: LatLngBoundsExpression;
}

const MapBoundsUpdater: React.FC<MapBoundsUpdaterProps> = ({ aoi, bounds }) => {
  const map = useMap();

  useEffect(() => {
    if (bounds) {
      map.fitBounds(bounds, { padding: [30, 30], maxZoom: 14 });
      return;
    }

    if (aoi) {
      try {
        const layer = L.geoJSON(aoi as any);
        const geoBounds = layer.getBounds();
        if (geoBounds.isValid()) {
          map.fitBounds(geoBounds, { padding: [30, 30], maxZoom: 14 });
        }
      } catch (err) {
        console.warn('Could not fit bounds to AOI:', err);
      }
    }
  }, [aoi, bounds, map]);

  return null;
};

export interface MapViewProps {
  aoi?: GeoJSON.Feature<GeoJSON.Polygon> | null;
  areaKm2?: number;
  onAreaSelected: (geoJson: GeoJSON.Feature<GeoJSON.Polygon> | null, areaKm2: number) => void;
  resultOverlayUrl?: string | null;
  resultBounds?: LatLngBoundsExpression | null;
  legend?: ClassificationLegendItem[];
  activeDrawType?: 'polygon' | 'rectangle' | null;
  onDrawComplete?: () => void;
}

export const MapView: React.FC<MapViewProps> = ({
  aoi,
  areaKm2,
  onAreaSelected,
  resultOverlayUrl,
  resultBounds,
  legend = [],
  activeDrawType,
  onDrawComplete,
}) => {
  // Compute bounds from aoi if resultBounds is not explicitly provided
  let effectiveBounds: LatLngBoundsExpression | null = resultBounds || null;
  if (!effectiveBounds && aoi && aoi.geometry && aoi.geometry.coordinates) {
    try {
      const coords = aoi.geometry.coordinates[0];
      const lats = coords.map((c) => c[1]);
      const lons = coords.map((c) => c[0]);
      const minLat = Math.min(...lats);
      const maxLat = Math.max(...lats);
      const minLon = Math.min(...lons);
      const maxLon = Math.max(...lons);
      effectiveBounds = [
        [minLat, minLon],
        [maxLat, maxLon],
      ];
    } catch {
      // ignore
    }
  }

  return (
    <div className="relative w-full h-[55vh] min-h-[420px] rounded-2xl overflow-hidden shadow-lg border border-slate-200">
      <MapContainer
        center={[24.7136, 46.6753]} // Default to Arabian Peninsula / regional center
        zoom={5}
        scrollWheelZoom={true}
        className="w-full h-full"
      >
        <TileLayer
          attribution='&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors'
          url="https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png"
          maxZoom={18}
        />

        <ScaleControl position="bottomleft" imperial={false} />

        {/* Bound updater helper */}
        <MapBoundsUpdater aoi={aoi} bounds={effectiveBounds || undefined} />

        {/* Draw Tools integration */}
        <DrawTools
          onAreaSelected={onAreaSelected}
          activeDrawType={activeDrawType}
          onDrawComplete={onDrawComplete}
          currentAreaKm2={areaKm2}
        />

        {/* Render AOI Boundary if present */}
        {aoi && (
          <GeoJSON
            key={JSON.stringify(aoi.geometry)}
            data={aoi as any}
            style={{
              color: '#0284c7', // Bright blue outline
              weight: 3,
              dashArray: '6, 8', // Blue dashed line
              fillColor: '#38bdf8',
              fillOpacity: 0.15,
            }}
          />
        )}

        {/* Render Result Overlay if available */}
        {resultOverlayUrl && effectiveBounds && (
          <ResultOverlay
            overlayUrl={resultOverlayUrl}
            bounds={effectiveBounds}
            legend={legend}
          />
        )}
      </MapContainer>
    </div>
  );
};

export default MapView;
