import { Suspense, lazy, memo, useMemo } from 'react';
import type { ApiDailyPlan } from '../api/client';
import type { CurrentAirData, DailyImpactSummary, ForecastData } from '../types/airwise';
import { cleanCopy } from '../utils/copy';
import { formatTimeIST, formatWindowRangeIST, verdictForCategory } from '../utils/ist';
import { AirDayRibbon } from './ui/AirDayRibbon';
import { ConfidenceText } from './ui/ConfidenceText';
import { Expander } from './ui/Expander';
import { GlanceRow } from './ui/GlanceRow';
import { Hero } from './ui/Hero';

const LineChart = lazy(() => import('./ui/LineChart').then((m) => ({ default: m.LineChart })));

interface TodayScreenProps {
  city: string;
  air: CurrentAirData;
  forecast: ForecastData;
  impact: DailyImpactSummary;
  plan: ApiDailyPlan | null;
  loading: boolean;
  error: string | null;
  hasSensitiveMember: boolean;
  profileIsEmpty: boolean;
  simpleMode?: boolean;
  onCityChange: (city: string) => void;
  onOpenPlan: () => void;
  onOpenImpact: () => void;
  onOpenOnboarding: () => void;
}

const POLLUTANT_NAMES: Array<{
  key: string;
  label: string;
  unit: string;
}> = [
  { key: 'pm25', label: 'Fine particles (PM2.5)', unit: 'µg/m³' },
  { key: 'pm10', label: 'Coarse particles (PM10)', unit: 'µg/m³' },
  { key: 'no2', label: 'Nitrogen dioxide (NO2)', unit: 'µg/m³' },
  { key: 'so2', label: 'Sulfur dioxide (SO2)', unit: 'µg/m³' },
  { key: 'co', label: 'Carbon monoxide (CO)', unit: 'mg/m³' },
  { key: 'o3', label: 'Ozone (O3)', unit: 'µg/m³' },
];

