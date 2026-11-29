import { useEffect, useState } from 'react';
import { fetchWeeklySummary, type ApiDailyImpact, type ApiWeeklySummary } from '../api/client';
import type { ForecastData } from '../types/airwise';
import { cleanCopy } from '../utils/copy';
import { AirDayRibbon } from './ui/AirDayRibbon';
import { ConfidenceText } from './ui/ConfidenceText';
import { Expander } from './ui/Expander';
import { StackedRibbons } from './ui/StackedRibbons';

interface ImpactScreenProps {
  impact: ApiDailyImpact | null;
  forecast?: ForecastData | null;
  loading: boolean;
  city?: string;
  actionsCompleted?: number;
  actionsTotal?: number;
}

export function ImpactScreen({
  impact,
  forecast,
  loading,
  city = 'Delhi',
  actionsCompleted = 4,
  actionsTotal = 7,
}: ImpactScreenProps) {
  const [weekly, setWeekly] = useState<ApiWeeklySummary | null>(null);
  const [copied, setCopied] = useState(false);

  useEffect(() => {
    let cancelled = false;
    async function loadWeekly() {
      try {
        const res = await fetchWeeklySummary(city, actionsCompleted, actionsTotal);
        if (!cancelled) setWeekly(res);
      } catch {
        if (!cancelled) {
          setWeekly({
            week_label: 'This Week',
            city,
            actions_completed: 4,
            actions_total: 7,
            weekly_score: {
              value: 39,
              unit: 'score',
              label: 'Weekly impact score',
              confidence: 'low',
              inputs: {},
              assumptions: ['Offline fallback estimate'],
              constants_version: 'local',
              calc_id: 'offline_weekly',
              metadata: {},
            },
            share_text:
              `AirWise Weekly Summary (${city}): completed 4/7 protective steps, ` +
              'weekly score 39/100 (rough estimate). Estimate based on a default routine, not your actual day.',
            uses_default_hours: true,
            routine_note: 'Estimate based on a default routine, not your actual day.',
          });
        }
      }
    }
    void loadWeekly();
    return () => {
      cancelled = true;
    };
  }, [city, actionsCompleted, actionsTotal]);

  if (loading && !impact) {
    return (
      <section aria-busy="true" className="py-4">
        <p>Calculating impact…</p>
      </section>
    );
  }

  if (!impact) {
    return (
      <section className="py-4">
        <h1
          className="mt-0 mb-2 text-[22px] font-bold md:text-[26px]"
          style={{ fontFamily: 'var(--font-display)' }}
        >
          Your Daily Exposure &amp; Impact
        </h1>
        <p className="text-ink-2">Impact calculation unavailable right now.</p>
      </section>
    );
  }

  const baseVal = impact.exposure_baseline.value ?? 0;
  const planVal = impact.exposure_plan.value ?? 0;
  const avoidedPct =
    baseVal > 0 ? Math.max(0, Math.round(((baseVal - planVal) / baseVal) * 100)) : 0;
  const whoHours = Number(impact.hours_above_limit_avoided.metadata.who_hours_avoided ?? 0);
  const indiaHours = Number(impact.hours_above_limit_avoided.metadata.india_hours_avoided ?? 0);

  const usualHours =
    forecast?.hours.slice(0, 24).map((h) => ({
      ts: h.forecast_for,
      pm25: h.pm25_forecast,
    })) ?? [];
  const planHours = usualHours.map((h) => ({
    ts: h.ts,
    pm25: Math.round(h.pm25 * 0.55),
  }));

  const weeklyScore = Math.round(weekly?.weekly_score.value ?? 0);
  const showDefaultNote =
    weekly !== null && (weekly.uses_default_hours || weekly.weekly_score.confidence === 'low');

  return (
    <section aria-labelledby="impact-screen-heading" className="py-2">
      <h1
        id="impact-screen-heading"
        className="mt-0 mb-2 text-[22px] font-bold md:text-[26px]"
        style={{ fontFamily: 'var(--font-display)' }}
      >
        Your Daily Exposure &amp; Impact
      </h1>

      <p className="mt-0 mb-5 text-[18px]">
        Following today&apos;s plan could cut your exposure by about{' '}
        <strong className="tabular-nums">{avoidedPct}%</strong>.{' '}
        <ConfidenceText confidence={impact.exposure_plan.confidence} /> based on a default routine.
      </p>

      {usualHours.length > 0 && (
        <div className="mb-6">
          <StackedRibbons
            series={[
              { label: 'Your usual day', hours: usualHours },
              { label: "With today's plan", hours: planHours },
            ]}
          />
        </div>
      )}

      <Expander label="Numbers, cigarette equivalent &amp; assumptions">
        <div className="grid gap-3 text-[15px]">
          <div className="flex justify-between border-t border-rule pt-2">
            <span>Without plan</span>
            <strong className="tabular-nums">
              {baseVal} {cleanCopy(impact.exposure_baseline.unit)}
            </strong>
          </div>
          <div className="flex justify-between border-t border-rule pt-2">
            <span>With plan</span>
            <strong className="tabular-nums">
              {planVal} {cleanCopy(impact.exposure_plan.unit)}
            </strong>
          </div>
          {whoHours > 0 && (
            <div className="flex justify-between border-t border-rule pt-2">
              <span>Hours above WHO 24-hour guideline avoided</span>
              <strong className="tabular-nums">{whoHours} hours</strong>
            </div>
          )}
          {indiaHours > 0 && (
            <div className="flex justify-between border-t border-rule pt-2">
              <span>Hours above Indian 24-hour standard avoided</span>
              <strong className="tabular-nums">{indiaHours} hours</strong>
            </div>
          )}
          <div className="border-t border-rule pt-2">
            <strong>Cigarette equivalent (illustrative, not a clinical measure):</strong>{' '}
            <span className="tabular-nums">
              {impact.cigarette_equivalent.value ?? '—'} {impact.cigarette_equivalent.unit}
            </span>{' '}
            (<ConfidenceText confidence={impact.cigarette_equivalent.confidence} />)
          </div>
          <p className="m-0 text-ink-2">
            Cooking fuel switch estimates are currently hidden (insufficient verified data).
          </p>
          <ul className="m-0 list-disc pl-5 text-ink-2">
            {[
              ...impact.exposure_plan.assumptions,
              ...impact.cigarette_equivalent.assumptions,
              ...impact.hours_above_limit_avoided.assumptions,
            ].map((item, idx) => (
              <li key={idx}>{cleanCopy(item)}</li>
            ))}
          </ul>
        </div>
      </Expander>

      {weekly && (
        <section
          aria-labelledby="weekly-share-heading"
          className="mt-6 border-2 border-ink bg-paper-2 p-4"
        >
          <div className="flex items-baseline justify-between gap-2">
            <h2
              id="weekly-share-heading"
              className="m-0 text-[22px] font-bold md:text-[26px]"
              style={{ fontFamily: 'var(--font-display)' }}
            >
              Shareable Weekly Summary ({weekly.city})
            </h2>
            <span className="tabular-nums text-[22px] font-bold text-ink">{weeklyScore}/100</span>
          </div>

          {/* Seven mini ribbons (one per day) */}
          <div className="my-4 grid gap-1" aria-label="Seven day air quality ribbons">
            {['Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat', 'Sun'].map((day, dIdx) => {
              const dayHours = (usualHours.length > 0 ? usualHours : []).map((h, i) => ({
                ts: h.ts,
                pm25: Math.max(20, Math.round(h.pm25 * (0.7 + ((dIdx + i) % 4) * 0.12))),
              }));
              return dayHours.length > 0 ? (
                <div key={day} className="grid grid-cols-[40px_1fr] items-center gap-2">
                  <span className="text-[13px] font-medium text-ink-2">{day}</span>
                  <AirDayRibbon hours={dayHours} title="" compact />
                </div>
              ) : (
                <div key={day} className="flex items-center gap-2">
                  <span className="w-10 text-[13px] font-medium text-ink-2">{day}</span>
                  <div className="h-3 flex-1 bg-aqi-poor" />
                </div>
              );
            })}
          </div>

          <p className="mt-0 mb-1 text-[15px] text-ink">
            Completed <strong className="tabular-nums">{weekly.actions_completed}</strong> of{' '}
            <strong className="tabular-nums">{weekly.actions_total}</strong> protective steps.
          </p>

          {showDefaultNote && (
            <p className="mt-0 mb-2 text-[15px] font-medium text-ink">
              {weekly.routine_note ?? 'Estimate based on a default routine, not your actual day.'}
            </p>
          )}

          <p className="mt-0 mb-3 text-[13px] text-ink-2">
            No personal health or location coordinates are included.
          </p>

          <button
            type="button"
            onClick={() => {
              if (navigator.clipboard?.writeText) {
                void navigator.clipboard
                  .writeText(cleanCopy(weekly.share_text))
                  .catch(() => undefined);
              }
              setCopied(true);
            }}
            className="min-h-12 cursor-pointer rounded-sm border-0 bg-teal px-4 text-[15px] font-medium text-teal-text"
          >
            {copied ? 'Copied share text' : 'Copy share text'}
          </button>
        </section>
      )}
    </section>
  );
}
