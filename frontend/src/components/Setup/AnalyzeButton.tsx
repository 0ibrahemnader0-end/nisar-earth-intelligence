import React from 'react';
import { useTranslation } from 'react-i18next';

export interface AnalyzeButtonProps {
  onClick: () => void;
  disabled: boolean;
  isLoading?: boolean;
  disabledReason?: string;
}

export const AnalyzeButton: React.FC<AnalyzeButtonProps> = ({
  onClick,
  disabled,
  isLoading = false,
  disabledReason,
}) => {
  const { t } = useTranslation();

  return (
    <div className="flex flex-col items-center gap-2 pt-2">
      <button
        type="button"
        disabled={disabled || isLoading}
        onClick={onClick}
        className={`w-full sm:w-auto min-w-[240px] px-8 py-3.5 rounded-xl font-bold text-base shadow-lg transition-all flex items-center justify-center gap-2.5 ${
          disabled || isLoading
            ? 'bg-slate-200 text-slate-400 cursor-not-allowed shadow-none border border-slate-300/60'
            : 'bg-teal-600 hover:bg-teal-500 text-white shadow-teal-600/30 hover:shadow-teal-600/40 hover:-translate-y-0.5 active:translate-y-0 cursor-pointer'
        }`}
      >
        {isLoading ? (
          <>
            <span className="w-5 h-5 border-2 border-white border-t-transparent rounded-full animate-spin" />
            <span>{t('common.loading')}</span>
          </>
        ) : (
          <>
            <span>🚀</span>
            <span>{t('setup.analyze')}</span>
          </>
        )}
      </button>

      {disabled && disabledReason && (
        <span className="text-xs text-slate-400 text-center font-medium">
          {disabledReason}
        </span>
      )}
    </div>
  );
};

export default AnalyzeButton;