export const TodayScreen = memo(function TodayScreen({
  city,
  air,
  forecast,
  impact,
  plan,
  loading,
  error,
  hasSensitiveMember,
  profileIsEmpty,
  simpleMode = false,
  onCityChange,
  onOpenPlan,
  onOpenImpact,
  onOpenOnboarding,
}: TodayScreenProps) {
  const isModeled = air.is_modeled_fallback || air.source === 'open-meteo-modeled';
  const bestWindowText = forecast.best_window
    ? formatWindowRangeIST(forecast.best_window.start, forecast.best_window.end)
    : null;

  const updatedTime = formatTimeIST(air.observed_at);
  const isStale = air.stale || air.age_seconds >= 3 * 3600;
  const staleHours = Math.max(3, Math.round(air.age_seconds / 3600));

  const contextText = isStale
    ? `Last updated ${staleHours} hours ago · ${city}`
    : isModeled
      ? `Estimated air quality · ${city} · updated ${updatedTime} IST`
      : `Air quality now · ${city} · updated ${updatedTime} IST`;

  const verdict = verdictForCategory(air.category, bestWindowText, hasSensitiveMember);

  const exposurePercent =
    impact.baseline_value > 0
      ? Math.max(
          0,
          Math.round(((impact.baseline_value - impact.plan_value) / impact.baseline_value) * 100),
        )
      : 0;

  const dominantEntry = POLLUTANT_NAMES.find((p) => p.key === air.dominant_pollutant.toLowerCase());
  const dominantSentence = dominantEntry
    ? `${dominantEntry.label} are the main pollutant.`
    : `${air.dominant_pollutant} is the main pollutant.`;

  const availablePollutants = POLLUTANT_NAMES.filter((p) => air.pollutants[p.key] != null);

  const topActionTitle = cleanCopy(
    plan?.actions[0]?.title ?? 'Check Today’s Plan for household steps.',
  );

  const maskAdvice =
    air.aqi > 200
      ? 'Wear a snug N95 or FFP2 mask outdoors.'
      : air.aqi > 100
        ? 'Consider an N95 mask for long outdoor commutes.'
        : 'Mask not needed for general outdoor errands.';

  const homeAirAdvice =
    air.aqi > 200 && bestWindowText
      ? `Keep windows closed except ${bestWindowText}.`
      : bestWindowText
        ? `Best ventilation window: ${bestWindowText}.`
        : 'Ventilate briefly when outdoor air feels clearer.';

  const ribbonHours = useMemo(
    () =>
      forecast.hours.slice(0, 24).map((h) => ({
        ts: h.forecast_for,
        pm25: h.pm25_forecast,
      })),
    [forecast.hours],
  );

  if (loading && !air) {
    return (
      <div aria-busy="true" className="mx-auto grid max-w-[960px] gap-4 px-5 py-4">
        <div className="h-52 bg-paper-2" />
        <div className="h-20 bg-paper-2" />
        <div className="h-44 bg-paper-2" />
      </div>
    );
  }

  return (
    <div>
      {/* Title + single context line */}
      <div className="mx-auto max-w-[960px] px-5 pb-3">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <label className="inline-flex items-center gap-2">
            <span className="sr-only">City</span>
            <select
              aria-label="City"
              value={city}
              onChange={(e) => onCityChange(e.target.value)}
              className="h-12 cursor-pointer border border-rule bg-paper px-3 text-[20px] font-bold text-ink md:text-[24px]"
              style={{ fontFamily: 'var(--font-display)' }}
            >
              <option value="Delhi">Delhi</option>
              <option value="Lucknow">Lucknow</option>
              <option value="Salem">Salem</option>
            </select>
          </label>
          {loading && (
            <span role="status" className="text-[14px] text-ink-2">
              Updating for {city}…
            </span>
          )}
        </div>
        <p className="m-0 text-[15px] text-ink-2">{contextText}</p>
        {error && (
          <p role="alert" className="mt-2 mb-0 text-ink">
            {error}
          </p>
        )}
      </div>

      {/* 1. Full-width Hero */}
      <Hero
        aqi={air.aqi}
        category={air.category}
        verdict={verdict}
        isEstimated={isModeled}
        simpleMode={simpleMode}
      />

      <div className="mx-auto max-w-[960px] px-5">
        <p className="mt-3 mb-0 text-[15px] text-ink-2">
          AQI (Air Quality Index) runs from 0 (clean air) to 500 (severe smog); above 100 can bother
          sensitive lungs.
        </p>
        {profileIsEmpty && (
          <div className="pt-2">
            <button
              type="button"
              onClick={onOpenOnboarding}
              className="min-h-12 cursor-pointer border-0 bg-transparent p-0 text-left text-[15px] font-medium text-teal underline"
            >
              Tell us who lives with you for better advice
            </button>
          </div>
        )}

        {/* 2. 24-hour Air Day Ribbon */}
        <AirDayRibbon
          hours={ribbonHours}
          bestStartTs={forecast.best_window?.start}
          bestEndTs={forecast.best_window?.end}
          worstStartTs={forecast.worst_window?.start}
          worstEndTs={forecast.worst_window?.end}
        />

        {/* 3. Today at a glance */}
        <section
          aria-labelledby="glance-heading"
          className="mt-6 border-t border-rule pt-5"
          style={{ contentVisibility: 'auto', containIntrinsicSize: 'auto 240px' }}
        >
          <h2
            id="glance-heading"
            className="mt-0 mb-2 text-[22px] font-bold md:text-[26px]"
            style={{ fontFamily: 'var(--font-display)' }}
          >
            Today at a glance
          </h2>
          <GlanceRow
            label="Going out"
            advice={
              bestWindowText ? `Best window: ${bestWindowText}` : 'Prefer brief, essential trips.'
            }
            onClick={onOpenPlan}
          />
          <GlanceRow label="Home air" advice={homeAirAdvice} onClick={onOpenPlan} />
          {!simpleMode && (
            <>
              <GlanceRow label="Mask" advice={maskAdvice} onClick={onOpenPlan} />
              <GlanceRow label="Top action" advice={topActionTitle} onClick={onOpenPlan} />
            </>
          )}
        </section>

        {/* 4. Forecast chart */}
        {!simpleMode && (
          <div style={{ contentVisibility: 'auto', containIntrinsicSize: 'auto 220px' }}>
            <Suspense fallback={<div className="h-44 bg-paper-2" />}>
              <LineChart
                points={forecast.hours}
                bestStartTs={forecast.best_window?.start}
                bestEndTs={forecast.best_window?.end}
              />
            </Suspense>
            {forecast.stagnation_note && (
              <p className="mt-2 mb-0 text-[15px] text-ink-2">{forecast.stagnation_note}</p>
            )}
          </div>
        )}

        {/* 5. Pollutants (plain list; single column unless 3+ items) */}
        <section
          aria-labelledby="pollutants-heading"
          className="mt-6 border-t border-rule pt-5"
          style={{ contentVisibility: 'auto', containIntrinsicSize: 'auto 260px' }}
        >
          <h2
            id="pollutants-heading"
            className="mt-0 mb-2 text-[22px] font-bold md:text-[26px]"
            style={{ fontFamily: 'var(--font-display)' }}
          >
            Pollutants
          </h2>
          <p className="mt-0 mb-3 text-ink-2">{dominantSentence}</p>
          {!simpleMode && (
            <dl
              className={
                availablePollutants.length >= 3 ? 'm-0 grid gap-3 md:grid-cols-2' : 'm-0 grid gap-2'
              }
            >
              {availablePollutants.map((p) => (
                <div
                  key={p.key}
                  className="flex items-baseline justify-between border-t border-rule pt-2"
                >
                  <dt className="text-ink">{p.label}</dt>
                  <dd className="tabular-nums m-0 font-bold">
                    {air.pollutants[p.key]} {p.unit}
                  </dd>
                </div>
              ))}
            </dl>
          )}
        </section>

        {/* 6. Exposure sentence */}
        <section
          aria-labelledby="exposure-heading"
          className="mt-6 border-t border-rule pt-5"
          style={{ contentVisibility: 'auto', containIntrinsicSize: 'auto 140px' }}
        >
          <h2
            id="exposure-heading"
            className="mt-0 mb-2 text-[22px] font-bold md:text-[26px]"
            style={{ fontFamily: 'var(--font-display)' }}
          >
            Your exposure
          </h2>
          <p className="mt-0 mb-2">
            Following today&apos;s plan could cut your exposure by about{' '}
            <strong className="tabular-nums">{exposurePercent}%</strong> (
            <ConfidenceText confidence={impact.confidence} />, based on a default routine).
          </p>
          <button
            type="button"
            onClick={onOpenImpact}
            className="min-h-12 cursor-pointer border-0 bg-transparent p-0 text-left text-[15px] font-medium text-teal underline"
          >
            See full exposure and weekly impact
          </button>
        </section>

        {/* 7. About this data expander */}
        <div
          className="mt-4"
          style={{ contentVisibility: 'auto', containIntrinsicSize: 'auto 64px' }}
        >
          <Expander label="About this data">
            <div className="grid gap-3 text-[15px]">
              <p className="m-0">
                <strong>Source:</strong>{' '}
                {isModeled
                  ? 'Weather model estimate for your area (no nearby monitoring station).'
                  : `Station reading at ${air.station.name ?? 'local monitor'} (${air.station.distance_km ?? '?'} km away).`}
              </p>
              <p className="m-0">
                <strong>Updated:</strong> {updatedTime} IST
              </p>
              {air.provisional && (
                <p className="m-0">
                  <strong>Provisional AQI:</strong> Less than 16 of 24 hourly readings were
                  available for a full CPCB rolling average.
                </p>
              )}
              <p className="m-0 text-ink-2">
                Confidence words: &ldquo;measured&rdquo; means direct verified inputs; &ldquo;good
                estimate&rdquo; means modeled with verified factors; &ldquo;rough estimate&rdquo;
                means default routine assumptions or unverified literature constants were used.
              </p>
              <p className="m-0 text-ink-2">
                <strong className="text-ink">About Saans:</strong> Saans (Hindi for breath) helps
                families plan their day around the air.
              </p>
            </div>
          </Expander>
        </div>
      </div>
    </div>
  );
});
