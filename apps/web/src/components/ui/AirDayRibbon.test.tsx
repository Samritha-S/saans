import { afterEach, describe, expect, it, vi } from 'vitest';
import { cleanup, fireEvent, render, screen } from '@testing-library/react';
import { AirDayRibbon } from './AirDayRibbon';
import { EmergencyInterrupt } from './EmergencyInterrupt';
import { Hero } from './Hero';
import { LineChart } from './LineChart';
import { StackedRibbons } from './StackedRibbons';
import { makeFixtureForecast } from '../../data/fixtures';

afterEach(() => {
  cleanup();
});

describe('Phase U1 core components', () => {
  it('renders AirDayRibbon with 24 blocks, text summary, and opens hour sheet on click', () => {
    const hours = Array.from({ length: 24 }, (_, idx) => ({
      ts: new Date(Date.UTC(2026, 10, 28, idx, 0)).toISOString(),
      pm25: 40 + idx * 5,
    }));

    render(
      <AirDayRibbon
        hours={hours}
        bestStartTs={hours[2].ts}
        bestEndTs={hours[4].ts}
        worstStartTs={hours[18].ts}
        worstEndTs={hours[20].ts}
      />,
    );

    const buttons = screen.getAllByRole('button');
    expect(buttons.length).toBe(24);
    expect(screen.getAllByText(/Best:/i).length).toBeGreaterThanOrEqual(1);

    fireEvent.click(buttons[0]);
    expect(screen.getByRole('dialog')).toBeTruthy();
    expect(screen.getByText(/40 µg\/m³/i)).toBeTruthy();
  });

  it('renders StackedRibbons, Hero, LineChart, and EmergencyInterrupt with 112 link', () => {
    const forecast = makeFixtureForecast('Delhi');
    const ribbonHours = forecast.hours.slice(0, 24).map((h) => ({
      ts: h.forecast_for,
      pm25: h.pm25_forecast,
    }));
    render(
      <div>
        <Hero
          aqi={348}
          category="Very Poor"
          verdict="Keep children and elders indoors today."
          isEstimated={false}
        />
        <StackedRibbons
          series={[
            { label: 'Your usual day', hours: ribbonHours },
            { label: "With today's plan", hours: ribbonHours },
          ]}
          summaryText="About 7% less exposure."
        />
        <LineChart points={forecast.hours} />
      </div>,
    );

    expect(screen.getByText('348')).toBeTruthy();
    expect(screen.getByText('Very Poor')).toBeTruthy();
    expect(screen.getByText('Your usual day')).toBeTruthy();
    expect(screen.getByText(/Next 48 hours/i)).toBeTruthy();

    const onDismiss = vi.fn();
    render(<EmergencyInterrupt onDismiss={onDismiss} />);
    const link = screen.getByRole('link', { name: /Call 112/i }) as HTMLAnchorElement;
    expect(link.href).toContain('tel:112');
  });
});
