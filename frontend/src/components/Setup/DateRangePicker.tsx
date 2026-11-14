import React from 'react';
import { useTranslation } from 'react-i18next';
import { AvailabilityResponse } from '../../api/types';

export interface DateRangePickerProps {
  startDate: string;
  endDate: string;
  onChange: (range: { startDate: string; endDate: string }) => void;
  availability: AvailabilityResponse | null;
  isCheckingAvailability: boolean;
  hasServiceAndAoi: boolean;
}

export const DateRangePicker: React.FC<DateRangePickerProps> = ({
  startDate,
  endDate,
  onChange,
  availability,
  isCheckingAvailability,
  hasServiceAndAoi,
}) => {
  const { t } = useTranslation();
  const todayStr = new Date().toISOString().split('T')[0];

  const handleStartChange = (e: React.ChangeEvent<HTMLInputElement>) => {
    const newStart = e.target.value;
    onChange({ startDate: newStart, endDate });
  };

  const handleEndChange = (e: React.ChangeEvent<HTMLInputElement>) => {
    const newEnd = e.target.value;
    onChange({ startDate, endDate: newEnd });
  };

  const isInvalidRange = Boolean(startDate && endDate && startDate >= endDate);
  const isFutureDate = Boolean(endDate && endDate > todayStr);

  return (
    <div className="space-y-3">
      <div className="flex items-center justify-between">
        <h2 className="text-lg font-bold text-slate-800 flex items-center gap-2">
          <span className="w-2.5 h-2.5 rounded-full bg-teal-500" />
          {t('setup.dateRange')}
        </h2>
      </div>

      <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
        {/* Start Date */}
        <div>
          <label className="block text-xs font-semibold text-slate-700 mb-1.5">
            {t('setup.startDate')}
          </label>
          <input
            type="date"
            value={startDate}
            max={endDate || todayStr}
            onChange={handleStartChange}
            className="w-full px-3 py-2 bg-white border border-slate-200 rounded-xl text-sm font-mono focus:outline-none focus:ring-2 focus:ring-teal-500/20 focus:border-teal-500 shadow-sm"
          />
        </div>

        {/* End Date */}
        <div>
          <label className="block text-xs font-semibold text-slate-700 mb-1.5">
            {t('setup.endDate')}
          </label>
          <input
            type="date"
            value={endDate}
            min={startDate}
            max={todayStr}
            onChange={handleEndChange}
            className="w-full px-3 py-2 bg-white border border-slate-200 rounded-xl text-sm font-mono focus:outline-none focus:ring-2 focus:ring-teal-500/20 focus:border-teal-500 shadow-sm"
          />
        </div>
      </div>

      {/* Date Validation Errors */}
      {isInvalidRange && (
        <p className="text-xs text-red-600 font-medium">
          ⚠️ {t('setup.startDate')} يجب أن يكون قبل {t('setup.endDate')}.
        </p>
      )}
      {isFutureDate && (
        <p className="text-xs text-red-600 font-medium">
          ⚠️ لا يمكن اختيار تاريخ مستقبلي.
        </p>
      )}

      {/* Availability Status feedback */}
      {hasServiceAndAoi && !isInvalidRange && (
        <div className="pt-1">
          {isCheckingAvailability ? (
            <div className="flex items-center gap-2 text-xs text-teal-700 bg-teal-50 px-3 py-2 rounded-lg border border-teal-200">
              <span className="w-3.5 h-3.5 border-2 border-teal-600 border-t-transparent rounded-full animate-spin" />
              <span>{t('availability.checking')}</span>
            </div>
          ) : availability ? (
            availability.available && availability.granules && availability.granules.length > 0 ? (
              <div className="flex items-center gap-2 text-xs text-emerald-800 bg-emerald-50 px-3 py-2 rounded-lg border border-emerald-200">
                <span>🛰️</span>
                <span>
                  {t('availability.dataFound', { count: availability.granules.length })}
                </span>
                {availability.dates && availability.dates.length > 0 && (
                  <span className="text-slate-500 text-[11px] ms-auto">
                    ({availability.dates.length} {t('results.observations')})
                  </span>
                )}
              </div>
            ) : (
              <div className="flex items-start gap-2 text-xs text-amber-800 bg-amber-50 px-3 py-2 rounded-lg border border-amber-200">
                <span className="text-base flex-shrink-0">⚠️</span>
                <span>{t('availability.noData')}</span>
              </div>
            )
          ) : null}
        </div>
      )}
    </div>
  );
};

export default DateRangePicker;
