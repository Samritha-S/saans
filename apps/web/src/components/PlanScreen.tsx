import type { ApiDailyPlan, ApiPlanAction } from '../api/client';
import type { ForecastData } from '../types/airwise';
import { cleanCopy } from '../utils/copy';
import { formatTimeIST, formatWindowRangeIST } from '../utils/ist';
import { AirDayRibbon } from './ui/AirDayRibbon';
import { ConfidenceText } from './ui/ConfidenceText';
import { Expander } from './ui/Expander';

interface PlanScreenProps {
  plan: ApiDailyPlan | null;
  forecast?: ForecastData | null;
  loading: boolean;
  offlineFallback: boolean;
  bestWindowText?: string | null;
  simpleMode?: boolean;
  onActionStatus: (actionId: string, status: 'done' | 'skipped' | 'pending') => void;
}

function formatSlotIST(slot: string): string {
  const m = /^(\d{1,2}):(\d{2})/.exec(slot.trim());
  if (!m) return slot;
  const h = Number(m[1]);
  const min = Number(m[2]);
  const suffix = h >= 12 ? 'PM' : 'AM';
  const h12 = h % 12 === 0 ? 12 : h % 12;
  return `${h12}:${String(min).padStart(2, '0')} ${suffix}`;
}

function reasonForAction(action: ApiPlanAction): string {
  const lower = action.title.toLowerCase();
  if (action.category === 'ventilation' && (lower.includes('close') || lower.includes('shut'))) {
    return 'Keeping windows closed blocks outdoor smog from drifting indoors.';
  }
  switch (action.category) {
    case 'ventilation':
      return 'Opening windows now lets in the cleanest air of the day.';
    case 'commute':
      return 'Shifting or masking outdoor trips cuts peak particle inhalation.';
    case 'mask':
      return 'A snug N95 or FFP2 mask filters fine particles outdoors.';
    case 'purifier':
      return 'Running a sized HEPA purifier lowers indoor particle levels.';
    case 'exercise':
      return 'Moving heavy exercise indoors avoids deep breathing in peak smog.';
    default:
      return 'Taking this step reduces your household exposure today.';
  }
}

