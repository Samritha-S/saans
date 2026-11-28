import { useEffect, useState } from 'react';
import { fetchWeeklySummary, type ApiDailyImpact, type ApiWeeklySummary } from '../api/client';

interface ImpactScreenProps {
  impact: ApiDailyImpact | null;
  loading: boolean;
  city?: string;
}

export function ImpactScreen({ impact, loading, city = 'Delhi' }: ImpactScreenProps) {
  const [showAssumptions, setShowAssumptions] = useState(false);
  const [weekly, setWeekly] = useState<ApiWeeklySummary | null>(null);
  const [copied, setCopied] = useState(false);

  useEffect(() => {
    let cancelled = false;
    async function loadWeekly() {
      try {
        const res = await fetchWeeklySummary(city);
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
  }, [city]);

  if (loading && !impact) {
    return (
      <section className="card" aria-busy="true">
        <p>Calculating impact…</p>
      </section>
    );
  }

  if (!impact) {
    return (
      <section className="card">
        <h2>Daily Impact</h2>
        <p>Impact calculation unavailable right now.</p>
      </section>
    );
  }

  const baseVal = impact.exposure_baseline.value ?? 0;
  const planVal = impact.exposure_plan.value ?? 0;
  const avoided = Math.max(0, Math.round(baseVal - planVal));
  const whoHours = Number(impact.hours_above_limit_avoided.metadata.who_hours_avoided ?? 0);
  const indiaHours = Number(impact.hours_above_limit_avoided.metadata.india_hours_avoided ?? 0);

  return (
    <section className="card" aria-labelledby="impact-screen-heading">
      <h2 id="impact-screen-heading" style={{ marginTop: 0 }}>
        Your Daily Exposure &amp; Impact
      </h2>

      <div className="grid-pollutants" style={{ marginBottom: '1rem' }}>
        <div className="pollutant-tile">
          <div style={{ fontSize: '0.82em', color: 'var(--text-muted)' }}>Without plan</div>
          <div style={{ fontSize: '1.25rem', fontWeight: 800 }}>
            {baseVal} {impact.exposure_baseline.unit}
          </div>
        </div>
        <div className="pollutant-tile">
          <div style={{ fontSize: '0.82em', color: 'var(--text-muted)' }}>With plan</div>
          <div style={{ fontSize: '1.25rem', fontWeight: 800, color: 'var(--brand-primary)' }}>
            {planVal} {impact.exposure_plan.unit}
          </div>
        </div>
        <div className="pollutant-tile">
          <div style={{ fontSize: '0.82em', color: 'var(--text-muted)' }}>Exposure avoided</div>
          <div style={{ fontSize: '1.25rem', fontWeight: 800 }}>
            {avoided} {impact.exposure_plan.unit}
          </div>
        </div>
      </div>

      <p>
        <strong>Cigarette equivalent (illustrative, not a clinical measure):</strong>{' '}
        {impact.cigarette_equivalent.value ?? '—'} {impact.cigarette_equivalent.unit} (confidence:{' '}
        {impact.cigarette_equivalent.confidence}
        {impact.cigarette_equivalent.confidence === 'low' ? ', rough estimate' : ''})
      </p>

      <ul>
        <li>
          <strong>{whoHours}</strong> hours above the WHO 24-hour guideline level avoided
        </li>
        <li>
          <strong>{indiaHours}</strong> hours above the Indian 24-hour standard avoided
        </li>
      </ul>

      <p style={{ fontSize: '0.9em', color: 'var(--text-muted)' }}>
        Cooking fuel switch estimates are currently hidden (insufficient verified data).
      </p>

      <button
        type="button"
        className="btn"
        aria-expanded={showAssumptions}
        onClick={() => setShowAssumptions((v) => !v)}
      >
        {showAssumptions ? 'Hide assumptions panel' : 'Show assumptions panel'}
      </button>

      {showAssumptions && (
        <aside
          aria-label="Impact assumptions panel"
          style={{
            marginTop: '0.75rem',
            padding: '0.75rem',
            background: 'var(--bg-subtle)',
            borderRadius: '8px',
            border: '1px solid var(--border-subtle)',
            fontSize: '0.88em',
          }}
        >
          <div>
            <strong>Constants version:</strong> {impact.exposure_plan.constants_version}
          </div>
          <div>
            <strong>Exposure confidence:</strong> {impact.exposure_plan.confidence}
            {impact.exposure_plan.confidence === 'low' ? ' (rough estimate)' : ''}
          </div>
          <ul style={{ margin: '0.5rem 0 0 1rem', padding: 0 }}>
            {[
              ...impact.exposure_plan.assumptions,
              ...impact.cigarette_equivalent.assumptions,
              ...impact.hours_above_limit_avoided.assumptions,
            ].map((item, idx) => (
              <li key={idx}>{item}</li>
            ))}
          </ul>
        </aside>
      )}

      {weekly && (
        <section
          aria-labelledby="weekly-share-heading"
          style={{
            marginTop: '1.25rem',
            padding: '1rem',
            borderRadius: '10px',
            border: '2px solid var(--brand-primary)',
            background: 'var(--bg-subtle)',
          }}
        >
          <h3 id="weekly-share-heading" style={{ marginTop: 0 }}>
            Shareable Weekly Summary ({weekly.city})
          </h3>
          <p style={{ margin: '0.25rem 0' }}>{weekly.share_text}</p>
          {(weekly.uses_default_hours || weekly.weekly_score.confidence === 'low') && (
            <p style={{ margin: '0.25rem 0', fontSize: '0.88em', fontWeight: 600 }}>
              {weekly.routine_note ?? 'Estimate based on a default routine, not your actual day.'}
            </p>
          )}
          <p
            style={{ margin: '0.25rem 0 0.75rem', fontSize: '0.85em', color: 'var(--text-muted)' }}
          >
            No personal health or location coordinates are included.
          </p>
          <div style={{ display: 'flex', gap: '0.5rem', flexWrap: 'wrap' }}>
            <button
              type="button"
              className="btn btn-primary"
              onClick={() => {
                if (navigator.clipboard?.writeText) {
                  void navigator.clipboard.writeText(weekly.share_text).catch(() => undefined);
                }
                setCopied(true);
              }}
            >
              {copied ? 'Copied share text' : 'Copy share text'}
            </button>
            <button
              type="button"
              className="btn"
              onClick={() => {
                const svg = `<svg xmlns="http://www.w3.org/2000/svg" width="600" height="220"><rect width="600" height="220" rx="16" fill="#faf8f4" stroke="#0f766e" stroke-width="4"/><text x="28" y="48" font-family="sans-serif" font-size="22" font-weight="700" fill="#0f766e">AirWise Weekly Summary</text><text x="28" y="92" font-family="sans-serif" font-size="16" fill="#0f172a">City: ${weekly.city} | Actions: ${weekly.actions_completed}/${weekly.actions_total}</text><text x="28" y="130" font-family="sans-serif" font-size="16" fill="#0f172a">Weekly Score: ${Math.round(weekly.weekly_score.value ?? 0)}/100 (rough estimate)</text><text x="28" y="176" font-family="sans-serif" font-size="13" fill="#475569">Informational summary only. No personal health data included.</text></svg>`;
                const blob = new Blob([svg], { type: 'image/svg+xml' });
                const url = URL.createObjectURL(blob);
                const link = document.createElement('a');
                link.href = url;
                link.download = `airwise-weekly-${weekly.city.toLowerCase()}.svg`;
                link.click();
                URL.revokeObjectURL(url);
              }}
            >
              Download share card (SVG)
            </button>
          </div>
        </section>
      )}
    </section>
  );
}
