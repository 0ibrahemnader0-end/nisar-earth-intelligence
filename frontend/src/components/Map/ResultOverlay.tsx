import React, { useState } from 'react';
import { ImageOverlay } from 'react-leaflet';
import { useTranslation } from 'react-i18next';
import { LatLngBoundsExpression } from 'leaflet';
import { ClassificationLegendItem } from '../../api/types';

export interface ResultOverlayProps {
  overlayUrl: string;
  bounds: LatLngBoundsExpression;
  legend?: ClassificationLegendItem[];
}

export const ResultOverlay: React.FC<ResultOverlayProps> = ({
  overlayUrl,
  bounds,
  legend = [],
}) => {
  const { t, i18n } = useTranslation();
  const [opacity, setOpacity] = useState<number>(0.7);
  const [isLegendOpen, setIsLegendOpen] = useState<boolean>(true);
  const isArabic = (i18n.language || 'ar').startsWith('ar');

  return (
    <>
      <ImageOverlay
        url={overlayUrl}
        bounds={bounds}
        opacity={opacity}
        zIndex={400}
      />

      {/* Floating UI overlay for Opacity & Legend */}
      <div className="leaflet-top leaflet-right m-3 pointer-events-auto z-[1000] flex flex-col gap-2 max-w-xs w-64">
        {/* Opacity Controller */}
        <div className="bg-white/95 backdrop-blur-md p-3 rounded-xl shadow-lg border border-slate-200/80 text-xs text-slate-800">
          <div className="flex items-center justify-between font-semibold mb-1.5">
            <span>{t('results.opacity')}</span>
            <span className="text-teal-700 font-mono">{Math.round(opacity * 100)}%</span>
          </div>
          <input
            type="range"
            min="0"
            max="1"
            step="0.05"
            value={opacity}
            onChange={(e) => setOpacity(parseFloat(e.target.value))}
            className="w-full accent-teal-600 cursor-pointer h-1.5 bg-slate-200 rounded-lg"
          />
        </div>

        {/* Classification Legend */}
        {legend && legend.length > 0 && (
          <div className="bg-white/95 backdrop-blur-md rounded-xl shadow-lg border border-slate-200/80 text-xs text-slate-800 overflow-hidden">
            <button
              type="button"
              onClick={() => setIsLegendOpen(!isLegendOpen)}
              className="w-full px-3 py-2 flex items-center justify-between font-bold bg-slate-50/80 hover:bg-slate-100/80 border-b border-slate-200/60 transition"
            >
              <span className="flex items-center gap-1.5">
                <span>🎨</span>
                <span>{t('results.legend')}</span>
              </span>
              <svg
                className={`w-3.5 h-3.5 transform transition-transform ${isLegendOpen ? 'rotate-180' : ''}`}
                fill="none"
                stroke="currentColor"
                viewBox="0 0 24 24"
              >
                <path strokeLinecap="round" strokeLinejoin="round" strokeWidth="2.5" d="M19 9l-7 7-7-7" />
              </svg>
            </button>

            {isLegendOpen && (
              <div className="p-3 space-y-2 max-h-48 overflow-y-auto">
                {legend.map((item, idx) => {
                  const label = isArabic ? item.label_ar || item.label_en : item.label_en;
                  return (
                    <div key={idx} className="flex items-center justify-between gap-2">
                      <div className="flex items-center gap-2 min-w-0">
                        <span
                          className="w-3.5 h-3.5 rounded flex-shrink-0 shadow-sm border border-black/10"
                          style={{ backgroundColor: item.color }}
                        />
                        <span className="truncate font-medium text-slate-700" title={label}>
                          {label}
                        </span>
                      </div>
                      {item.value_range && (
                        <span className="text-[11px] text-slate-400 font-mono flex-shrink-0">
                          {item.value_range}
                        </span>
                      )}
                    </div>
                  );
                })}
              </div>
            )}
          </div>
        )}
      </div>
    </>
  );
};

export default ResultOverlay;
