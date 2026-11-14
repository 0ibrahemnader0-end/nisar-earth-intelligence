import React from 'react';
import { useTranslation } from 'react-i18next';

interface HeroProps {
  onStartClick?: () => void;
}

export const Hero: React.FC<HeroProps> = ({ onStartClick }) => {
  const { t } = useTranslation();

  const handleStart = () => {
    if (onStartClick) {
      onStartClick();
    } else {
      const element = document.getElementById('analysis-section');
      if (element) {
        element.scrollIntoView({ behavior: 'smooth' });
      }
    }
  };

  return (
    <div className="relative overflow-hidden bg-gradient-to-br from-[#0f2240] via-[#1a365d] to-[#0d9488] text-white py-12 md:py-16 px-4 sm:px-6 lg:px-8 border-b border-teal-500/30">
      {/* Background CSS-only radar & orbital rings */}
      <div className="absolute inset-0 pointer-events-none overflow-hidden opacity-20">
        <div className="absolute -top-24 -end-24 w-96 h-96 rounded-full border border-teal-300/40 radar-ping" />
        <div className="absolute top-1/2 end-1/4 w-[500px] h-[500px] -translate-y-1/2 rounded-full border border-white/20" />
        <div className="absolute top-1/2 end-1/4 w-[360px] h-[360px] -translate-y-1/2 rounded-full border border-dashed border-teal-400/40" />
        <div className="absolute top-1/2 end-1/4 w-[220px] h-[220px] -translate-y-1/2 rounded-full border border-white/30" />
        {/* Radar beam line */}
        <div className="absolute top-1/2 end-1/4 w-[250px] h-[2px] origin-left bg-gradient-to-r from-teal-400 to-transparent radar-sweep" />
      </div>

      <div className="relative max-w-5xl mx-auto flex flex-col items-center text-center">
        {/* Mission Badge */}
        <div className="inline-flex items-center gap-2 px-3 py-1 rounded-full bg-teal-500/20 text-teal-200 border border-teal-400/30 text-xs sm:text-sm font-medium mb-4 backdrop-blur-sm">
          <span className="w-2 h-2 rounded-full bg-teal-400 animate-pulse" />
          NASA-ISRO SAR Mission (NISAR)
        </div>

        {/* Title */}
        <h1 className="text-3xl sm:text-5xl lg:text-6xl font-extrabold tracking-tight text-white mb-4 drop-shadow-sm">
          {t('app.title')}
        </h1>

        {/* Tagline */}
        <p className="text-lg sm:text-2xl font-medium text-teal-200 mb-4 max-w-2xl">
          {t('app.tagline')}
        </p>

        {/* Description */}
        <p className="text-sm sm:text-base text-slate-200 max-w-3xl leading-relaxed mb-8 opacity-90">
          {t('app.description')}
        </p>

        {/* CTA Button */}
        <div className="flex flex-wrap items-center justify-center gap-4">
          <button
            type="button"
            onClick={handleStart}
            className="inline-flex items-center gap-2 px-8 py-3.5 rounded-xl bg-teal-500 hover:bg-teal-400 text-slate-950 font-bold text-base shadow-lg shadow-teal-500/30 hover:shadow-teal-500/50 hover:scale-[1.02] active:scale-[0.98] transition-all"
          >
            <span>{t('app.startMonitoring')}</span>
            <svg
              className="w-5 h-5 rtl:rotate-180"
              fill="none"
              stroke="currentColor"
              viewBox="0 0 24 24"
            >
              <path strokeLinecap="round" strokeLinejoin="round" strokeWidth="2.5" d="M14 5l7 7m0 0l-7 7m7-7H3" />
            </svg>
          </button>
        </div>
      </div>
    </div>
  );
};

export default Hero;
