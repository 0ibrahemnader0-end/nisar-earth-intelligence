import React, { useEffect, useRef } from 'react';
import { useMap } from 'react-leaflet';
import L from 'leaflet';
import 'leaflet-draw';

export interface DrawToolsProps {
  onAreaSelected: (geoJson: GeoJSON.Feature<GeoJSON.Polygon> | null, areaKm2: number) => void;
  activeDrawType?: 'polygon' | 'rectangle' | null;
  onDrawComplete?: () => void;
  currentAreaKm2?: number;
}

/**
 * Calculates spherical area in square kilometers for a polygon coordinate ring [[lng, lat], ...]
 */
export function calculateAreaKm2(coords: [number, number][]): number {
  if (!coords || coords.length < 3) return 0;
  const RADIUS = 6371.0; // km
  let total = 0;
  const rad = (deg: number) => (deg * Math.PI) / 180;

  for (let i = 0; i < coords.length; i++) {
    const p1 = coords[i];
    const p2 = coords[(i + 1) % coords.length];
    const lon1 = rad(p1[0]);
    const lat1 = rad(p1[1]);
    const lon2 = rad(p2[0]);
    const lat2 = rad(p2[1]);
    total += (lon2 - lon1) * (2 + Math.sin(lat1) + Math.sin(lat2));
  }
  const area = Math.abs((total * RADIUS * RADIUS) / 2);
  return Math.round(area * 100) / 100;
}

export const DrawTools: React.FC<DrawToolsProps> = ({
  onAreaSelected,
  activeDrawType,
  onDrawComplete,
  currentAreaKm2,
}) => {
  const map = useMap();
  const drawnItemsRef = useRef<L.FeatureGroup>(new L.FeatureGroup());
  const currentDrawHandlerRef = useRef<L.Draw.Polygon | L.Draw.Rectangle | null>(null);

  useEffect(() => {
    const drawnItems = drawnItemsRef.current;
    map.addLayer(drawnItems);

    // Leaflet Draw control
    const drawControl = new L.Control.Draw({
      position: 'topright',
      draw: {
        polygon: {
          allowIntersection: false,
          showArea: true,
          shapeOptions: {
            color: '#0d9488',
            weight: 3,
            fillColor: '#14b8a6',
            fillOpacity: 0.2,
          },
        },
        rectangle: {
          shapeOptions: {
            color: '#0d9488',
            weight: 3,
            fillColor: '#14b8a6',
            fillOpacity: 0.2,
          },
        },
        circle: false,
        circlemarker: false,
        marker: false,
        polyline: false,
      },
      edit: {
        featureGroup: drawnItems,
        remove: true,
      },
    });

    map.addControl(drawControl);

    const handleCreated = (event: any) => {
      const layer = event.layer;
      drawnItems.clearLayers();
      drawnItems.addLayer(layer);

      const geoJson = layer.toGeoJSON() as GeoJSON.Feature<GeoJSON.Polygon>;
      let areaKm2 = 0;

      if (geoJson.geometry && geoJson.geometry.coordinates && geoJson.geometry.coordinates[0]) {
        const ring = geoJson.geometry.coordinates[0] as [number, number][];
        areaKm2 = calculateAreaKm2(ring);
      }

      onAreaSelected(geoJson, areaKm2);
      if (onDrawComplete) {
        onDrawComplete();
      }
    };

    const handleDeleted = () => {
      drawnItems.clearLayers();
      onAreaSelected(null, 0);
    };

    map.on(L.Draw.Event.CREATED, handleCreated);
    map.on(L.Draw.Event.DELETED, handleDeleted);

    return () => {
      map.removeControl(drawControl);
      map.off(L.Draw.Event.CREATED, handleCreated);
      map.off(L.Draw.Event.DELETED, handleDeleted);
      map.removeLayer(drawnItems);
    };
  }, [map, onAreaSelected, onDrawComplete]);

  // Programmatic drawing trigger from external buttons
  useEffect(() => {
    if (currentDrawHandlerRef.current) {
      currentDrawHandlerRef.current.disable();
      currentDrawHandlerRef.current = null;
    }

    if (activeDrawType === 'polygon') {
      const handler = new L.Draw.Polygon(map as any, {
        shapeOptions: {
          color: '#0d9488',
          weight: 3,
          fillColor: '#14b8a6',
          fillOpacity: 0.2,
        },
      });
      handler.enable();
      currentDrawHandlerRef.current = handler;
    } else if (activeDrawType === 'rectangle') {
      const handler = new L.Draw.Rectangle(map as any, {
        shapeOptions: {
          color: '#0d9488',
          weight: 3,
          fillColor: '#14b8a6',
          fillOpacity: 0.2,
        },
      });
      handler.enable();
      currentDrawHandlerRef.current = handler;
    }
  }, [activeDrawType, map]);

  return (
    <>
      {currentAreaKm2 !== undefined && currentAreaKm2 > 0 && (
        <div className="leaflet-bottom leaflet-left m-4 pointer-events-auto z-[1000]">
          <div className="bg-slate-900/90 text-white backdrop-blur px-3 py-1.5 rounded-lg text-xs font-semibold shadow-md flex items-center gap-2 border border-slate-700">
            <span className="w-2 h-2 rounded-full bg-teal-400" />
            <span>{currentAreaKm2.toLocaleString()} km²</span>
            {currentAreaKm2 > 2500 && (
              <span className="text-amber-400 font-normal">(&gt; 2,500 max)</span>
            )}
          </div>
        </div>
      )}
    </>
  );
};

export default DrawTools;
