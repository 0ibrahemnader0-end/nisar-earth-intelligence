import React, { useEffect, useState, useRef } from 'react';
import { useTranslation } from 'react-i18next';
import { api } from '../../api/client';
import { JobStatus } from '../../api/types';
import { AnalysisFailedState } from '../Common/ErrorStates';

export interface JobProgressProps {
  jobId: string;
  onCompleted: (status: JobStatus) => void;
  onCancelled: () => void;
  onRetry: () => void;
}

interface StageStep {
  key: string;
  labelKey: string;
  minProgress: number;
  maxProgress: number;
}

const STAGES: StageStep[] = [
  { key: 'searching', labelKey: 'progress.searching', minProgress: 0, maxProgress: 20 },
  { key: 'fetching', labelKey: 'progress.fetching', minProgress: 20, maxProgress: 40 },
  { key: 'processing', labelKey: 'progress.processing', minProgress: 40, maxProgress: 60 },
  { key: 'analyzing', labelKey: 'progress.analyzing', minProgress: 60, maxProgress: 80 },
  { key: 'interpreting', labelKey: 'progress.aiInterpretation', minProgress: 80, maxProgress: 99 },
  { key: 'completed', labelKey: 'progress.completed', minProgress: 100, maxProgress: 100 },
];

export const JobProgress: React.FC<JobProgressProps> = ({
  jobId,
  onCompleted,
  onCancelled,
  onRetry,
}) => {
  const { t, i18n } = useTranslation();
  const isArabic = (i18n.language || 'ar').startsWith('ar');
  const [jobStatus, setJobStatus] = useState<JobStatus | null>(null);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);
  const [isCancelling, setIsCancelling] = useState(false);
  const timerRef = useRef<number | null>(null);

  useEffect(() => {
    let isSubscribed = true;

    const poll = async () => {
      try {
        const data = await api.getJobStatus(jobId);
        if (!isSubscribed) return;

        setJobStatus(data);

        if (data.status === 'completed') {
          if (timerRef.current) clearInterval(timerRef.current);
          setTimeout(() => {
            if (isSubscribed) {
              onCompleted(data);
            }
          }, 800);
        } else if (data.status === 'failed') {
          if (timerRef.current) clearInterval(timerRef.current);
          setErrorMsg(data.error || t('errors.analysisFailed'));
        } else if (data.status === 'cancelled') {
          if (timerRef.current) clearInterval(timerRef.current);
          onCancelled();
        }
      } catch (err: any) {
        if (!isSubscribed) return;
        console.error('Job polling error:', err);
      }
    };

    // Initial poll immediately
    poll();

    // Poll every 2 seconds
    timerRef.current = window.setInterval(poll, 2000);

    return () => {
      isSubscribed = false;
      if (timerRef.current) {
        clearInterval(timerRef.current);
      }
    };
  }, [jobId, onCompleted, onCancelled, t]);

  const handleCancel = async () => {
    setIsCancelling(true);
    try {
      await api.cancelJob(jobId);
      if (timerRef.current) clearInterval(timerRef.current);
      onCancelled();
    } catch (err) {
      console.error('Cancel failed:', err);
    } finally {
      setIsCancelling(false);
    }
  };

  if (jobStatus?.status === 'failed' || errorMsg) {
    return (
      <AnalysisFailedState
        message={errorMsg || jobStatus?.error}
        onRetry={onRetry}
      />
    );
  }

  const progress = Math.min(Math.max(jobStatus?.progress || 5, 0), 100);

  // Determine stage message
  const stageMessage = isArabic
    ? jobStatus?.stage_message_ar || jobStatus?.stage_message_en
    : jobStatus?.stage_message_en || jobStatus?.stage_message_ar;

  // Determine current active stage index
  const currentStageIndex = STAGES.findIndex((s) => progress <= s.maxProgress);
  const activeStage = STAGES[currentStageIndex === -1 ? STAGES.length - 1 : currentStageIndex];

  return (
    <div className="max-w-2xl mx-auto my-8 bg-white border border-slate-200 rounded-2xl shadow-xl p-6 sm:p-8">
      {/* Header with animated radar icon */}
      <div className="flex items-center justify-between border-b border-slate-100 pb-5 mb-6">
        <div className="flex items-center gap-3">
          <div className="w-12 h-12 rounded-xl bg-teal-500/10 text-teal-600 flex items-center justify-center text-2xl relative">
            <span>🛰️</span>
            <span className="absolute -top-1 -end-1 w-3 h-3 bg-teal-500 rounded-full animate-ping" />
          </div>
          <div>
            <h2 className="text-lg font-bold text-slate-800">
              {stageMessage || t(activeStage.labelKey)}
            </h2>
            <p className="text-xs text-slate-400 font-mono">
              Job ID: {jobId}
            </p>
          </div>
        </div>

        {/* Progress Percentage */}
        <div className="text-2xl font-black text-teal-600 font-mono">
          {progress}%
        </div>
      </div>

      {/* Progress Bar */}
      <div className="w-full bg-slate-100 rounded-full h-3 overflow-hidden mb-6 p-0.5 border border-slate-200/60">
        <div
          className="h-full rounded-full progress-animated transition-all duration-500"
          style={{ width: `${progress}%` }}
        />
      </div>

      {/* Stage Steps Indicator */}
      <div className="grid grid-cols-2 sm:grid-cols-3 gap-2.5 mb-8">
        {STAGES.slice(0, 5).map((stage, idx) => {
          const isPassed = progress > stage.maxProgress;
          const isCurrent = progress >= stage.minProgress && progress <= stage.maxProgress;

          return (
            <div
              key={stage.key}
              className={`p-2.5 rounded-xl border text-xs transition-all flex items-center gap-2 ${
                isPassed
                  ? 'border-emerald-200 bg-emerald-50 text-emerald-800'
                  : isCurrent
                  ? 'border-teal-400 bg-teal-50/80 text-teal-900 font-bold shadow-sm'
                  : 'border-slate-100 bg-slate-50 text-slate-400'
              }`}
            >
              <span className="w-5 h-5 rounded-full flex items-center justify-center text-[10px] font-bold flex-shrink-0 bg-white shadow-xs">
                {isPassed ? '✓' : idx + 1}
              </span>
              <span className="truncate">{t(stage.labelKey)}</span>
            </div>
          );
        })}
      </div>

      {/* Action Controls */}
      <div className="flex items-center justify-end gap-3 pt-2 border-t border-slate-100">
        <button
          type="button"
          onClick={handleCancel}
          disabled={isCancelling}
          className="px-4 py-2 text-xs font-semibold text-slate-600 hover:text-red-600 hover:bg-red-50 rounded-lg transition border border-slate-200 hover:border-red-200 disabled:opacity-50"
        >
          {isCancelling ? t('common.loading') : t('progress.cancel')}
        </button>
      </div>
    </div>
  );
};

export default JobProgress;
