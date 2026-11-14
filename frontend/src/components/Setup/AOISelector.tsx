import React, { useState, useEffect, useRef } from 'react';
import { useTranslation } from 'react-i18next';
import { api } from '../../api/client';
import { GeocodeResult } from '../../api/types';
import { calculateAreaKm2 } from '../Map/DrawTools';

export interface AOISelectorProps {
  aoi: GeoJSON.Feature<GeoJSON.Polygon> | null;
  areaKm2: number;
  onAreaSelected: (geojson: GeoJSON.Feature<GeoJSON.Polygon> | null, areaKm2: number) => void;
  onStartDrawing?: (type: 'polygon' | 'rectangle') => void;
  activeDrawType?: 'polygon' | 'rectangle' | null;
}

export const AOISelector: React.FC<AOISelectorProps> = ({
  aoi,
  areaKm2,
  onAreaSelected,
  onStartDrawing,
  activeDrawType,
}) => {
  const { t } = useTranslation();
  const [searchQuery, setSearchQuery] = useState('');
  const [searchResults, setSearchResults] = useState<GeocodeResult[]>([]);
  const [isSearching, setIsSearching] = useState(false);
  const [isDropdownOpen, setIsDropdownOpen] = useState(false);
  const dropdownRef = useRef<HTMLDivElement>(null);

  const MAX_AOI_KM2 = 2500;
  const isTooLarge = areaKm2 > MAX_AOI_KM2;

  // Debounced geocoding search (500ms)
  useEffect(() => {
    if (!searchQuery.trim() || searchQuery.trim().length < 2) {
      setSearchResults([]);
      setIsDropdownOpen(false);
      setIsSearching(false);
      return;
    }

    setIsSearching(true);
    const handler = setTimeout(async () => {
      try {
        const results = await api.geocode(searchQuery.trim());
        setSearchResults(results || []);
        setIsDropdownOpen(true);
      } catch (err) {
        console.error('Geocode search failed:', err);
        setSearchResults([]);
      } finally {
        setIsSearching(false);
      }
    }, 500);

    return () => clearTimeout(handler);
  }, [searchQuery]);

  // Close dropdown on outside click
  useEffect(() => {
    const handleOutsideClick = (event: MouseEvent) => {
      if (dropdownRef.current && !dropdownRef.current.contains(event.target as Node)) {
        setIsDropdownOpen(false);
      }
    };
    document.addEventListener('mousedown', handleOutsideClick);
    return () => document.removeEventListener('mousedown', handleOutsideClick);
  }, []);

  const handleSelectPlace = (place: GeocodeResult) => {
    setIsDropdownOpen(false);
    setSearchQuery(place.display_name || place.name);

    let coords: [number, number][];

    if (place.bbox && place.bbox.length === 4) {
      const [minLat, minLon, maxLat, maxLon] = place.bbox;
      coords = [
        [minLon, minLat],
        [maxLon, minLat],
        [maxLon, maxLat],
        [minLon, maxLat],
        [minLon, minLat],
      ];
    } else {
      // Default ~10km bounding box around point
      const offset = 0.05; // roughly 5-6 km in degrees
      coords = [
        [place.lon - offset, place.lat - offset],
        [place.lon + offset, place.lat - offset],
        [place.lon + offset, place.lat + offset],
        [place.lon - offset, place.lat + offset],
        [place.lon - offset, place.lat - offset],
      ];
    }

    const calculatedArea = calculateAreaKm2(coords);
    const feature: GeoJSON.Feature<GeoJSON.Polygon> = {
      type: 'Feature',
      properties: { name: place.display_name || place.name },
      geometry: {
        type: 'Polygon',
        coordinates: [coords],
      },
    };

    onAreaSelected(feature, calculatedArea);
  };

  const handleClear = () => {
    onAreaSelected(null, 0);
    setSearchQuery('');
  };

  return (
    <div className="space-y-3">
      <div className="flex items-center justify-between">
        <h2 className="text-lg font-bold text-slate-800 flex items-center gap-2">
          <span className="w-2.5 h-2.5 rounded-full bg-teal-500" />
          {t('setup.defineArea')}
        </h2>

        {aoi && (
          <button
            type="button"
            onClick={handleClear}
            className="text-xs text-red-600 hover:text-red-700 font-medium hover:underline flex items-center gap-1"
          >
            <span>🗑️</span>
            <span>{t('setup.clearAOI')}</span>
          </button>
        )}
      </div>

      {/* Geocode Search Input with Dropdown */}
      <div className="relative" ref={dropdownRef}>
        <div className="relative">
          <input
            type="text"
            value={searchQuery}
            onChange={(e) => setSearchQuery(e.target.value)}
            onFocus={() => {
              if (searchResults.length > 0) setIsDropdownOpen(true);
            }}
            placeholder={t('setup.searchPlace')}
            className="w-full px-4 py-2.5 ps-10 pe-10 bg-white border border-slate-200 rounded-xl text-sm focus:outline-none focus:ring-2 focus:ring-teal-500/20 focus:border-teal-500 shadow-sm"
          />
          <span className="absolute start-3 top-1/2 -translate-y-1/2 text-slate-400 text-sm">
            🔍
          </span>
          {isSearching && (
            <span className="absolute end-3 top-1/2 -translate-y-1/2">
              <span className="w-4 h-4 border-2 border-teal-600 border-t-transparent rounded-full animate-spin inline-block" />
            </span>
          )}
        </div>

        {/* Dropdown Results */}
        {isDropdownOpen && searchResults.length > 0 && (
          <div className="absolute z-50 w-full mt-1.5 bg-white border border-slate-200 rounded-xl shadow-xl max-h-60 overflow-y-auto divide-y divide-slate-100">
            {searchResults.map((result, idx) => (
              <button
                key={idx}
                type="button"
                onClick={() => handleSelectPlace(result)}
                className="w-full px-4 py-2.5 text-start hover:bg-teal-50/70 transition flex flex-col text-xs text-slate-700"
              >
                <span className="font-semibold text-slate-900">{result.name}</span>
                <span className="text-[11px] text-slate-400 truncate mt-0.5">
                  {result.display_name}
                </span>
              </button>
            ))}
          </div>
        )}
      </div>

      {/* Drawing Toolbar and Status */}
      <div className="flex flex-wrap items-center justify-between gap-3 pt-1">
        <div className="flex items-center gap-2">
          <button
            type="button"
            onClick={() => onStartDrawing && onStartDrawing('polygon')}
            className={`inline-flex items-center gap-1.5 px-3 py-2 rounded-lg text-xs font-semibold border transition ${
              activeDrawType === 'polygon'
                ? 'bg-teal-600 text-white border-teal-600 shadow-sm'
                : 'bg-white hover:bg-slate-50 text-slate-700 border-slate-200 shadow-sm'
            }`}
          >
            <span>🔷</span>
            <span>{t('setup.drawPolygon')}</span>
          </button>

          <button
            type="button"
            onClick={() => onStartDrawing && onStartDrawing('rectangle')}
            className={`inline-flex items-center gap-1.5 px-3 py-2 rounded-lg text-xs font-semibold border transition ${
              activeDrawType === 'rectangle'
                ? 'bg-teal-600 text-white border-teal-600 shadow-sm'
                : 'bg-white hover:bg-slate-50 text-slate-700 border-slate-200 shadow-sm'
            }`}
          >
            <span>⬛</span>
            <span>{t('setup.drawRectangle')}</span>
          </button>
        </div>

        {/* Area Size Badge */}
        {aoi && areaKm2 > 0 && (
          <div className="inline-flex items-center gap-2 px-3 py-1.5 rounded-lg bg-slate-100 text-slate-700 text-xs font-medium border border-slate-200">
            <span>{t('setup.areaSize')}:</span>
            <span className="font-bold text-slate-900 font-mono">
              {areaKm2.toLocaleString()} {t('common.km2')}
            </span>
          </div>
        )}
      </div>

      {/* Warning if AOI > 2500 km² */}
      {isTooLarge && (
        <div className="p-3 bg-amber-50 border border-amber-200 text-amber-800 rounded-xl text-xs flex items-center gap-2">
          <span className="text-base flex-shrink-0">⚠️</span>
          <span>{t('setup.aoiTooLarge', { max: MAX_AOI_KM2 })}</span>
        </div>
      )}

      {/* Instruction text if no AOI */}
      {!aoi && (
        <p className="text-xs text-slate-500 italic">
          💡 {t('setup.defineArea')} — {t('setup.searchPlace')} أو استخدم أدوات الرسم على الخريطة.
        </p>
      )}
    </div>
  );
};

export default AOISelector;
