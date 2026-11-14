import React, { useState } from 'react';
import { useTranslation } from 'react-i18next';
import { api } from '../../api/client';

export interface DownloadReportProps {
  jobId: string;
}

export const DownloadReport: React.FC<DownloadReportProps> = ({ jobId }) => {
  const { t } = useTranslation();
  const [isDownloading, setIsDownloading] = useState(false);

  const handleDownload = async () => {
    setIsDownloading(true);
    try {
      const reportUrl = api.getReportUrl(jobId);
      // Fetch as blob or directly trigger browser download
      const response = await fetch(reportUrl);
      if (!response.ok) {
        throw new Error('Report download failed');
      }
      const blob = await response.blob();
      const downloadLink = document.createElement('a');
      downloadLink.href = window.URL.createObjectURL(blob);
      downloadLink.download = `NISAR_Report_${jobId}.pdf`;
      document.body.appendChild(downloadLink);
      downloadLink.click();
      document.body.removeChild(downloadLink);
      window.URL.revokeObjectURL(downloadLink.href);
    } catch (err) {
      console.warn('Direct blob download failed, falling back to window.open', err);
      window.open(api.getReportUrl(jobId), '_blank');
    } finally {
      setIsDownloading(false);
    }
  };

  return (
    <div className="flex justify-center my-6">
      <button
        type="button"
        disabled={isDownloading}
        onClick={handleDownload}
        className="inline-flex items-center gap-3 px-8 py-3.5 rounded-xl bg-slate-900 hover:bg-slate-800 text-white font-bold text-sm sm:text-base shadow-lg shadow-slate-900/20 hover:shadow-slate-900/30 hover:-translate-y-0.5 active:translate-y-0 transition-all cursor-pointer disabled:opacity-60 disabled:cursor-not-allowed"
      >
        {isDownloading ? (
          <>
            <span className="w-5 h-5 border-2 border-white border-t-transparent rounded-full animate-spin" />
            <span>{t('common.loading')}</span>
          </>
        ) : (
          <>
            <span className="text-xl">📄</span>
            <span>{t('results.downloadReport')}</span>
            <span className="text-xs bg-white/20 px-2 py-0.5 rounded font-mono uppercase tracking-wide">
              PDF
            </span>
          </>
        )}
      </button>
    </div>
  );
};

export default DownloadReport;
