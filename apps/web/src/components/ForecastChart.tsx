import type { ForecastHourPoint } from '../types/airwise';

interface ForecastChartProps {
  hours: ForecastHourPoint[];
}

export function ForecastChart({ hours }: ForecastChartProps) {
  if (hours.length === 0) {
    return null;
  }

  const width = 600;
  const height = 160;
  const pad = 20;
  const maxVal = Math.max(50, ...hours.map((h) => h.pm25_forecast));

  const points = hours
    .map((h, i) => {
      const x = pad + (i / Math.max(1, hours.length - 1)) * (width - pad * 2);
      const y = height - pad - (h.pm25_forecast / maxVal) * (height - pad * 2);
      return `${x.toFixed(1)},${y.toFixed(1)}`;
    })
    .join(' ');

  return (
    <figure style={{ margin: '0.75rem 0' }}>
      <svg
        viewBox={`0 0 ${width} ${height}`}
        width="100%"
        height="160"
        role="img"
        aria-label="48-hour PM2.5 forecast chart"
        style={{ background: 'var(--bg-subtle)', borderRadius: '8px' }}
      >
        <polyline
          fill="none"
          stroke="var(--brand-primary)"
          strokeWidth="3"
          strokeLinejoin="round"
          points={points}
        />
      </svg>
      <figcaption style={{ fontSize: '0.85em', color: 'var(--text-muted)' }}>
        Hourly modeled PM2.5 (µg/m³) over the next {hours.length} hours (peak {maxVal} µg/m³).
      </figcaption>
    </figure>
  );
}
