import { describe, test, expect, vi } from 'vitest';
import { render, screen, fireEvent } from '@testing-library/react';
import ServicePicker from '../components/Setup/ServicePicker';
import '../i18n';

describe('ServicePicker Component', () => {
  test('renders all 5 services', () => {
    const handleSelect = vi.fn();
    render(<ServicePicker selectedService="flood" onSelect={handleSelect} />);

    // Check for the 5 emojis or names
    expect(screen.getByText('🌊')).toBeInTheDocument();
    expect(screen.getByText('🏗️')).toBeInTheDocument();
    expect(screen.getByText('📉')).toBeInTheDocument();
    expect(screen.getByText('🌍')).toBeInTheDocument();
    expect(screen.getByText('💧')).toBeInTheDocument();
  });

  test('in-development services are disabled', () => {
    const handleSelect = vi.fn();
    render(<ServicePicker selectedService="flood" onSelect={handleSelect} />);

    // Find the development badge elements
    const devBadges = screen.getAllByText(/قيد التطوير|In Development/i);
    expect(devBadges.length).toBeGreaterThanOrEqual(1);

    // Clicking soil moisture (which is in development) should not invoke onSelect
    const soilMoistureIcon = screen.getByText('💧');
    const soilCard = soilMoistureIcon.closest('[role="button"]') || soilMoistureIcon;
    fireEvent.click(soilCard);

    expect(handleSelect).not.toHaveBeenCalledWith('soil_moisture');
  });

  test('clicking available service calls onSelect', () => {
    const handleSelect = vi.fn();
    render(<ServicePicker selectedService="flood" onSelect={handleSelect} />);

    // Urban is an available service
    const urbanIcon = screen.getByText('🏗️');
    const urbanCard = urbanIcon.closest('[role="button"]') || urbanIcon;
    fireEvent.click(urbanCard);

    expect(handleSelect).toHaveBeenCalledWith('urban');
  });
});
