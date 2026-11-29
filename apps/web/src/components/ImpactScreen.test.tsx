import { afterEach, describe, expect, it, vi } from 'vitest';
import { cleanup, render, screen } from '@testing-library/react';
import { ImpactScreen } from './ImpactScreen';
import type { ApiDailyImpact } from '../api/client';

const SAMPLE_IMPACT: ApiDailyImpact = {
  exposure_baseline: {
    value: 2140,
    unit: 'ug*h/m3',
    label: 'Baseline',
    confidence: 'low',
    inputs: {},
    assumptions: ['Hours spent outdoors/indoors are default, not your routine.'],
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
    assumptions: ['Hours spent outdoors/indoors are default, not your routine.'],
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
};

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
});

describe('ImpactScreen', () => {
  it('shows default-routine disclaimer on shareable weekly card and share text', async () => {
    vi.stubGlobal(
      'fetch',
      vi.fn(async () => {
        return new Response(
          JSON.stringify({
            week_label: 'This Week',
            city: 'Delhi',
            actions_completed: 4,
            actions_total: 7,
            weekly_score: {
              value: 39,
              unit: 'score',
              label: 'Weekly impact score',
              confidence: 'low',
              inputs: {},
              assumptions: [],
              constants_version: '2026.11.3',
              calc_id: 'c_wk',
              metadata: {},
            },
            uses_default_hours: true,
            routine_note: 'Estimate based on a default routine, not your actual day.',
            share_text:
              'AirWise Weekly Summary (Delhi): completed 4/7 protective steps, weekly score 39/100 (rough estimate). Estimate based on a default routine, not your actual day.',
          }),
          { status: 200 },
        );
      }),
    );

    render(<ImpactScreen impact={SAMPLE_IMPACT} loading={false} city="Delhi" />);
    expect(await screen.findByText(/Shareable Weekly Summary \(Delhi\)/i)).toBeTruthy();
    const matches = screen.getAllByText(
      /Estimate based on a default routine, not your actual day/i,
    );
    expect(matches.length).toBe(1);
    expect(screen.queryByText(/0 hours/i)).toBeNull();
  });
});
