import React from 'react';
import { useTranslation } from 'react-i18next';
import { KPI } from '../../api/types';

export interface KPICardsProps {
  kpis?: KPI[];
  status?: string;
  affectedArea?: { value: number | string; percentage?: number };
  maxChange?: { value: number | string; unit?: string };
  period?: { start?: string; end?: string; count?: number };
}

export const KPICards: React.FC<KPICardsProps> = ({
  kpis,
  status,
  affectedArea,
  maxChange,
  period,
}) => {
  const { t, i18n } = useTranslation();
  const isArabic = (i18n.language || 'ar').startsWith('ar');

  // Fallback defaults if kpis array is not passed or has fewer items
  const kpiList = kpis && kpis.length >= 4 ? kpis : [
    {
      id: 'general_status',
      label_en: 'General Status',
      label_ar: 'الحالة العامة',
      value: status || t('status.noChange'),
      status_type: status?.includes('investigation') || status?.includes('تحقيق')
        ? 'danger'
        : status?.includes('change') || status?.includes('تغيير')
        ? 'warning'
        : 'normal',
    },
    {
      id: 'affected_area',
      label_en: 'Affected Area',
      label_ar: 'المنطقة المتأثرة',
      value: affectedArea?.value ?? '0',
      unit: t('common.km2'),
      change_percentage: affectedArea?.percentage,
    },
    {
      id: 'max_change',
      label_en: 'Maximum Change',
      label_ar: 'أقصى تغيير',
      value: maxChange?.value ?? '0',
      unit: maxChange?.unit ?? t('common.mm'),
    },
    {
      id: 'analysis_period',
      label_en: 'Analysis Period',
      label_ar: 'فترة التحليل',
      value: period?.count ? `${period.count}` : '1',
      unit: t('results.observations'),
      description_en: period?.start && period?.end ? `${period.start} to ${period.end}` : undefined,
      description_ar: period?.start && period?.end ? `من ${period.start} إلى ${period.end}` : undefined,
    },
  ];

  const getStatusColor = (statusType?: string) => {
    switch (statusType) {
      case 'danger':
      case 'red':
        return {
          bg: 'bg-rose-50 text-rose-700 border-rose-200',
          badge: 'bg-rose-600 text-white',
          icon: '🔴',
        };
      case 'warning':
      case 'amber':
        return {
          bg: 'bg-amber-50 text-amber-700 border-amber-200',
          badge: 'bg-amber-500 text-white',
          icon: '🟡',
        };
      case 'normal':
      case 'success':
      case 'green':
      default:
        return {
          bg: 'bg-emerald-50 text-emerald-700 border-emerald-200',
          badge: 'bg-emerald-600 text-white',
          icon: '🟢',
        };
    }
  };

  return (
    <div
      data-testid="kpi-cards-grid"
      className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4"
    >
      {kpiList.slice(0, 4).map((kpi, idx) => {
        const label = isArabic ? kpi.label_ar || kpi.label_en : kpi.label_en || kpi.label_ar;
        const desc = isArabic ? kpi.description_ar : kpi.description_en;
        const color = getStatusColor(kpi.status_type);

        return (
          <div
            key={kpi.id || idx}
            data-testid={`kpi-card-${idx}`}
            className="kpi-card bg-white rounded-2xl p-5 border border-slate-200 shadow-sm flex flex-col justify-between"
          >
            {/* Header label & Icon */}
            <div className="flex items-center justify-between mb-3">
              <span className="text-xs font-bold text-slate-500 tracking-wider uppercase">
                {label}
              </span>
              <span className="text-lg" role="img" aria-label="indicator">
                {idx === 0 ? color.icon : idx === 1 ? '📐' : idx === 2 ? '📊' : '📅'}
              </span>
            </div>

            {/* Value & Unit */}
            <div className="flex items-baseline gap-2 mb-1">
              <span className="text-2xl sm:text-3xl font-extrabold text-slate-900 font-mono tracking-tight">
                {kpi.value}
              </span>
              {kpi.unit && (
                <span className="text-sm font-semibold text-slate-500">
                  {kpi.unit}
                </span>
              )}
            </div>

            {/* Percentage or Description */}
            <div className="pt-2 text-xs">
              {kpi.change_percentage !== undefined && (
                <span className="inline-flex items-center gap-1 font-semibold text-teal-700 bg-teal-50 px-2 py-0.5 rounded">
                  <span>{kpi.change_percentage > 0 ? '↑' : '↓'}</span>
                  <span>{Math.abs(kpi.change_percentage)}%</span>
                </span>
              )}
              {desc && (
                <span className="text-slate-400 block truncate" title={desc}>
                  {desc}
                </span>
              )}
            </div>
          </div>
        );
      })}
    </div>
  );
};

export default KPICards;
