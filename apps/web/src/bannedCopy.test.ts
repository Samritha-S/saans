import { createElement } from 'react';
import { afterEach, describe, expect, it, vi } from 'vitest';
import { cleanup, fireEvent, render, screen } from '@testing-library/react';
import { App } from './App';
import { FIXTURE_AIR, makeFixtureForecast } from './data/fixtures';
import en from './i18n/en.json';
import { cleanCopy } from './utils/copy';
import { formatTimeIST } from './utils/ist';

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
});

describe('Banned copy and global formatting checks', () => {
  it('never contains the word "unsafe" in i18n copy', () => {
    const allCopy = JSON.stringify(en).toLowerCase();
    expect(allCopy).not.toContain('unsafe');
  });

  it('formats IST 12-hour times consistently and maps raw copy IDs', () => {
    expect(formatTimeIST('2026-11-28T09:00:00Z')).toBe('2:30 PM');
    expect(cleanCopy('two_wheeler emits kg_co2 and PM25 at 10 ug*h/m3')).toBe(
      'two-wheeler emits CO2 and PM2.5 at 10 µg/m³',
    );
  });

  it('keeps rendered Today, Plan, and Impact screens free of raw IDs and unsafe, and syncs best window', async () => {
    vi.stubGlobal(
      'fetch',
      vi.fn(async (input: RequestInfo | URL) => {
        const url = String(input);
        if (url.includes('/v1/auth/anonymous')) {
          return new Response(
            JSON.stringify({ user_id: 'u_test', device_secret: 'sec', access_token: 'tok' }),
            { status: 201 },
          );
        }
        if (url.includes('/v1/air/current')) {
          return new Response(JSON.stringify(FIXTURE_AIR.Salem), { status: 200 });
        }
        if (url.includes('/v1/air/forecast')) {
          return new Response(JSON.stringify(makeFixtureForecast('Salem')), { status: 200 });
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
                assumptions: [],
                constants_version: '2026.11.3',
                calc_id: 'c_b',
                metadata: {},
              },
              exposure_plan: {
                value: 1180,
                unit: 'ug*h/m3',
                label: 'Plan',
                confidence: 'low',
                inputs: {},
                assumptions: [],
                constants_version: '2026.11.3',
                calc_id: 'c_p',
                metadata: {},
              },
              cigarette_equivalent: {
                value: 2.2,
                unit: 'cigarettes',
                label: 'Illustrative',
                confidence: 'low',
                inputs: {},
                assumptions: [],
                constants_version: '2026.11.3',
                calc_id: 'c_c',
                metadata: {},
              },
              hours_above_limit_avoided: {
                value: 2,
                unit: 'hours',
                label: 'hours avoided',
                confidence: 'low',
                inputs: {},
                assumptions: [],
                constants_version: '2026.11.3',
                calc_id: 'c_h',
                metadata: { who_hours_avoided: 2, india_hours_avoided: 1 },
              },
            }),
            { status: 200 },
          );
        }
        if (url.includes('/v1/plan/today')) {
          return new Response(
            JSON.stringify({
              plan_id: 'p1',
              date: '2026-11-28',
              city: 'Salem',
              aqi: 150,
              rules_version: '2026.11.1',
              actions: [
                {
                  id: 'a1',
                  rule_id: 'r1',
                  time_slot: '2:30 PM',
                  title: 'Avoid two_wheeler commute in peak smog',
                  category: 'commute',
                  status: 'pending',
                  why_calc_id: 'c1',
                  why_value: 45,
                  why_unit: 'ug*h/m3',
                  why_label: 'PM25 exposure',
                  why_confidence: 'low',
                  why_assumptions: [],
                },
              ],
            }),
            { status: 200 },
          );
        }
        return new Response('{}', { status: 404 });
      }),
    );

    const { container } = render(createElement(App));
    fireEvent.change(screen.getByRole('combobox', { name: /City/i }), {
      target: { value: 'Salem' },
    });
    await screen.findByText(/Estimated air quality · Salem/i);

    const todayBest = screen.getAllByText(/Best:/i)[0].textContent ?? '';
    const expectedWindow = todayBest.replace(/^Best:\s*/i, '').trim();

    const checkForbidden = (txt: string) => {
      const lower = txt.toLowerCase();
      expect(lower).not.toContain('unsafe');
      expect(lower).not.toContain('safe to go out');
      expect(lower).not.toContain('safe hour');
      expect(lower).not.toContain('good time for outdoor');
      expect(txt).not.toContain('open-meteo-modeled');
      expect(txt).not.toContain('two_wheeler');
      expect(txt).not.toContain('kg_co2');
      expect(txt).not.toContain('ug*h/m3');
      expect(txt).not.toMatch(/\bPM25\b/);
      expect(txt).not.toMatch(/\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}/);
    };

    checkForbidden(container.textContent ?? '');

    // Navigate to Plan and verify first action time equals Today's best window and clean copy
    fireEvent.click(screen.getByRole('button', { name: /^Plan$/i }));
    const windowMatches = await screen.findAllByText(new RegExp(expectedWindow, 'i'));
    expect(windowMatches.length).toBeGreaterThanOrEqual(1);
    const firstActionTime = expectedWindow.split(' to ')[0].trim();
    expect(screen.getAllByText(firstActionTime).length).toBeGreaterThanOrEqual(1);
    checkForbidden(container.textContent ?? '');

    // Navigate to Impact and verify clean copy and uncertainty disclosure
    fireEvent.click(screen.getByRole('button', { name: /^Impact$/i }));
    await screen.findByRole('heading', { name: /Your Daily Exposure/i });
    checkForbidden(container.textContent ?? '');
    expect(cleanCopy('Low confidence: unverified constants used (vr_light).')).toContain(
      'not yet verified',
    );
  });
});
