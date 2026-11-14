import React from 'react';
import { useTranslation } from 'react-i18next';

interface ErrorStateProps {
  message?: string;
  onRetry?: () => void;
}

export const NoDataState: React.FC<ErrorStateProps> = ({ message }) => {
  const { t } = useTranslation();
  return (
    <div className="flex flex-col items-center justify-center p-8 text-center bg-white rounded-2xl border border-slate-200 shadow-sm max-w-lg mx-auto my-6">
      <div className="w-16 h-16 rounded-full bg-amber-50 text-amber-500 flex items-center justify-center mb-4 text-3xl">
        📡
      </div>
      <h3 className="text-lg font-semibold text-slate-800 mb-2">
        {t('availability.noData')}
      </h3>
      <p className="text-sm text-slate-500">
        {message || t('errors.noData')}
      </p>
    </div>
  );
};

export const PoorQualityState: React.FC<ErrorStateProps> = ({ message, onRetry }) => {
  const { t } = useTranslation();
  return (
    <div className="flex flex-col items-center justify-center p-8 text-center bg-white rounded-2xl border border-amber-200 shadow-sm max-w-lg mx-auto my-6">
      <div className="w-16 h-16 rounded-full bg-amber-100 text-amber-600 flex items-center justify-center mb-4 text-3xl">
        ⚠️
      </div>
      <h3 className="text-lg font-semibold text-slate-800 mb-2">
        {t('errors.poorQuality')}
      </h3>
      <p className="text-sm text-slate-500 mb-4">
        {message || t('errors.poorQuality')}
      </p>
      {onRetry && (
        <button
          type="button"
          onClick={onRetry}
          className="px-4 py-2 bg-slate-800 hover:bg-slate-700 text-white rounded-lg text-sm font-medium transition"
        >
          {t('progress.retry')}
        </button>
      )}
    </div>
  );
};

export const AnalysisFailedState: React.FC<ErrorStateProps> = ({ message, onRetry }) => {
  const { t } = useTranslation();
  return (
    <div className="flex flex-col items-center justify-center p-8 text-center bg-white rounded-2xl border border-red-200 shadow-sm max-w-lg mx-auto my-6">
      <div className="w-16 h-16 rounded-full bg-red-100 text-red-600 flex items-center justify-center mb-4 text-3xl">
        ✕
      </div>
      <h3 className="text-lg font-semibold text-slate-800 mb-2">
        {t('progress.failed')}
      </h3>
      <p className="text-sm text-slate-500 mb-4">
        {message || t('errors.analysisFailed')}
      </p>
      {onRetry && (
        <button
          type="button"
          onClick={onRetry}
          className="px-5 py-2.5 bg-red-600 hover:bg-red-700 text-white rounded-lg text-sm font-semibold transition shadow-sm"
        >
          {t('progress.retry')}
        </button>
      )}
    </div>
  );
};

export const ServiceUnavailableState: React.FC<ErrorStateProps> = ({ message, onRetry }) => {
  const { t } = useTranslation();
  return (
    <div className="flex flex-col items-center justify-center p-8 text-center bg-white rounded-2xl border border-slate-200 shadow-sm max-w-lg mx-auto my-6">
      <div className="w-16 h-16 rounded-full bg-slate-100 text-slate-600 flex items-center justify-center mb-4 text-3xl">
        ⚙️
      </div>
      <h3 className="text-lg font-semibold text-slate-800 mb-2">
        {t('errors.serviceUnavailable')}
      </h3>
      <p className="text-sm text-slate-500 mb-4">
        {message || t('errors.serviceUnavailable')}
      </p>
      {onRetry && (
        <button
          type="button"
          onClick={onRetry}
          className="px-4 py-2 bg-teal-600 hover:bg-teal-700 text-white rounded-lg text-sm font-medium transition"
        >
          {t('progress.retry')}
        </button>
      )}
    </div>
  );
};
