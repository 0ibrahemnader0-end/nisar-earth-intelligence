import { describe, test, expect } from 'vitest';
import { render, screen } from '@testing-library/react';
import KPICards from '../components/Results/KPICards';
import { KPI } from '../api/types';
import '../i18n';

describe('KPICards Component', () => {
  const mockKpis: KPI[] = [
    {
      id: 'general_status',
      label_en: 'General Status',
      label_ar: 'الحالة العامة',
      value: 'Stable',
      status_type: 'normal',
    },
    {
      id: 'affected_area',
      label_en: 'Affected Area',
      label_ar: 'المنطقة المتأثرة',
      value: '45.2',
      unit: 'km²',
    },
    {
      id: 'max_change',
      label_en: 'Maximum Change',
      label_ar: 'أقصى تغيير',
      value: '-12',
      unit: 'mm',
    },
    {
      id: 'analysis_period',
      label_en: 'Analysis Period',
      label_ar: 'فترة التحليل',
      value: '8',
      unit: 'observations',
    },
  ];

  test('renders 4 KPI cards', () => {
    render(<KPICards kpis={mockKpis} />);

    expect(screen.getByTestId('kpi-card-0')).toBeInTheDocument();
    expect(screen.getByTestId('kpi-card-1')).toBeInTheDocument();
    expect(screen.getByTestId('kpi-card-2')).toBeInTheDocument();
    expect(screen.getByTestId('kpi-card-3')).toBeInTheDocument();
  });

  test('displays correct values and units', () => {
    render(<KPICards kpis={mockKpis} />);

    expect(screen.getByText('Stable')).toBeInTheDocument();
    expect(screen.getByText('45.2')).toBeInTheDocument();
    expect(screen.getByText('km²')).toBeInTheDocument();
    expect(screen.getByText('-12')).toBeInTheDocument();
    expect(screen.getByText('mm')).toBeInTheDocument();
    expect(screen.getByText('8')).toBeInTheDocument();
    expect(screen.getByText('observations')).toBeInTheDocument();
  });
});
