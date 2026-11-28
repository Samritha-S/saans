import { useState } from 'react';
import type { ApiDailyImpact } from '../api/client';

interface ImpactScreenProps {
  impact: ApiDailyImpact | null;
  loading: boolean;
}

export function ImpactScreen({ impact, loading }: ImpactScreenProps) {
  const [showAssumptions, setShowAssumptions] = useState(false);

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
    </section>
  );
}