export function PlanScreen({
  plan,
  forecast,
  loading,
  offlineFallback,
  bestWindowText,
  simpleMode = false,
  onActionStatus,
}: PlanScreenProps) {
  if (loading && !plan) {
    return (
      <section aria-busy="true" className="py-4">
        <p>Loading today&apos;s plan…</p>
      </section>
    );
  }

  if (!plan) {
    return (
      <section className="py-4">
        <h1
          className="mt-0 mb-2 text-[22px] font-bold md:text-[26px]"
          style={{ fontFamily: 'var(--font-display)' }}
        >
          Today&apos;s Plan
        </h1>
        <p className="text-ink-2">Nothing scheduled. The air is good for normal routines.</p>
      </section>
    );
  }

  const resolvedBestWindow =
    bestWindowText ??
    (forecast?.best_window
      ? formatWindowRangeIST(forecast.best_window.start, forecast.best_window.end)
      : null);

  const ribbonHours =
    forecast?.hours.slice(0, 24).map((h) => ({
      ts: h.forecast_for,
      pm25: h.pm25_forecast,
    })) ?? [];

  const pins: Record<number, string> = {};
  if (ribbonHours.length > 0) {
    const slotToIdx = (slot: string, fallbackIdx: number): number => {
      const s = slot.toLowerCase();
      if (s.includes('morning') || s.includes('07:30')) return Math.min(ribbonHours.length - 1, 8);
      if (s.includes('commute')) return Math.min(ribbonHours.length - 1, 9);
      if (s.includes('daytime')) return Math.min(ribbonHours.length - 1, 12);
      if (s.includes('cooking')) return Math.min(ribbonHours.length - 1, 13);
      if (s.includes('peak')) return Math.min(ribbonHours.length - 1, 18);
      if (s.includes('evening')) return Math.min(ribbonHours.length - 1, 19);
      return Math.min(ribbonHours.length - 1, fallbackIdx);
    };
    plan.actions.slice(0, 8).forEach((action, idx) => {
      let targetIdx = slotToIdx(action.time_slot, (idx + 1) * 2);
      while (pins[targetIdx] && targetIdx < ribbonHours.length - 1) {
        targetIdx += 1;
      }
      pins[targetIdx] = cleanCopy(action.title);
    });
  }

  const seenNumbers = new Set<string>();

  return (
    <section aria-labelledby="plan-heading" className="py-2">
      <h1
        id="plan-heading"
        className="mt-0 mb-1 text-[22px] font-bold md:text-[26px]"
        style={{ fontFamily: 'var(--font-display)' }}
      >
        Today&apos;s Plan — {plan.city}
      </h1>
      <p className="mt-0 mb-4 text-[15px] text-ink-2">
        AQI <span className="tabular-nums">{plan.aqi}</span>
        {resolvedBestWindow ? ` · Best window: ${resolvedBestWindow}` : ''}
      </p>

      {offlineFallback && (
        <p className="mt-0 mb-3 text-[15px] text-ink-2">Showing cached plan while offline.</p>
      )}

      {ribbonHours.length > 0 && (
        <AirDayRibbon
          hours={ribbonHours}
          bestStartTs={forecast?.best_window?.start}
          bestEndTs={forecast?.best_window?.end}
          worstStartTs={forecast?.worst_window?.start}
          worstEndTs={forecast?.worst_window?.end}
          pins={pins}
          title="Actions on today's air"
        />
      )}

      {plan.actions.length === 0 ? (
        <p className="mt-6 border-t border-rule pt-4 text-ink-2">
          Nothing scheduled. The air is good for normal routines.
        </p>
      ) : (
        <ol className="m-0 mt-6 list-none p-0">
          {(simpleMode
            ? plan.actions.filter((a) => a.status !== 'done').slice(0, 1)
            : plan.actions.slice(0, 8)
          ).map((action: ApiPlanAction, idx: number) => {
            const displayTime =
              idx === 0 && forecast?.best_window
                ? formatTimeIST(forecast.best_window.start)
                : idx === 0 && resolvedBestWindow
                  ? resolvedBestWindow.split(' to ')[0]
                  : formatSlotIST(action.time_slot);

            if (action.status === 'done') {
              return (
                <li
                  key={action.id}
                  className="flex items-center justify-between gap-3 border-t border-rule py-3 text-ink-2"
                >
                  <span className="text-[15px]">
                    <span className="tabular-nums font-medium">{displayTime}</span> —{' '}
                    {cleanCopy(action.title)} (Done)
                  </span>
                  <button
                    type="button"
                    onClick={() => onActionStatus(action.id, 'pending')}
                    className="min-h-12 cursor-pointer border-0 bg-transparent p-0 text-[15px] text-teal underline"
                  >
                    Undo
                  </button>
                </li>
              );
            }

            const numKey =
              action.why_value !== null ? `${action.why_value}:${action.why_unit ?? ''}` : null;
            const showNumber = numKey !== null && !seenNumbers.has(numKey);
            if (numKey !== null) seenNumbers.add(numKey);

            return (
              <li key={action.id} className="border-t border-rule py-4">
                <div className="flex flex-col gap-2 md:flex-row md:items-baseline md:justify-between">
                  <div className="flex flex-col gap-1 md:flex-row md:gap-4">
                    <span className="tabular-nums shrink-0 text-[15px] font-bold text-ink">
                      {displayTime}
                    </span>
                    <div>
                      <div className="text-[18px] font-bold text-ink">
                        {cleanCopy(action.title)}
                      </div>
                      <p className="mt-1 mb-0 text-[16px] text-ink-2">{reasonForAction(action)}</p>
                    </div>
                  </div>

                  <div className="flex shrink-0 items-center gap-4">
                    <button
                      type="button"
                      onClick={() => onActionStatus(action.id, 'done')}
                      className="min-h-12 cursor-pointer border-0 bg-transparent p-0 text-[15px] font-medium text-teal underline"
                    >
                      Done
                    </button>
                    <button
                      type="button"
                      onClick={() =>
                        onActionStatus(
                          action.id,
                          action.status === 'skipped' ? 'pending' : 'skipped',
                        )
                      }
                      className="min-h-12 cursor-pointer border-0 bg-transparent p-0 text-[15px] font-medium text-ink-2 underline"
                    >
                      {action.status === 'skipped' ? 'Unskip' : 'Skip'}
                    </button>
                  </div>
                </div>

                {(showNumber || action.why_assumptions.length > 0) && (
                  <div className="mt-2">
                    <Expander label="Why this matters">
                      <div className="grid gap-2 text-[15px]">
                        {showNumber && (
                          <div>
                            {cleanCopy(action.why_label ?? 'Estimated impact')}:{' '}
                            <strong className="tabular-nums">
                              {action.why_value} {cleanCopy(action.why_unit ?? '')}
                            </strong>{' '}
                            (<ConfidenceText confidence={action.why_confidence ?? 'low'} />)
                          </div>
                        )}
                        {action.why_assumptions.length > 0 && (
                          <ul className="m-0 list-disc pl-5 text-ink-2">
                            {action.why_assumptions.map((a, i) => (
                              <li key={i}>{cleanCopy(a)}</li>
                            ))}
                          </ul>
                        )}
                      </div>
                    </Expander>
                  </div>
                )}
              </li>
            );
          })}
        </ol>
      )}
    </section>
  );
}
