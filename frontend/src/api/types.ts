export type ServiceStatus = 'available' | 'development' | string;

export interface ServiceInfo {
  id: string;
  name_en: string;
  name_ar: string;
  description_en: string;
  description_ar: string;
  status: ServiceStatus;
  required_products?: string[];
  icon?: string;
}

export interface GranuleInfo {
  id: string;
  date: string;
  orbit?: number;
  flight_direction?: string;
  size_mb?: number;
  url?: string;
  [key: string]: unknown;
}

export interface AvailabilityResponse {
  available: boolean;
  granules: GranuleInfo[];
  dates: string[];
  warnings?: string[];
}

export type JobState =
  | 'queued'
  | 'searching'
  | 'fetching'
  | 'processing'
  | 'analyzing'
  | 'interpreting'
  | 'completed'
  | 'failed'
  | 'cancelled';

export interface JobStatus {
  job_id: string;
  status: JobState;
  progress: number;
  stage_message_en?: string;
  stage_message_ar?: string;
  stage_name?: string;
  error?: string;
  created_at?: string;
  updated_at?: string;
}

export interface KPI {
  id?: string;
  label_en: string;
  label_ar: string;
  value: string | number;
  unit?: string;
  status_type?: 'normal' | 'warning' | 'danger' | 'info' | string;
  change_percentage?: number;
  description_en?: string;
  description_ar?: string;
}

export interface TimeSeriesPoint {
  date: string;
  value: number;
  unit?: string;
  label?: string;
}

export interface QualityMetrics {
  coherence_avg?: number;
  resolution_meters?: number;
  missing_data_pct?: number;
  quality_score?: string;
  note_en?: string;
  note_ar?: string;
}

export interface AIInterpretation {
  what_happened: string;
  possible_explanation: string;
  recommended_actions: string[];
  is_ai_generated?: boolean;
  methodology?: string;
  model_used?: string;
}

export interface ClassificationLegendItem {
  label_en: string;
  label_ar: string;
  color: string;
  value_range?: string;
}

export interface AnalysisResult {
  kpis: KPI[];
  time_series: TimeSeriesPoint[];
  quality?: QualityMetrics;
  ai_interpretation: AIInterpretation;
  legend: ClassificationLegendItem[];
  methodology_en?: string;
  methodology_ar?: string;
  granule_ids: string[];
  overlay_url?: string;
  bounds?: [[number, number], [number, number]];
  job_id?: string;
  service?: string;
}

export interface HealthResponse {
  status: string;
  version?: string;
  timestamp?: string;
}

export interface ErrorResponse {
  detail?: string;
  detail_en?: string;
  detail_ar?: string;
}

export interface GeocodeResult {
  name: string;
  display_name: string;
  lat: number;
  lon: number;
  bbox?: [number, number, number, number]; // [min_lat, min_lon, max_lat, max_lon] or GeoJSON order
}

export interface CreateJobPayload {
  service: string;
  aoi: unknown;
  start: string;
  end: string;
  lang?: string;
}

export interface AvailabilityPayload {
  service: string;
  aoi: unknown;
  start: string;
  end: string;
}
