import {
  HealthResponse,
  ServiceInfo,
  GeocodeResult,
  AvailabilityResponse,
  AvailabilityPayload,
  JobStatus,
  AnalysisResult,
  CreateJobPayload,
} from './types';

const API_BASE = import.meta.env.VITE_API_URL || '';

async function fetchAPI<T>(path: string, options?: RequestInit): Promise<T> {
  const res = await fetch(`${API_BASE}${path}`, {
    ...options,
    headers: { 'Content-Type': 'application/json', ...options?.headers },
  });

  if (!res.ok) {
    const error = await res.json().catch(() => ({ detail: res.statusText }));
    throw new Error(error.detail_en || error.detail_ar || error.detail || res.statusText);
  }

  // Handle void or empty responses
  if (res.status === 204) {
    return {} as T;
  }

  return res.json();
}

export const api = {
  getHealth: () => fetchAPI<HealthResponse>('/api/health'),
  getServices: () => fetchAPI<ServiceInfo[]>('/api/services'),
  geocode: (q: string) => fetchAPI<GeocodeResult[]>(`/api/geocode?q=${encodeURIComponent(q)}`),
  checkAvailability: (data: AvailabilityPayload) =>
    fetchAPI<AvailabilityResponse>('/api/availability', {
      method: 'POST',
      body: JSON.stringify(data),
    }),
  createJob: (data: CreateJobPayload) =>
    fetchAPI<{ job_id: string }>('/api/jobs', {
      method: 'POST',
      body: JSON.stringify(data),
    }),
  getJobStatus: (id: string) => fetchAPI<JobStatus>(`/api/jobs/${id}`),
  getJobResult: (id: string) => fetchAPI<AnalysisResult>(`/api/jobs/${id}/result`),
  getOverlayUrl: (id: string) => `${API_BASE}/api/jobs/${id}/overlay`,
  cancelJob: (id: string) => fetchAPI<void>(`/api/jobs/${id}/cancel`, { method: 'POST' }),
  getReportUrl: (id: string) => `${API_BASE}/api/jobs/${id}/report.pdf`,
};
