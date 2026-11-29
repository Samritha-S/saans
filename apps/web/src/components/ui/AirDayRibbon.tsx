import { memo, useState } from 'react';
import {
  aqiCategoryFromValue,
  aqiFieldTokens,
  formatHourIST,
  formatTimeIST,
  pm25ToApproxAqi,
} from '../../utils/ist';
import { AqiMarker } from '../Icons';
import { Sheet } from './Sheet';

export interface RibbonHour {
  ts: string;
  pm25: number;
  aqi?: number;
  label?: string;
}

interface AirDayRibbonProps {
  hours: RibbonHour[];
  bestStartTs?: string | null;
  bestEndTs?: string | null;
  worstStartTs?: string | null;
  worstEndTs?: string | null;
  nowTs?: string | null;
  title?: string;
  compact?: boolean;
  pins?: Record<number, string>;
}

export const AirDayRibbon = memo(function AirDayRibbon({
  hours,
  bestStartTs,
  bestEndTs,
  worstStartTs,
  worstEndTs,
  nowTs,
  title = 'Next 24 hours',
  compact = false,
  pins,
}: AirDayRibbonProps) {
  const [selectedHour, setSelectedHour] = useState<RibbonHour | null>(null);
  const slice = hours.slice(0, 24);
  if (slice.length === 0) return null;

  const bestStartMs = bestStartTs ? new Date(bestStartTs).getTime() : NaN;
  const bestEndMs = bestEndTs ? new Date(bestEndTs).getTime() : NaN;
  const worstStartMs = worstStartTs ? new Date(worstStartTs).getTime() : NaN;
  const worstEndMs = worstEndTs ? new Date(worstEndTs).getTime() : NaN;
  const nowMs = nowTs ? new Date(nowTs).getTime() : new Date(slice[0].ts).getTime();

  const bestRangeText =
    bestStartTs && bestEndTs
      ? `${formatTimeIST(bestStartTs)} to ${formatTimeIST(bestEndTs)}`
      : null;
  const worstRangeText =
    worstStartTs && worstEndTs
      ? `${formatTimeIST(worstStartTs)} to ${formatTimeIST(worstEndTs)}`
      : null;

  const categories = slice.map((h) => aqiCategoryFromValue(h.aqi ?? pm25ToApproxAqi(h.pm25)));
  const allSameCategory = categories.every((c) => c === categories[0]);

  const selectedAqi = selectedHour ? (selectedHour.aqi ?? pm25ToApproxAqi(selectedHour.pm25)) : 0;
  const selectedCategory = aqiCategoryFromValue(selectedAqi);

  return (
    <section aria-label={title || 'Air quality'} className={compact ? 'mt-1' : 'mt-6'}>
      {title && (
        <div className="mb-2 flex flex-wrap items-baseline justify-between gap-2">
          <h2
            className={
              compact ? 'm-0 text-[15px] font-bold' : 'm-0 text-[22px] font-bold md:text-[26px]'
            }
            style={{ fontFamily: 'var(--font-display)' }}
          >
            {title}
          </h2>
          {!compact && bestRangeText && (
            <span className="text-[15px] font-medium text-ink">Best: {bestRangeText}</span>
          )}
        </div>
      )}

      {!compact && (
        <div className="mb-1 text-[13px] font-bold text-ink" aria-hidden="true">
          now
        </div>
      )}

      <div className="overflow-hidden">
        <div
          role="group"
          aria-label={`${title || 'Air quality'} hourly air quality blocks`}
          className={`grid gap-[2px] ${compact ? 'grid-cols-24' : 'grid-cols-6 sm:grid-cols-12 md:grid-cols-24'}`}
        >
          {slice.map((h, idx) => {
            const aqi = h.aqi ?? pm25ToApproxAqi(h.pm25);
            const cat = categories[idx];
            const { bg } = aqiFieldTokens(cat);
            const t = new Date(h.ts).getTime();
            const inBest =
              !Number.isNaN(bestStartMs) &&
              !Number.isNaN(bestEndMs) &&
              t >= bestStartMs &&
              t < bestEndMs;
            const inWorst =
              !Number.isNaN(worstStartMs) &&
              !Number.isNaN(worstEndMs) &&
              t >= worstStartMs &&
              t < worstEndMs;
            const isNow = idx === 0 || Math.abs(t - nowMs) < 30 * 60 * 1000;
            const pinLabel = pins?.[idx] ?? h.label;

            return (
              <button
                key={h.ts}
                type="button"
                className="ribbon-block relative cursor-pointer appearance-none rounded-0 p-0"
                onClick={() => setSelectedHour(pinLabel ? { ...h, label: pinLabel } : h)}
                aria-label={`${formatTimeIST(h.ts)}: ${cat}, AQI ${aqi}, PM2.5 ${Math.round(h.pm25)} micrograms per cubic meter${pinLabel ? `, Action: ${pinLabel}` : ''}`}
                style={{
                  height: compact ? '28px' : '44px',
                  minHeight: compact ? '28px' : '44px',
                  backgroundColor: bg,
                  border: inBest ? '3px solid var(--ink)' : '0px solid transparent',
                  borderTop: isNow
                    ? '4px solid var(--ink)'
                    : inBest
                      ? '3px solid var(--ink)'
                      : 'none',
                }}
              >
                {pinLabel && !compact && (
                  <span
                    aria-hidden="true"
                    className="pointer-events-none absolute bottom-1 left-1/2 h-2 w-2 -translate-x-1/2 bg-ink"
                  />
                )}
                {inWorst && (
                  <svg
                    className="pointer-events-none absolute inset-0 h-full w-full"
                    viewBox="0 0 24 56"
                    preserveAspectRatio="none"
                    aria-hidden="true"
                  >
                    <line
                      x1="0"
                      y1="28"
                      x2="24"
                      y2="0"
                      stroke="var(--ink)"
                      strokeOpacity="0.45"
                      strokeWidth="1.5"
                    />
                    <line
                      x1="0"
                      y1="56"
                      x2="24"
                      y2="28"
                      stroke="var(--ink)"
                      strokeOpacity="0.45"
                      strokeWidth="1.5"
                    />
                  </svg>
                )}
              </button>
            );
          })}
        </div>

        {!compact && (
          <div
            className="mt-1 grid gap-[2px] text-[13px] text-ink-2"
            style={{ gridTemplateColumns: `repeat(${slice.length}, minmax(24px, 1fr))` }}
          >
            {slice.map((h, idx) => (
              <span key={h.ts} className="whitespace-nowrap">
                {idx % 3 === 0 ? formatHourIST(h.ts) : ''}
              </span>
            ))}
          </div>
        )}
      </div>

      {!compact && worstRangeText && (
        <div className="mt-1 text-[13px] text-ink-2">Worst (hatched): {worstRangeText}</div>
      )}

      {!compact && allSameCategory && bestRangeText && (
        <p className="mt-2 mb-0 text-[16px] text-ink">
          Air stays {categories[0]} all day. The least bad hours are {bestRangeText}.
        </p>
      )}

      <p className="sr-only">
        {title}. {bestRangeText ? `Best: ${bestRangeText}.` : ''}{' '}
        {worstRangeText ? `Worst: ${worstRangeText}.` : ''} Tap or focus any hour block for details.
      </p>

      <Sheet
        open={selectedHour !== null}
        title={selectedHour ? formatTimeIST(selectedHour.ts) : ''}
        onClose={() => setSelectedHour(null)}
      >
        {selectedHour && (
          <div className="grid gap-3">
            <div className="flex items-center gap-2 font-bold">
              <AqiMarker category={selectedCategory} size={22} />
              <span>
                {selectedCategory} (AQI <span className="tabular-nums">{selectedAqi}</span>)
              </span>
            </div>
            <div>
              Fine particles (PM2.5):{' '}
              <strong className="tabular-nums">{Math.round(selectedHour.pm25)} µg/m³</strong>
            </div>
            <p className="m-0 text-[15px] text-ink-2">
              {selectedAqi <= 100
                ? 'Lower exposure than other hours today.'
                : selectedAqi <= 200
                  ? 'Moderate or poor air; keep outdoor trips brief if sensitive.'
                  : 'High exposure hour; use the least bad time today if you must go out.'}
            </p>
            {selectedHour.label && <div>Action: {selectedHour.label}</div>}
          </div>
        )}
      </Sheet>
    </section>
  );
});
