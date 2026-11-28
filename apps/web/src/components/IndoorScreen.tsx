import { useState, type FormEvent } from 'react';
import { fetchPurifierSuitability, type ApiCalcResult } from '../api/client';
import type { BudgetBand } from '../types/airwise';

const MANUAL_INDOOR_KEY = 'airwise_manual_indoor_pm25';

interface ManualReading {
  pm25: number;
  recordedAt: string;
}

interface IndoorScreenProps {
  hasPurifier: boolean;
  budgetBand: BudgetBand;
}

function loadManualReading(): ManualReading | null {
  try {
    const raw = localStorage.getItem(MANUAL_INDOOR_KEY);
    return raw ? (JSON.parse(raw) as ManualReading) : null;
  } catch {
    return null;
  }
}

export function IndoorScreen({ hasPurifier, budgetBand }: IndoorScreenProps) {
  const [cadr, setCadr] = useState('250');
  const [roomVolume, setRoomVolume] = useState('45');
  const [purifierResult, setPurifierResult] = useState<ApiCalcResult | null>(null);
  const [checking, setChecking] = useState(false);

  const [manualPm25, setManualPm25] = useState('');
  const [savedReading, setSavedReading] = useState<ManualReading | null>(() => loadManualReading());

  const equipmentTips: string[] = hasPurifier
    ? [
        'Run your HEPA purifier in the bedroom with doors and windows closed during peak smog hours.',
        'Check pre-filters monthly and keep at least 30 cm clearance around the air intake.',
      ]
    : [
        'Keep windows and exterior doors closed during morning and late-evening peak pollution.',
        'Seal noticeable door gaps with damp towels or weather-stripping and wet-mop floors instead of dry sweeping.',
      ];

  const budgetTips: Record<BudgetBand, string[]> = {
    free: [
      'Zero-cost focus: time brief afternoon ventilation for the cleanest 2-hour window, seal door gaps with damp towels, and avoid incense or mosquito coils.',
    ],
    low: [
      'Low-cost focus: time brief afternoon ventilation for the cleanest 2-hour window and avoid incense or mosquito coils.',
    ],
    medium: [
      'Medium-budget focus: consider a single-room HEPA purifier sized to your bedroom Smoke CADR and spare N95/FFP2 masks.',
    ],
  };

  async function handleCheckPurifier(e: FormEvent) {
    e.preventDefault();
    const cadrNum = Number(cadr);
    const volNum = Number(roomVolume);
    if (!Number.isFinite(cadrNum) || cadrNum < 0 || !Number.isFinite(volNum) || volNum <= 0) {
      return;
    }
    setChecking(true);
    try {
      const res = await fetchPurifierSuitability(cadrNum, volNum);
      setPurifierResult(res);
    } catch {
      const ach = cadrNum / volNum;
      const meets = ach >= 4.8;
      setPurifierResult({
        value: Math.round(ach * 100) / 100,
        unit: 'ACH',
        label: meets ? 'meets AHAM room-size rating basis' : 'below AHAM room-size rating basis',
        confidence: 'low',
        inputs: { cadr: cadrNum, room_volume_m3: volNum },
        assumptions: [
          'AHAM room-size rating basis is 4.8 ACH (manufacturer rating, not a health threshold).',
        ],
        constants_version: 'local',
        calc_id: 'offline_purifier',
        metadata: { meets_aham_basis: meets },
      });
    } finally {
      setChecking(false);
    }
  }

  function handleSaveReading(e: FormEvent) {
    e.preventDefault();
    const parsed = Number(manualPm25);
    if (!Number.isFinite(parsed) || parsed < 0) return;
    const next: ManualReading = {
      pm25: Math.round(parsed * 10) / 10,
      recordedAt: new Date().toISOString(),
    };
    setSavedReading(next);
    setManualPm25('');
    try {
      localStorage.setItem(MANUAL_INDOOR_KEY, JSON.stringify(next));
    } catch {
      // Ignore storage quota errors
    }
  }

  return (
    <div style={{ display: 'grid', gap: '1rem' }}>
      <section aria-labelledby="indoor-tips-heading" className="card">
        <h2 id="indoor-tips-heading" style={{ marginTop: 0 }}>
          Indoor Air Tips ({hasPurifier ? 'With Purifier' : 'No Purifier'} · {budgetBand} budget)
        </h2>
        <ul style={{ margin: 0, paddingLeft: '1.25rem', display: 'grid', gap: '0.4rem' }}>
          {[...equipmentTips, ...budgetTips[budgetBand]].map((tip) => (
            <li key={tip}>{tip}</li>
          ))}
        </ul>
      </section>

      <section aria-labelledby="purifier-checker-heading" className="card">
        <h2 id="purifier-checker-heading" style={{ marginTop: 0 }}>
          Purifier Size Checker
        </h2>
        <p style={{ color: 'var(--text-muted)', marginTop: 0 }}>
          Compares purifier Smoke CADR and room volume against the AHAM room-size rating basis
          (manufacturer rating, not a health claim).
        </p>
        <form
          onSubmit={(e) => void handleCheckPurifier(e)}
          style={{ display: 'flex', flexWrap: 'wrap', gap: '0.75rem', alignItems: 'flex-end' }}
        >
          <label style={{ display: 'grid', gap: '0.25rem' }}>
            <span>Smoke CADR (m³/h)</span>
            <input
              type="number"
              min="0"
              step="1"
              value={cadr}
              onChange={(e) => setCadr(e.target.value)}
              style={{
                padding: '0.45rem 0.6rem',
                borderRadius: '0.4rem',
                border: '1px solid var(--border-subtle)',
              }}
            />
          </label>
          <label style={{ display: 'grid', gap: '0.25rem' }}>
            <span>Room volume (m³)</span>
            <input
              type="number"
              min="1"
              step="1"
              value={roomVolume}
              onChange={(e) => setRoomVolume(e.target.value)}
              style={{
                padding: '0.45rem 0.6rem',
                borderRadius: '0.4rem',
                border: '1px solid var(--border-subtle)',
              }}
            />
          </label>
          <button type="submit" className="btn btn-primary" disabled={checking}>
            {checking ? 'Checking…' : 'Check purifier size'}
          </button>
        </form>

        {purifierResult && (
          <div
            role="status"
            style={{
              marginTop: '0.75rem',
              padding: '0.75rem',
              borderRadius: '0.5rem',
              border: '1px solid var(--border-subtle)',
              backgroundColor: 'var(--bg-subtle)',
            }}
          >
            <strong>
              {purifierResult.value?.toFixed(2)} {purifierResult.unit}
            </strong>{' '}
            — {purifierResult.label}
            {purifierResult.assumptions.length > 0 && (
              <p style={{ margin: '0.35rem 0 0', fontSize: '0.85em', color: 'var(--text-muted)' }}>
                {purifierResult.assumptions.join(' ')}
              </p>
            )}
          </div>
        )}
      </section>

      <section aria-labelledby="manual-indoor-heading" className="card">
        <h2 id="manual-indoor-heading" style={{ marginTop: 0 }}>
          Manual Indoor PM2.5 Reading
        </h2>
        <p style={{ color: 'var(--text-muted)', marginTop: 0 }}>
          Enter a reading from your home monitor (stored only in this browser).
        </p>
        <form
          onSubmit={handleSaveReading}
          style={{ display: 'flex', flexWrap: 'wrap', gap: '0.75rem', alignItems: 'flex-end' }}
        >
          <label style={{ display: 'grid', gap: '0.25rem' }}>
            <span>Indoor PM2.5 (µg/m³)</span>
            <input
              type="number"
              min="0"
              step="0.1"
              value={manualPm25}
              onChange={(e) => setManualPm25(e.target.value)}
              placeholder="e.g. 42"
              style={{
                padding: '0.45rem 0.6rem',
                borderRadius: '0.4rem',
                border: '1px solid var(--border-subtle)',
              }}
            />
          </label>
          <button type="submit" className="btn btn-primary" disabled={!manualPm25.trim()}>
            Save reading
          </button>
        </form>
        {savedReading && (
          <p role="status" style={{ marginTop: '0.75rem', marginBottom: 0 }}>
            Latest saved indoor PM2.5: <strong>{savedReading.pm25} µg/m³</strong> (recorded{' '}
            {savedReading.recordedAt})
          </p>
        )}
      </section>
    </div>
  );
}
