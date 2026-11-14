import React, { useState, useEffect, useCallback } from 'react';
import { useTranslation } from 'react-i18next';
import { api } from './api/client';
import {
  ServiceInfo,
  AvailabilityResponse,
  AnalysisResult,
  JobStatus,
} from './api/types';
import Hero from './components/Common/Hero';
import LanguageToggle from './components/Common/LanguageToggle';
import MapView from './components/Map/MapView';
import ServicePicker from './components/Setup/ServicePicker';
import AOISelector from './components/Setup/AOISelector';
import DateRangePicker from './components/Setup/DateRangePicker';
import AnalyzeButton from './components/Setup/AnalyzeButton';
import JobProgress from './components/Progress/JobProgress';
import Dashboard from './components/Results/Dashboard';
import { AnalysisFailedState } from './components/Common/ErrorStates';

export type AppStage = 'home' | 'setup' | 'progress' | 'results';

export const App: React.FC = () => {
  const { t, i18n } = useTranslation();
  const currentLang = i18n.language || 'ar';
  const isArabic = currentLang.startsWith('ar');

  // Stages and Workflow State
  const [appStage, setAppStage] = useState<AppStage>('home');
  const [services, setServices] = useState<ServiceInfo[]>([]);
  const [selectedService, setSelectedService] = useState<string | null>('flood_monitoring');
  const [aoi, setAoi] = useState<GeoJSON.Feature<GeoJSON.Polygon> | null>(null);
  const [areaKm2, setAreaKm2] = useState<number>(0);
  const [activeDrawType, setActiveDrawType] = useState<'polygon' | 'rectangle' | null>(null);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);

  // Date Range (default: last 60 days to today)
  const defaultEnd = new Date().toISOString().split('T')[0];
  const defaultStartObj = new Date();
  defaultStartObj.setDate(defaultStartObj.getDate() - 60);
  const defaultStart = defaultStartObj.toISOString().split('T')[0];

  const [dateRange, setDateRange] = useState({
    startDate: defaultStart,
    endDate: defaultEnd,
  });

  // Availability State
  const [availability, setAvailability] = useState<AvailabilityResponse | null>(null);
  const [isCheckingAvailability, setIsCheckingAvailability] = useState(false);

  // Job & Results State
  const [jobId, setJobId] = useState<string | null>(null);
  const [, setJobStatus] = useState<JobStatus | null>(null);
  const [result, setResult] = useState<AnalysisResult | null>(null);
  const [isCreatingJob, setIsCreatingJob] = useState(false);

  // Sync HTML dir and lang attributes on load and language change
  useEffect(() => {
    if (typeof document !== 'undefined') {
      document.documentElement.dir = isArabic ? 'rtl' : 'ltr';
      document.documentElement.lang = isArabic ? 'ar' : 'en';
    }
  }, [isArabic]);

  // Load backend services on mount
  useEffect(() => {
    let isMounted = true;
    api
      .getServices()
      .then((data) => {
        if (isMounted && data && data.length > 0) {
          setServices(data);
          const firstAvailable = data.find((s) => s.status === 'available');
          if (firstAvailable && !selectedService) {
            setSelectedService(firstAvailable.id);
          }
        }
      })
      .catch((err) => {
        console.warn('Backend services unavailable, using defaults', err);
      });

    return () => {
      isMounted = false;
    };
  }, [selectedService]);

  // Auto-check availability when service, AOI, or date range changes
  const checkAvailability = useCallback(async () => {
    if (!selectedService || !aoi || !dateRange.startDate || !dateRange.endDate) {
      setAvailability(null);
      return;
    }
    if (dateRange.startDate >= dateRange.endDate || areaKm2 > 2500) {
      setAvailability(null);
      return;
    }

    setIsCheckingAvailability(true);
    try {
      const resp = await api.checkAvailability({
        service: selectedService,
        aoi: aoi.geometry,
        start: dateRange.startDate,
        end: dateRange.endDate,
      });
      setAvailability(resp);
    } catch (err: any) {
      console.error('Availability check failed:', err);
      const errMsg =
        err?.detail?.detail_en ||
        err?.detail ||
        err?.message ||
        t('availability.noData');
      setAvailability({
        available: false,
        granules: [],
        dates: [],
        warnings: [typeof errMsg === 'string' ? errMsg : JSON.stringify(errMsg)],
      });
    } finally {
      setIsCheckingAvailability(false);
    }
  }, [selectedService, aoi, dateRange, areaKm2]);

  useEffect(() => {
    checkAvailability();
  }, [checkAvailability]);

  // Handle AOI selection from map or geocoder
  const handleAreaSelected = (
    newAoi: GeoJSON.Feature<GeoJSON.Polygon> | null,
    calculatedArea: number
  ) => {
    setAoi(newAoi);
    setAreaKm2(calculatedArea);
    setActiveDrawType(null);
    if (appStage === 'home') {
      setAppStage('setup');
    }
  };

  // Launch Analysis Job
  const handleStartAnalysis = async () => {
    if (!selectedService || !aoi || areaKm2 > 2500 || !dateRange.startDate || !dateRange.endDate) {
      return;
    }

    setIsCreatingJob(true);
    setErrorMessage(null);
    try {
      const resp = await api.createJob({
        service: selectedService,
        aoi: aoi.geometry,
        start: dateRange.startDate,
        end: dateRange.endDate,
        lang: currentLang,
      });

      setJobId(resp.job_id);
      setAppStage('progress');
    } catch (err: any) {
      console.error('Create job API call failed:', err);
      const detail = err?.detail?.detail_en || err?.detail || err?.message || t('errors.analysisFailed');
      setErrorMessage(typeof detail === 'string' ? detail : JSON.stringify(detail));
    } finally {
      setIsCreatingJob(false);
    }
  };

  // On Job Completion
  const handleJobCompleted = async (finalStatus: JobStatus) => {
    setJobStatus(finalStatus);
    if (!jobId) return;

    try {
      const analysisResult = await api.getJobResult(jobId);
      setResult(analysisResult);
      setAppStage('results');
    } catch (err: any) {
      console.error('Fetch job result failed:', err);
      const detail = err?.detail?.detail_en || err?.detail || err?.message || t('errors.analysisFailed');
      setErrorMessage(typeof detail === 'string' ? detail : JSON.stringify(detail));
    }
  };

  const isFormValid =
    Boolean(selectedService) &&
    Boolean(aoi) &&
    areaKm2 > 0 &&
    areaKm2 <= 2500 &&
    Boolean(dateRange.startDate) &&
    Boolean(dateRange.endDate) &&
    dateRange.startDate < dateRange.endDate &&
    Boolean(availability?.available);

  return (
    <div className="min-h-screen flex flex-col bg-slate-50 text-slate-800">
      {/* Top Navbar */}
      <header className="sticky top-0 z-50 bg-[#0f2240]/95 backdrop-blur-md border-b border-teal-500/20 text-white shadow-md">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 h-16 flex items-center justify-between">
          {/* Logo / Brand */}
          <div
            className="flex items-center gap-3 cursor-pointer select-none"
            onClick={() => setAppStage('home')}
          >
            <div className="w-10 h-10 rounded-xl bg-teal-500/20 border border-teal-400/40 flex items-center justify-center text-xl shadow-inner">
              🛰️
            </div>
            <div>
              <span className="font-extrabold text-base sm:text-lg tracking-tight text-white block">
                {t('app.title')}
              </span>
              <span className="text-[11px] text-teal-300 font-medium block">
                {t('app.tagline')}
              </span>
            </div>
          </div>

          {/* Right side controls */}
          <div className="flex items-center gap-3">
            <LanguageToggle />
          </div>
        </div>
      </header>

      {/* Hero Section (shown when stage is 'home') */}
      {appStage === 'home' && (
        <Hero
          onStartClick={() => {
            setAppStage('setup');
            const el = document.getElementById('workspace-section');
            if (el) el.scrollIntoView({ behavior: 'smooth' });
          }}
        />
      )}

      {/* Main Workspace Section */}
      <main id="workspace-section" className="flex-1 max-w-7xl w-full mx-auto px-4 sm:px-6 lg:px-8 py-6 space-y-6">
        {errorMessage && (
          <AnalysisFailedState
            message={errorMessage}
            onRetry={() => {
              setErrorMessage(null);
              setAppStage('setup');
            }}
          />
        )}

        {/* Interactive Map (Always visible, 55vh min) */}
        <section aria-label="Map Overview">
          <MapView
            aoi={aoi}
            areaKm2={areaKm2}
            onAreaSelected={handleAreaSelected}
            resultOverlayUrl={
              appStage === 'results' && jobId
                ? result?.overlay_url || api.getOverlayUrl(jobId)
                : null
            }
            resultBounds={result?.bounds}
            legend={result?.legend}
            activeDrawType={activeDrawType}
            onDrawComplete={() => setActiveDrawType(null)}
          />
        </section>

        {/* Dynamic Workflow Area below Map: Setup vs Progress vs Results */}
        {appStage === 'progress' && jobId ? (
          <JobProgress
            jobId={jobId}
            onCompleted={handleJobCompleted}
            onCancelled={() => setAppStage('setup')}
            onRetry={handleStartAnalysis}
          />
        ) : appStage === 'results' && result && jobId ? (
          <Dashboard
            result={result}
            jobId={jobId}
            serviceId={selectedService || undefined}
            onNewAnalysis={() => {
              setAppStage('setup');
              setResult(null);
            }}
          />
        ) : (
          /* Setup Panel */
          <div
            id="analysis-section"
            className="bg-white rounded-2xl border border-slate-200/90 shadow-sm p-5 sm:p-7 space-y-8"
          >
            {/* Step 1: Service Selection */}
            <ServicePicker
              selectedService={selectedService}
              onSelect={(id) => setSelectedService(id)}
              availableServices={services}
            />

            <hr className="border-slate-100" />

            {/* Step 2: AOI Controls & Search */}
            <AOISelector
              aoi={aoi}
              areaKm2={areaKm2}
              onAreaSelected={handleAreaSelected}
              onStartDrawing={(type) => setActiveDrawType(type)}
              activeDrawType={activeDrawType}
            />

            <hr className="border-slate-100" />

            {/* Step 3: Date Range Picker & Availability */}
            <DateRangePicker
              startDate={dateRange.startDate}
              endDate={dateRange.endDate}
              onChange={setDateRange}
              availability={availability}
              isCheckingAvailability={isCheckingAvailability}
              hasServiceAndAoi={Boolean(selectedService && aoi)}
            />

            <hr className="border-slate-100" />

            {/* Step 4: Analyze CTA */}
            <AnalyzeButton
              onClick={handleStartAnalysis}
              disabled={!isFormValid}
              isLoading={isCreatingJob}
              disabledReason={
                !selectedService
                  ? t('setup.selectService')
                  : !aoi
                  ? t('setup.defineArea')
                  : areaKm2 > 2500
                  ? t('setup.aoiTooLarge', { max: 2500 })
                  : !availability?.available
                  ? t('availability.noData')
                  : undefined
              }
            />
          </div>
        )}
      </main>

      {/* Footer */}
      <footer className="mt-auto border-t border-slate-200 bg-white py-6 text-center text-xs text-slate-500">
        <div className="max-w-7xl mx-auto px-4 flex flex-col sm:flex-row items-center justify-between gap-3">
          <p>© {new Date().getFullYear()} NISAR Earth Intelligence. All rights reserved.</p>
          <p className="text-slate-400">
            Powered by NASA-ISRO Synthetic Aperture Radar &amp; AI Analytics
          </p>
        </div>
      </footer>
    </div>
  );
};

export default App;
