import { describe, test, expect, vi, beforeEach } from 'vitest';
import { render, screen, fireEvent } from '@testing-library/react';
import App from '../App';
import '../i18n';

// Mock Leaflet MapView to avoid Leaflet container sizing errors in JSDOM
vi.mock('../components/Map/MapView', () => ({
  default: () => <div data-testid="mock-map">Map View</div>,
  MapView: () => <div data-testid="mock-map">Map View</div>,
}));

// Mock API client
vi.mock('../api/client', () => ({
  api: {
    getServices: vi.fn().mockResolvedValue([
      {
        id: 'flood',
        name_en: 'Flood Monitoring',
        name_ar: 'رصد الفيضانات',
        description_en: 'Flood description',
        description_ar: 'وصف الفيضانات',
        status: 'available',
      },
    ]),
    checkAvailability: vi.fn().mockResolvedValue({ available: true, granules: [], dates: [] }),
    createJob: vi.fn().mockResolvedValue({ job_id: 'job-test-123' }),
    getJobStatus: vi.fn().mockResolvedValue({
      job_id: 'job-test-123',
      status: 'completed',
      progress: 100,
    }),
    getJobResult: vi.fn().mockResolvedValue({
      kpis: [],
      time_series: [],
      ai_interpretation: {
        what_happened: 'What happened',
        possible_explanation: 'Explanation',
        recommended_actions: [],
      },
      legend: [],
      granule_ids: [],
    }),
    getOverlayUrl: vi.fn().mockReturnValue('/api/jobs/job-test-123/overlay'),
    getReportUrl: vi.fn().mockReturnValue('/api/jobs/job-test-123/report.pdf'),
  },
}));

describe('App Component', () => {
  beforeEach(() => {
    localStorage.clear();
  });

  test('renders app title', () => {
    render(<App />);
    const titleElements = screen.getAllByText(/NISAR Earth Intelligence/i);
    expect(titleElements.length).toBeGreaterThan(0);
  });

  test('language toggle switches language', () => {
    render(<App />);
    const toggleButton = screen.getByRole('button', { name: /toggle language/i });
    expect(toggleButton).toBeInTheDocument();

    const initialText = toggleButton.textContent;
    // Click toggle
    fireEvent.click(toggleButton);

    const toggledText = toggleButton.textContent;
    expect(toggledText).not.toEqual(initialText);
  });
});
