import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { cleanup, fireEvent, render, screen } from '@testing-library/react';
import { App } from './App';
import { FIXTURE_AIR, makeFixtureForecast } from './data/fixtures';

beforeEach(() => {
  vi.stubGlobal(
    'fetch',
    vi.fn(async (input: RequestInfo | URL) => {
      const url = String(input);
      const city = url.includes('Salem') ? 'Salem' : url.includes('Lucknow') ? 'Lucknow' : 'Delhi';
      if (url.includes('/v1/air/current')) {
        return new Response(JSON.stringify(FIXTURE_AIR[city]), { status: 200 });
      }
      if (url.includes('/v1/air/forecast')) {
        return new Response(JSON.stringify(makeFixtureForecast(city)), { status: 200 });
      }
      if (url.includes('/v1/impact/daily')) {
        return new Response(
          JSON.stringify({
            exposure_baseline: {
              value: 2140,
              unit: 'ug*h/m3',
              label: 'Baseline',
              confidence: 'low',
              inputs: {},
              assumptions: ['WHO 24h guideline'],
              constants_version: '2026.11.3',
              calc_id: 'c_base',
              metadata: {},
            },
            exposure_plan: {
              value: 1180,
              unit: 'ug*h/m3',
              label: 'Plan',
              confidence: 'low',
              inputs: {},
              assumptions: ['Indoor shelter'],
              constants_version: '2026.11.3',
              calc_id: 'c_plan',
              metadata: {},
            },
            cigarette_equivalent: {
              value: 2.2,
              unit: 'cigarettes',
              label: 'Illustrative',
              confidence: 'low',
              inputs: {},
              assumptions: ['Berkeley Earth'],
              constants_version: '2026.11.3',
              calc_id: 'c_cig',
              metadata: {},
            },
            hours_above_limit_avoided: {
              value: 2,
              unit: 'hours',
              label: 'hours above the WHO 24-hour guideline level',
              confidence: 'low',
              inputs: {},
              assumptions: ['WHO 15 ug/m3', 'India 60 ug/m3'],
              constants_version: '2026.11.3',
              calc_id: 'c_hrs',
              metadata: { who_hours_avoided: 2, india_hours_avoided: 1 },
            },
          }),
          { status: 200 },
        );
      }
      if (url.includes('/v1/plan/today')) {
        return new Response(
          JSON.stringify({
            plan_id: 'plan_1',
            date: '2026-11-28',
            city,
            aqi: FIXTURE_AIR[city].aqi,
            rules_version: '2026.11.1',
            actions: [
              {
                id: 'act_1',
                rule_id: 'ventilation_best_window',
                time_slot: '13:00-15:00',
                title: 'Ventilate briefly during the cleanest 2-hour window',
                category: 'ventilation',
                status: 'pending',
                why_calc_id: 'c_plan',
                why_value: 45,
                why_unit: 'ug/m3',
                why_label: 'Estimated indoor PM2.5',
                why_confidence: 'low',
                why_assumptions: ['Unverified ACH constant'],
              },
            ],
          }),
          { status: 200 },
        );
      }
      return new Response('{}', { status: 404 });
    }),
  );
});

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
});

describe('AirWise Web App', () => {
  it('renders dashboard with AQI badge, persistent 112 footer, and rough estimate confidence', async () => {
    render(<App />);
    expect(screen.getByRole('heading', { name: 'AirWise' })).toBeTruthy();
    expect(await screen.findByRole('status', { name: /AQI 348, Very Poor/i })).toBeTruthy();
    expect(screen.getByText('If this is an emergency, call 112.')).toBeTruthy();
    expect(screen.getByText(/Prototype, not medical advice/i)).toBeTruthy();
    expect(screen.getByText(/rough estimate/i)).toBeTruthy();
  });

  it('switches to Salem and shows modeled estimate labels without station name or unsafe', async () => {
    const { container } = render(<App />);
    const citySelect = screen.getAllByLabelText(/City:/i)[0];
    fireEvent.change(citySelect, { target: { value: 'Salem' } });
    expect(await screen.findByText('Estimated AQI')).toBeTruthy();
    expect(screen.getByText('Modeled estimate for your area')).toBeTruthy();
    expect(screen.getByText(/Model estimate for 2026-11-28T12:00:00Z/i)).toBeTruthy();
    expect(screen.queryByText(/Age: 0 min ago/i)).toBeNull();
    expect(screen.queryByText(/Sona College/i)).toBeNull();
    expect(container.textContent?.toLowerCase()).not.toContain('unsafe');
  });

  it('navigates across Plan, Impact, Onboarding, and Settings & Privacy screens', async () => {
    render(<App />);
    fireEvent.click(screen.getByRole('button', { name: /High contrast/i }));
    expect(document.documentElement.dataset.contrast).toBe('high');

    fireEvent.click(screen.getByRole('button', { name: /Today's Plan/i }));
    expect(await screen.findByRole('heading', { name: /Today's Plan/i })).toBeTruthy();

    fireEvent.click(screen.getByRole('button', { name: /^Impact$/i }));
    expect(await screen.findByRole('heading', { name: /Your Daily Exposure/i })).toBeTruthy();

    fireEvent.click(screen.getByRole('button', { name: /^Chat$/i }));
    expect(await screen.findByRole('heading', { name: /AirWise Assistant/i })).toBeTruthy();
    expect(screen.getByText(/Demo mode, scripted answers/i)).toBeTruthy();
    expect(screen.getByRole('button', { name: /Clear chat/i })).toBeTruthy();
    expect(screen.getByText('If this is an emergency, call 112.')).toBeTruthy();

    fireEvent.click(screen.getByRole('button', { name: /Setup Profile/i }));
    expect(await screen.findByRole('heading', { name: /Quick Family Setup/i })).toBeTruthy();

    fireEvent.click(screen.getByRole('button', { name: /Settings & Privacy/i }));
    expect(
      await screen.findByRole('heading', { name: /Privacy & Consent Management/i }),
    ).toBeTruthy();
    expect(screen.getByRole('button', { name: /Delete My Data/i })).toBeTruthy();
  });
});
