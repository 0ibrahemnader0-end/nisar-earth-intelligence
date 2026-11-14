import React from 'react';
import { useTranslation } from 'react-i18next';
import { AIInterpretation, QualityMetrics } from '../../api/types';

export interface AIAnalysisProps {
  interpretation?: AIInterpretation;
  quality?: QualityMetrics;
}

export const AIAnalysis: React.FC<AIAnalysisProps> = ({
  interpretation,
  quality,
}) => {
  const { t, i18n } = useTranslation();
  const isArabic = (i18n.language || 'ar').startsWith('ar');

  if (!interpretation) {
    return null;
  }

  const isAiGenerated = interpretation.is_ai_generated !== false;
  const qualityNote = isArabic
    ? quality?.note_ar || quality?.note_en
    : quality?.note_en || quality?.note_ar;

  return (
    <div className="bg-white rounded-2xl border border-slate-200 p-6 sm:p-8 shadow-sm space-y-6 my-4">
      {/* Header and Disclaimer */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3 border-b border-slate-100 pb-4">
        <h3 className="text-lg font-bold text-slate-800 flex items-center gap-2">
          <span>🧠</span>
          <span>{t('results.aiAnalysis')}</span>
        </h3>

        {/* AI vs Template Disclaimer */}
        <div
          className={`inline-flex items-center gap-2 px-3 py-1.5 rounded-full text-xs font-semibold ${
            isAiGenerated
              ? 'bg-purple-50 text-purple-700 border border-purple-200'
              : 'bg-slate-100 text-slate-600 border border-slate-200'
          }`}
        >
          <span className="w-2 h-2 rounded-full bg-current" />
          <span>
            {isAiGenerated
              ? t('results.aiDisclaimer')
              : t('results.templateDisclaimer')}
          </span>
        </div>
      </div>

      {/* Quality Banner if available */}
      {(quality?.quality_score || qualityNote || quality?.coherence_avg !== undefined) && (
        <div className="bg-slate-50 border border-slate-200/80 rounded-xl p-3.5 text-xs text-slate-600 flex flex-wrap items-center justify-between gap-3">
          <div className="flex items-center gap-2">
            <span className="font-semibold text-slate-800">
              Coherence: {quality?.coherence_avg ? `${(quality.coherence_avg * 100).toFixed(0)}%` : 'N/A'}
            </span>
            {quality?.resolution_meters && (
              <span>• Res: {quality.resolution_meters}m</span>
            )}
            {quality?.missing_data_pct !== undefined && (
              <span>• Missing: {quality.missing_data_pct}%</span>
            )}
          </div>
          {qualityNote && (
            <span className="italic text-slate-500">{qualityNote}</span>
          )}
        </div>
      )}

      {/* 3 Core Interpretation Blocks */}
      <div className="space-y-4">
        {/* Block 1: What Happened */}
        <div className="bg-slate-50/70 rounded-xl p-5 border-s-4 border-s-teal-500 border border-slate-200/60 transition hover:shadow-xs">
          <div className="flex items-center gap-2 font-bold text-slate-800 text-sm mb-2">
            <span className="text-base">📊</span>
            <h4>{t('results.whatHappened')}</h4>
          </div>
          <p className="text-sm text-slate-600 leading-relaxed whitespace-pre-line">
            {interpretation.what_happened}
          </p>
        </div>

        {/* Block 2: Possible Explanation */}
        <div className="bg-slate-50/70 rounded-xl p-5 border-s-4 border-s-blue-500 border border-slate-200/60 transition hover:shadow-xs">
          <div className="flex items-center gap-2 font-bold text-slate-800 text-sm mb-2">
            <span className="text-base">🔍</span>
            <h4>{t('results.possibleExplanation')}</h4>
          </div>
          <p className="text-sm text-slate-600 leading-relaxed whitespace-pre-line">
            {interpretation.possible_explanation}
          </p>
        </div>

        {/* Block 3: Recommended Actions */}
        <div className="bg-slate-50/70 rounded-xl p-5 border-s-4 border-s-emerald-500 border border-slate-200/60 transition hover:shadow-xs">
          <div className="flex items-center gap-2 font-bold text-slate-800 text-sm mb-2">
            <span className="text-base">✅</span>
            <h4>{t('results.recommendedActions')}</h4>
          </div>
          {interpretation.recommended_actions && interpretation.recommended_actions.length > 0 ? (
            <ul className="space-y-2 mt-2">
              {interpretation.recommended_actions.map((action, idx) => (
                <li
                  key={idx}
                  className="flex items-start gap-2.5 text-sm text-slate-700"
                >
                  <span className="text-emerald-600 font-bold flex-shrink-0 mt-0.5">•</span>
                  <span className="leading-relaxed">{action}</span>
                </li>
              ))}
            </ul>
          ) : (
            <p className="text-sm text-slate-500 italic">
              {t('status.noChange')}
            </p>
          )}
        </div>
      </div>
    </div>
  );
};

export default AIAnalysis;
