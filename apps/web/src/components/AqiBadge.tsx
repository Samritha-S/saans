import type { NaqiCategory } from '@airwise/shared';

interface AqiBadgeProps {
  aqi: number;
  category: NaqiCategory;
  estimated?: boolean;
}

const CATEGORY_STYLE: Record<
  NaqiCategory,
  { color: string; bg: string; iconLabel: string; symbol: string }
> = {
  Good: { color: 'var(--aqi-good)', bg: 'var(--aqi-good-bg)', iconLabel: 'Leaf', symbol: '✓' },
  Satisfactory: {
    color: 'var(--aqi-satisfactory)',
    bg: 'var(--aqi-satisfactory-bg)',
    iconLabel: 'Clear',
    symbol: '○',
  },
  Moderate: {
    color: 'var(--aqi-moderate)',
    bg: 'var(--aqi-moderate-bg)',
    iconLabel: 'Haze',
    symbol: '◐',
  },
  Poor: {
    color: 'var(--aqi-poor)',
    bg: 'var(--aqi-poor-bg)',
    iconLabel: 'Warning',
    symbol: '▲',
  },
  'Very Poor': {
    color: 'var(--aqi-very-poor)',
    bg: 'var(--aqi-very-poor-bg)',
    iconLabel: 'Alert',
    symbol: '◆',
  },
  Severe: {
    color: 'var(--aqi-severe)',
    bg: 'var(--aqi-severe-bg)',
    iconLabel: 'Severe Alert',
    symbol: '■',
  },
};

export function AqiBadge({ aqi, category, estimated = false }: AqiBadgeProps) {
  const cfg = CATEGORY_STYLE[category];
  return (
    <div
      role="status"
      aria-live="polite"
      aria-label={`${estimated ? 'Estimated ' : ''}AQI ${aqi}, ${category}`}
      style={{
        display: 'inline-flex',
        alignItems: 'center',
        gap: '0.75rem',
        padding: '0.75rem 1.1rem',
        borderRadius: '12px',
        backgroundColor: cfg.bg,
        border: `2px solid ${cfg.color}`,
        color: '#0f172a',
      }}
    >
      <span
        aria-hidden="true"
        style={{
          fontSize: '1.5rem',
          fontWeight: 800,
          color: cfg.color,
          lineHeight: 1,
        }}
      >
        {cfg.symbol}
      </span>
      <div>
        {estimated && (
          <div style={{ fontSize: '0.75rem', fontWeight: 700, textTransform: 'uppercase' }}>
            Estimated AQI
          </div>
        )}
        <div style={{ fontSize: '2rem', fontWeight: 800, lineHeight: 1.1 }}>{aqi}</div>
        <div style={{ fontWeight: 700, color: cfg.color }}>
          {category} ({cfg.iconLabel})
        </div>
      </div>
    </div>
  );
}
