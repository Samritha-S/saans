import { useState, type FormEvent } from 'react';
import { fetchPurifierSuitability, type ApiCalcResult } from '../api/client';
import type { BudgetBand } from '../types/airwise';
import { Expander } from './ui/Expander';

const MANUAL_INDOOR_KEY = 'airwise_manual_indoor_pm25';

interface ManualReading {
  pm25: number;
  recordedAt: string;
}

interface IndoorScreenProps {
  hasPurifier: boolean;
  budgetBand: BudgetBand;
  outdoorPm25?: number | null;
}

interface IndoorTip {
  id: string;
  title: string;
  costLabel: string;
  why: string;
}

function loadManualReading(): ManualReading | null {
  try {
    const raw = localStorage.getItem(MANUAL_INDOOR_KEY);
    return raw ? (JSON.parse(raw) as ManualReading) : null;
  } catch {
    return null;
  }
}

export function IndoorScreen({ hasPurifier, budgetBand, outdoorPm25 = null }: IndoorScreenProps) {
  const [cadr, setCadr] = useState('250');
  const [roomVolume, setRoomVolume] = useState('45');
  const [purifierResult, setPurifierResult] = useState<ApiCalcResult | null>(null);
  const [checking, setChecking] = useState(false);

  const [manualPm25, setManualPm25] = useState('');
  const [savedReading, setSavedReading] = useState<ManualReading | null>(() => loadManualReading());

  const homeSummary = `${
    hasPurifier ? 'HEPA purifier at home' : 'No air purifier at home'
  } · ${budgetBand === 'free' ? 'no-cost options' : `${budgetBand} budget`}`;

  const tips: IndoorTip[] = [
    {
      id: 'vent-window',
      title: 'Open windows only during the cleanest 2-hour afternoon window',
      costLabel: 'Free · low effort',
      why: 'Afternoon mixing usually brings the lowest outdoor PM2.5 of the day, so brief cross-ventilation clears indoor staleness without pulling in peak morning or evening smog.',
    },
    {
      id: 'wet-mop',
      title: 'Wet-mop floors instead of dry sweeping, and avoid incense or mosquito coils',
      costLabel: 'Free · low effort',
      why: 'Dry sweeping lifts settled dust back into breathing height, and burning incense or coils adds fine particles directly indoors.',
    },
    {
      id: 'seal-gaps',
      title: 'Seal visible door and window gaps with damp towels during peak smog hours',
      costLabel: 'Free · medium effort',
      why: 'Outdoor fine particles drift indoors through small gaps around doors and window frames when outdoor AQI is high.',
    },
    ...(hasPurifier || budgetBand === 'medium'
      ? [
          {
            id: 'hepa-run',
            title:
              'Run a sized HEPA purifier in the bedroom with doors closed and 30 cm intake clearance',
            costLabel: hasPurifier ? 'Already owned · low effort' : 'Medium budget',
            why: 'Keeping doors closed lets the purifier clean one room effectively instead of trying to filter the whole home at once.',
          },
        ]
      : []),
  ];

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
        label: meets
          ? 'Meets the standard room-size rating for this room'
          : 'Below the standard room-size rating for this room',
        confidence: 'low',
        inputs: { cadr: cadrNum, room_volume_m3: volNum },
        assumptions: [
          'AHAM room-size rating basis is 4.8 ACH (manufacturer rating, not a health claim).',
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

  const meetsRating =
    purifierResult?.metadata?.meets_aham_basis === true ||
    (purifierResult?.value != null && purifierResult.value >= 4.8);

  return (
    <div className="grid gap-6 py-2">
      <section aria-labelledby="your-home-heading">
        <h1
          id="your-home-heading"
          className="mt-0 mb-1 text-[22px] font-bold md:text-[26px]"
          style={{ fontFamily: 'var(--font-display)' }}
        >
          Your home
        </h1>
        <p className="m-0 text-[15px] text-ink-2">{homeSummary}</p>
      </section>

      <section aria-labelledby="purifier-checker-heading" className="border-t border-rule pt-5">
        <h2
          id="purifier-checker-heading"
          className="mt-0 mb-1 text-[20px] font-bold"
          style={{ fontFamily: 'var(--font-display)' }}
        >
          Purifier size check
        </h2>
        <p className="mt-0 mb-3 text-[15px] text-ink-2">
          Compares room size and Smoke CADR against the standard AHAM room-size rating (not a health
          claim).
        </p>
        <form
          onSubmit={(e) => void handleCheckPurifier(e)}
          className="flex flex-wrap items-end gap-4"
        >
          <label className="grid gap-1">
            <span className="text-[15px] font-medium">Room size (m³)</span>
            <input
              type="number"
              min="1"
              step="1"
              value={roomVolume}
              onChange={(e) => setRoomVolume(e.target.value)}
              className="min-h-12 w-36 border border-rule bg-paper px-3 text-ink"
            />
          </label>
          <label className="grid gap-1">
            <span className="text-[15px] font-medium">Smoke CADR (m³/h)</span>
            <input
              type="number"
              min="0"
              step="1"
              value={cadr}
              onChange={(e) => setCadr(e.target.value)}
              className="min-h-12 w-36 border border-rule bg-paper px-3 text-ink"
            />
          </label>
          <button
            type="submit"
            disabled={checking}
            className="min-h-12 cursor-pointer border-0 bg-teal px-5 text-[15px] font-bold text-teal-text"
          >
            {checking ? 'Checking…' : 'Check purifier size'}
          </button>
        </form>

        {purifierResult && (
          <div role="status" className="mt-4 border-t border-rule pt-3">
            <p className="m-0 font-bold text-ink">
              {meetsRating
                ? 'Meets the standard room-size rating for this room'
                : 'Below the standard room-size rating for this room'}
            </p>
            {purifierResult.assumptions.length > 0 && (
              <div className="mt-2">
                <Expander label="Basis and assumptions">
                  <p className="m-0 text-[15px] text-ink-2">
                    {purifierResult.value?.toFixed(2)} {purifierResult.unit} ·{' '}
                    {purifierResult.assumptions.join(' ')}
                  </p>
                </Expander>
              </div>
            )}
          </div>
        )}
      </section>

      <section aria-labelledby="manual-indoor-heading" className="border-t border-rule pt-5">
        <h2
          id="manual-indoor-heading"
          className="mt-0 mb-1 text-[20px] font-bold"
          style={{ fontFamily: 'var(--font-display)' }}
        >
          Manual indoor reading
        </h2>
        <p className="mt-0 mb-3 text-[15px] text-ink-2">
          Stays only on this device. Compare your indoor monitor with outdoor air.
        </p>
        <form onSubmit={handleSaveReading} className="flex flex-wrap items-end gap-4">
          <label className="grid gap-1">
            <span className="text-[15px] font-medium">Indoor PM2.5 (µg/m³)</span>
            <input
              type="number"
              min="0"
              step="0.1"
              value={manualPm25}
              onChange={(e) => setManualPm25(e.target.value)}
              placeholder="e.g. 42"
              className="min-h-12 w-36 border border-rule bg-paper px-3 text-ink"
            />
          </label>
          <button
            type="submit"
            disabled={!manualPm25.trim()}
            className="min-h-12 cursor-pointer border-0 bg-teal px-5 text-[15px] font-bold text-teal-text disabled:opacity-50"
          >
            Save reading
          </button>
        </form>
        {savedReading && (
          <p role="status" className="mt-3 mb-0 text-[16px] font-medium text-ink">
            <span className="tabular-nums">Indoor {savedReading.pm25} µg/m³</span>
            {outdoorPm25 != null && (
              <span className="tabular-nums"> · Outdoor {outdoorPm25} µg/m³</span>
            )}
          </p>
        )}
      </section>

      <section aria-labelledby="indoor-tips-heading" className="border-t border-rule pt-5">
        <h2
          id="indoor-tips-heading"
          className="mt-0 mb-3 text-[20px] font-bold"
          style={{ fontFamily: 'var(--font-display)' }}
        >
          Indoor tips
        </h2>
        <ul className="m-0 list-none divide-y divide-rule border-t border-b border-rule p-0">
          {tips.map((tip) => (
            <li key={tip.id} className="py-3">
              <div className="font-bold text-ink">{tip.title}</div>
              <div className="mt-0.5 text-[13px] text-ink-2">{tip.costLabel}</div>
              <div className="mt-1">
                <Expander label="Why">
                  <p className="m-0 text-[15px] text-ink-2">{tip.why}</p>
                </Expander>
              </div>
            </li>
          ))}
        </ul>
      </section>
    </div>
  );
}
