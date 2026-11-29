import { memo } from 'react';
import type { ForecastHourPoint } from '../../types/airwise';
import { formatHourIST, formatTimeIST } from '../../utils/ist';

interface LineChartProps {
  points: ForecastHourPoint[];
  bestStartTs?: string | null;
  bestEndTs?: string | null;
}

export const LineChart = memo(function LineChart({
  points,
  bestStartTs,
  bestEndTs,
}: LineChartProps) {
  if (points.length === 0) return null;

  const w = 640;
  const h = 210;
  const padLeft = 64;
  const padRight = 16;
  const padTop = 18;
  const padBottom = 34;
  const plotW = w - padLeft - padRight;
  const plotH = h - padTop - padBottom;

  const maxPm = Math.max(260, ...points.map((p) => p.pm25_forecast)) * 1.1;
  const xFor = (i: number) => padLeft + (i / Math.max(1, points.length - 1)) * plotW;
  const yFor = (val: number) => padTop + plotH - (val / maxPm) * plotH;

  const pathD = points
    .map(
      (p, i) => `${i === 0 ? 'M' : 'L'} ${xFor(i).toFixed(1)} ${yFor(p.pm25_forecast).toFixed(1)}`,
    )
    .join(' ');

  let peakIdx = 0;
  for (let i = 1; i < points.length; i++) {
    if (points[i].pm25_forecast > points[peakIdx].pm25_forecast) peakIdx = i;
  }
  const peakPoint = points[peakIdx];

  const bands: Array<{ label: string; min: number; max: number; color: string }> = [
    { label: 'Good', min: 0, max: 30, color: 'var(--aqi-good)' },
    { label: 'Satis.', min: 30, max: 60, color: 'var(--aqi-satisfactory)' },
    { label: 'Mod.', min: 60, max: 90, color: 'var(--aqi-moderate)' },
    { label: 'Poor', min: 90, max: 120, color: 'var(--aqi-poor)' },
    { label: 'V.Poor', min: 120, max: 250, color: 'var(--aqi-very-poor)' },
    { label: 'Severe', min: 250, max: maxPm, color: 'var(--aqi-severe)' },
  ];

  const bestStartIdx = bestStartTs
    ? points.findIndex((p) => new Date(p.forecast_for).getTime() >= new Date(bestStartTs).getTime())
    : -1;
  const bestEndIdx = bestEndTs
    ? points.findIndex((p) => new Date(p.forecast_for).getTime() >= new Date(bestEndTs).getTime())
    : -1;

  const tickIndices = [
    0,
    Math.floor(points.length * 0.25),
    Math.floor(points.length * 0.5),
    Math.floor(points.length * 0.75),
    points.length - 1,
  ];

  return (
    <section aria-labelledby="forecast-chart-heading" className="mt-6 border-t border-rule pt-5">
      <h2
        id="forecast-chart-heading"
        className="mt-0 mb-1 text-[22px] font-bold md:text-[26px]"
        style={{ fontFamily: 'var(--font-display)' }}
      >
        Next 48 hours
      </h2>
      <p className="mt-0 mb-2 text-[15px] text-ink-2">Fine particles (PM2.5 in µg/m³), IST</p>

      <svg
        viewBox={`0 0 ${w} ${h}`}
        role="img"
        aria-label={`48-hour PM2.5 forecast chart peaking at ${Math.round(peakPoint.pm25_forecast)} µg/m³ around ${formatTimeIST(peakPoint.forecast_for)}`}
        className="block h-auto min-h-[160px] w-full"
      >
        {bands.map((b) => {
          const topVal = Math.min(b.max, maxPm);
          if (b.min >= maxPm) return null;
          const yTop = yFor(topVal);
          const yBot = yFor(b.min);
          return (
            <g key={b.label}>
              <rect
                x={padLeft}
                y={yTop}
                width={plotW}
                height={Math.max(0, yBot - yTop)}
                fill={b.color}
                fillOpacity={0.18}
              />
              <line
                x1={padLeft}
                x2={w - padRight}
                y1={yTop}
                y2={yTop}
                stroke="var(--ink)"
                strokeOpacity={0.2}
                strokeWidth={1}
              />
              {yBot - yTop > 12 && (
                <text x={4} y={(yTop + yBot) / 2 + 4} fontSize="11" fill="var(--ink-2)">
                  {b.label}
                </text>
              )}
            </g>
          );
        })}

        {bestStartIdx >= 0 && bestEndIdx > bestStartIdx && (
          <rect
            x={xFor(bestStartIdx)}
            y={padTop}
            width={xFor(bestEndIdx) - xFor(bestStartIdx)}
            height={plotH}
            fill="none"
            stroke="var(--ink)"
            strokeWidth={2}
            strokeDasharray="4 3"
          />
        )}

        {/* Now marker */}
        <line
          x1={xFor(0)}
          x2={xFor(0)}
          y1={padTop}
          y2={padTop + plotH}
          stroke="var(--ink)"
          strokeWidth={2}
        />
        <text x={xFor(0) + 4} y={padTop + 12} fontSize="11" fontWeight="700" fill="var(--ink)">
          Now
        </text>

        <path d={pathD} fill="none" stroke="var(--ink)" strokeWidth={2.5} />

        {/* Peak direct label */}
        <circle cx={xFor(peakIdx)} cy={yFor(peakPoint.pm25_forecast)} r={4} fill="var(--ink)" />
        <text
          x={Math.min(w - 95, Math.max(padLeft + 4, xFor(peakIdx) - 24))}
          y={Math.max(padTop + 12, yFor(peakPoint.pm25_forecast) - 8)}
          fontSize="11"
          fontWeight="700"
          fill="var(--ink)"
        >
          Peak: {Math.round(peakPoint.pm25_forecast)}
        </text>

        {/* X-axis IST labels */}
        {tickIndices.map((idx) => (
          <text
            key={idx}
            x={xFor(idx)}
            y={h - 8}
            fontSize="11"
            textAnchor={idx === 0 ? 'start' : idx === points.length - 1 ? 'end' : 'middle'}
            fill="var(--ink-2)"
          >
            {formatHourIST(points[idx].forecast_for)}
          </text>
        ))}
      </svg>

      <p className="mt-2 mb-0 text-[15px] text-ink-2">
        Peak expected around {formatTimeIST(peakPoint.forecast_for)} (
        {Math.round(peakPoint.pm25_forecast)} µg/m³).
      </p>
    </section>
  );
});
