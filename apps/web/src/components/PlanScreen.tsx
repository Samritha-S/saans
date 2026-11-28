import { useState } from 'react';
import type { ApiDailyPlan, ApiPlanAction } from '../api/client';

interface PlanScreenProps {
  plan: ApiDailyPlan | null;
  loading: boolean;
  offlineFallback: boolean;
  onActionStatus: (actionId: string, status: 'done' | 'skipped' | 'pending') => void;
}

export function PlanScreen({ plan, loading, offlineFallback, onActionStatus }: PlanScreenProps) {
  const [openAssumptionsId, setOpenAssumptionsId] = useState<string | null>(null);

  if (loading && !plan) {
    return (
      <section className="card" aria-busy="true">
        <p>Loading today&apos;s plan…</p>
      </section>
    );
  }

  if (!plan) {
    return (
      <section className="card">
        <h2>Today&apos;s Plan</h2>
        <p>Plan unavailable right now. Please check back shortly.</p>
      </section>
    );
  }

  return (
    <section className="card" aria-labelledby="plan-heading">
      <div
        style={{
          display: 'flex',
          justifyContent: 'space-between',
          flexWrap: 'wrap',
          gap: '0.5rem',
        }}
      >
        <h2 id="plan-heading" style={{ margin: 0 }}>
          Today&apos;s Plan — {plan.city}
        </h2>
        <span style={{ fontSize: '0.85em', color: 'var(--text-muted)' }}>
          Rules v{plan.rules_version} · AQI {plan.aqi}
        </span>
      </div>

      {offlineFallback && (
        <p className="badge-warn" style={{ marginTop: '0.5rem' }}>
          Offline / cached plan shown (API unreachable).
        </p>
      )}

      <ol style={{ listStyle: 'none', padding: 0, margin: '1rem 0 0 0' }}>
        {plan.actions.map((action: ApiPlanAction) => {
          const isOpen = openAssumptionsId === action.id;
          return (
            <li
              key={action.id}
              style={{
                border: '1px solid var(--border-subtle)',
                borderRadius: '10px',
                padding: '0.85rem',
                marginBottom: '0.75rem',
                background: 'var(--bg-subtle)',
              }}
            >
              <div
                style={{
                  display: 'flex',
                  justifyContent: 'space-between',
                  alignItems: 'center',
                  gap: '0.5rem',
                  flexWrap: 'wrap',
                }}
              >
                <div>
                  <span
                    style={{ fontSize: '0.85em', fontWeight: 700, color: 'var(--brand-primary)' }}
                  >
                    {action.time_slot}
                  </span>
                  <div style={{ fontWeight: 700 }}>{action.title}</div>
                </div>
                <div style={{ display: 'flex', gap: '0.4rem' }}>
                  <button
                    type="button"
                    className={`btn ${action.status === 'done' ? 'btn-primary' : ''}`}
                    onClick={() =>
                      onActionStatus(action.id, action.status === 'done' ? 'pending' : 'done')
                    }
                  >
                    {action.status === 'done' ? 'Done ✓' : 'Done'}
                  </button>
                  <button
                    type="button"
                    className="btn"
                    onClick={() =>
                      onActionStatus(action.id, action.status === 'skipped' ? 'pending' : 'skipped')
                    }
                  >
                    {action.status === 'skipped' ? 'Skipped' : 'Skip'}
                  </button>
                </div>
              </div>

              {action.why_value !== null && (
                <div style={{ marginTop: '0.5rem', fontSize: '0.9em', color: 'var(--text-muted)' }}>
                  <strong>Why this matters:</strong> {action.why_label ?? 'Estimated impact'} —{' '}
                  <strong>
                    {action.why_value} {action.why_unit}
                  </strong>{' '}
                  (confidence: {action.why_confidence ?? 'low'}
                  {action.why_confidence === 'low' ? ', rough estimate' : ''}){' '}
                  <button
                    type="button"
                    className="btn"
                    style={{ padding: '0.15rem 0.5rem', fontSize: '0.85em', marginLeft: '0.35rem' }}
                    aria-expanded={isOpen}
                    onClick={() => setOpenAssumptionsId(isOpen ? null : action.id)}
                  >
                    {isOpen ? 'Hide assumptions' : 'Assumptions'}
                  </button>
                </div>
              )}

              {isOpen && (
                <aside
                  aria-label="Calculation assumptions"
                  style={{
                    marginTop: '0.5rem',
                    padding: '0.6rem 0.75rem',
                    background: 'var(--bg-surface)',
                    borderRadius: '8px',
                    border: '1px solid var(--border-subtle)',
                    fontSize: '0.85em',
                  }}
                >
                  <div>
                    <strong>Calc ID:</strong> {action.why_calc_id}
                  </div>
                  <ul style={{ margin: '0.35rem 0 0 1rem', padding: 0 }}>
                    {action.why_assumptions.map((a, idx) => (
                      <li key={idx}>{a}</li>
                    ))}
                  </ul>
                </aside>
              )}
            </li>
          );
        })}
      </ol>
    </section>
  );
}
