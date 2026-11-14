import React from 'react';
import { useTranslation } from 'react-i18next';
import { ServiceInfo } from '../../api/types';

interface ServiceDefinition {
  id: string;
  icon: string;
  nameKey: string;
  descKey: string;
  status: 'available' | 'development';
  tooltipKey?: string;
}

const DEFAULT_SERVICES: ServiceDefinition[] = [
  {
    id: 'flood',
    icon: '🌊',
    nameKey: 'services.flood.name',
    descKey: 'services.flood.description',
    status: 'available',
  },
  {
    id: 'urban',
    icon: '🏗️',
    nameKey: 'services.urban.name',
    descKey: 'services.urban.description',
    status: 'available',
  },
  {
    id: 'subsidence',
    icon: '📉',
    nameKey: 'services.subsidence.name',
    descKey: 'services.subsidence.description',
    status: 'available',
  },
  {
    id: 'earthquake',
    icon: '🌍',
    nameKey: 'services.earthquake.name',
    descKey: 'services.earthquake.description',
    status: 'development',
  },
  {
    id: 'soil_moisture',
    icon: '💧',
    nameKey: 'services.soilMoisture.name',
    descKey: 'services.soilMoisture.description',
    status: 'development',
    tooltipKey: 'services.soilMoisture.description',
  },
];

export interface ServicePickerProps {
  selectedService: string | null;
  onSelect: (serviceId: string) => void;
  availableServices?: ServiceInfo[];
}

export const ServicePicker: React.FC<ServicePickerProps> = ({
  selectedService,
  onSelect,
  availableServices,
}) => {
  const { t, i18n } = useTranslation();
  const isArabic = (i18n.language || 'ar').startsWith('ar');

  // Map services based on backend list if available or fallback to defaults
  const servicesList = DEFAULT_SERVICES.map((def) => {
    const backendService = availableServices?.find(
      (s) =>
        s.id === def.id ||
        s.id.toLowerCase() === def.id.toLowerCase() ||
        def.id.startsWith(s.id) ||
        s.id.startsWith(def.id)
    );
    if (backendService) {
      return {
        ...def,
        name: isArabic ? backendService.name_ar : backendService.name_en,
        desc: isArabic ? backendService.description_ar : backendService.description_en,
        status: (backendService.status === 'available' ? 'available' : 'development') as 'available' | 'development',
      };
    }
    return {
      ...def,
      name: t(def.nameKey),
      desc: t(def.descKey),
    };
  });

  const matchesSelected = (svcId: string) => {
    if (!selectedService) return false;
    if (selectedService === svcId) return true;
    if ((selectedService === 'flood' || selectedService === 'flood_monitoring') && (svcId === 'flood' || svcId === 'flood_monitoring')) return true;
    if ((selectedService === 'urban' || selectedService === 'urban_change') && (svcId === 'urban' || svcId === 'urban_change')) return true;
    if ((selectedService === 'subsidence' || selectedService === 'land_subsidence') && (svcId === 'subsidence' || svcId === 'land_subsidence')) return true;
    if ((selectedService === 'earthquake' || selectedService === 'earthquake_deformation') && (svcId === 'earthquake' || svcId === 'earthquake_deformation')) return true;
    return false;
  };

  return (
    <div className="space-y-3">
      <div className="flex items-center justify-between">
        <h2 className="text-lg font-bold text-slate-800 flex items-center gap-2">
          <span className="w-2.5 h-2.5 rounded-full bg-teal-500" />
          {t('setup.selectService')}
        </h2>
      </div>

      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-3.5">
        {servicesList.map((svc) => {
          const isSelected = matchesSelected(svc.id);
          const isAvailable = svc.status === 'available';

          return (
            <div
              key={svc.id}
              role="button"
              tabIndex={isAvailable ? 0 : -1}
              onClick={() => {
                if (isAvailable) {
                  onSelect(svc.id);
                }
              }}
              onKeyDown={(e) => {
                if (isAvailable && (e.key === 'Enter' || e.key === ' ')) {
                  e.preventDefault();
                  onSelect(svc.id);
                }
              }}
              title={
                !isAvailable
                  ? svc.tooltipKey
                    ? t(svc.tooltipKey)
                    : t('services.inDevelopment')
                  : undefined
              }
              className={`relative rounded-xl p-4 transition-all border text-start select-none ${
                isAvailable
                  ? isSelected
                    ? 'border-teal-500 bg-teal-50/70 shadow-md ring-2 ring-teal-500/20 cursor-pointer'
                    : 'border-slate-200 bg-white hover:border-teal-300 hover:shadow-sm cursor-pointer'
                  : 'border-slate-200/60 bg-slate-100/70 opacity-60 cursor-not-allowed'
              }`}
            >
              {/* Development Badge */}
              {!isAvailable && (
                <span className="absolute top-3 end-3 px-2 py-0.5 rounded-md bg-slate-200 text-slate-600 text-[11px] font-medium border border-slate-300/80">
                  {t('services.inDevelopment')}
                </span>
              )}

              {/* Selection Checkmark */}
              {isSelected && (
                <span className="absolute top-3 end-3 w-5 h-5 rounded-full bg-teal-600 text-white flex items-center justify-center text-xs shadow-sm">
                  ✓
                </span>
              )}

              <div className="flex items-start gap-3">
                <span className="text-3xl flex-shrink-0" role="img" aria-label={svc.name}>
                  {svc.icon}
                </span>
                <div className="min-w-0 pr-6">
                  <h3
                    className={`font-bold text-sm mb-1 ${
                      isSelected ? 'text-teal-900' : 'text-slate-800'
                    }`}
                  >
                    {svc.name}
                  </h3>
                  <p className="text-xs text-slate-500 leading-relaxed line-clamp-2">
                    {svc.desc}
                  </p>
                </div>
              </div>
            </div>
          );
        })}
      </div>
    </div>
  );
};

export default ServicePicker;
