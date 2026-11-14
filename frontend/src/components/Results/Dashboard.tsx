import React from 'react';
import { useTranslation } from 'react-i18next';
import { AnalysisResult } from '../../api/types';
import KPICards from './KPICards';
import TimeSeriesChart from './TimeSeriesChart';
import AIAnalysis from './AIAnalysis';
import DownloadReport from './DownloadReport';

export interface DashboardProps {
  result: AnalysisResult;
  jobId: string;
  serviceId?: string;
  onNewAnalysis?: () => void;
}

export const Dashboard: React.FC<DashboardProps> = ({
  result,
  jobId,
  serviceId,
  onNewAnalysis,
}) => {
  const { t } = useTranslation();

  return (
    <div className="space-y-8 my-8 max-w-6xl mx-auto px-2 sm:px-4">
      {/* Top action bar: Results Title & New Analysis button */}
      <div className="flex flex-wrap items-center justify-between gap-4 border-b border-slate-200 pb-4">
        <div>
          <h2 className="text-xl sm:text-2xl font-black text-slate-900 flex items-center gap-2.5">
            <span>✨</span>
            <span>{t('results.impactMap')} &amp; {t('results.kpiCards')}</span>
          </h2>
          <p className="text-xs text-slate-500 font-mono mt-0.5">
            Analysis Job ID: {jobId}
          </p>
        </div>

        {onNewAnalysis && (
          <button
            type="button"
            onClick={onNewAnalysis}
            className="inline-flex items-center gap-2 px-4 py-2 rounded-xl bg-white hover:bg-slate-50 text-slate-700 text-xs font-bold border border-slate-200 shadow-sm transition"
          >
            <span>🔄</span>
            <span>{t('setup.analyze')} (جديد)</span>
          </button>
        )}
      </div>

      {/* Section 1: Impact Map Notice */}
      <div className="bg-teal-50/70 border border-teal-200/80 rounded-2xl p-4 flex items-center justify-between gap-3 text-xs text-teal-900">
        <div className="flex items-center gap-2.5">
          <span className="text-xl">🗺️</span>
          <div>
            <span className="font-bold">{t('results.impactMap')}:</span>{' '}
            <span>تم عرض طبقة التحليل الراداري على الخريطة أعلاه مع شفافية قابلة للتعديل ومفتاح الخريطة.</span>
          </div>
        </div>
        <button
          type="button"
          onClick={() => {
            window.scrollTo({ top: 0, behavior: 'smooth' });
          }}
          className="px-3 py-1 bg-teal-600 hover:bg-teal-700 text-white rounded-lg font-semibold flex-shrink-0 transition"
        >
          عرض الخريطة ↑
        </button>
      </div>

      {/* Section 2: KPI Cards (4 cards in a row) */}
      <section>
        <div className="flex items-center gap-2 mb-3">
          <span className="text-lg">📊</span>
          <h3 className="text-base font-bold text-slate-800">
            {t('results.kpiCards')}
          </h3>
        </div>
        <KPICards kpis={result.kpis} />
      </section>

      {/* Section 3: Time Series Chart */}
      <section>
        <TimeSeriesChart
          data={result.time_series}
          serviceId={serviceId}
        />
      </section>

      {/* Section 4: AI Analysis */}
      <section>
        <AIAnalysis
          interpretation={result.ai_interpretation}
          quality={result.quality}
        />
      </section>

      {/* Download Report Button */}
      <section className="pt-4 border-t border-slate-200">
        <DownloadReport jobId={jobId} />
      </section>
    </div>
  );
};

export default Dashboard;
