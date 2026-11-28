import { t } from '../i18n';
import type { CurrentAirData, DailyImpactSummary, ForecastData } from '../types/airwise';
import { AqiBadge } from './AqiBadge';
import { ForecastChart } from './ForecastChart';

interface DashboardProps {
  city: string;
  air: CurrentAirData;
  forecast: ForecastData;
  impact: DailyImpactSummary;
  loading: boolean;
  error: string | null;
  offlineCached: boolean;
  onCityChange: (city: string) => void;
}

function formatHour(iso: string): string {
  return iso.slice(11, 16) + ' UTC';
}

function formatAge(ageSeconds: number): string {
  const mins = Math.max(0, Math.round(ageSeconds / 60));
  if (mins < 60) return `${mins} min ago`;
  const hrs = Math.round(mins / 60);
  return `${hrs} hr ago`;
}

export function Dashboard({
  city,
  air,
  forecast,
  impact,
  loading,
  error,
  offlineCached,
  onCityChange,
}: DashboardProps) {
  const isModeled = air.is_modeled_fallback || air.source === 'open-meteo-modeled';

  return (
    <div>
      {offlineCached && (
        <div role="status" className="badge-warn" style={{ marginBottom: '0.75rem' }}>
          Offline / cached data shown (age: {formatAge(air.age_seconds)}).
        </div>
      )}
      {error && (
        <div role="alert" className="badge-warn" style={{ marginBottom: '0.75rem' }}>
          {error}
        </div>
      )}

      <section className="card" aria-labelledby="dash-aqi-heading" aria-busy={loading}>
        <div
          style={{
            display: 'flex',
            justifyContent: 'space-between',
            alignItems: 'center',
            flexWrap: 'wrap',
            gap: '0.5rem',
          }}
        >
          <h2 id="dash-aqi-heading" style={{ margin: 0 }}>
            {t('dashboardTitle')} — {city}
          </h2>
          <label>
            City:{' '}
            <select value={city} onChange={(e) => onCityChange(e.target.value)}>
              <option value="Delhi">Delhi</option>
              <option value="Lucknow">Lucknow</option>
              <option value="Salem">Salem</option>
            </select>
          </label>
        </div>

        <div style={{ margin: '1rem 0', display: 'flex', flexWrap: 'wrap', gap: '0.75rem' }}>
          <AqiBadge aqi={air.aqi} category={air.category} estimated={isModeled} />
          <div style={{ display: 'flex', flexDirection: 'column', gap: '0.35rem' }}>
            {isModeled && <span className="badge-warn">Modeled estimate</span>}
            {air.provisional && <span className="badge-warn">{t('provisionalBadge')}</span>}
            {air.stale && <span className="badge-warn">{t('staleWarning')}</span>}
            {air.station.representativeness === 'low' && (
              <span className="badge-warn">{t('lowRepWarning')}</span>
            )}
          </div>
        </div>

        <p style={{ margin: '0.25rem 0' }}>
          <strong>{t('dominantPollutant')}:</strong> {air.dominant_pollutant} ·{' '}
          <strong>{t('sourceLabel')}:</strong> {air.source} ·{' '}
          {isModeled ? (
            <span>Model estimate for {air.observed_at}</span>
          ) : (
            <span>
              <strong>Age:</strong> {formatAge(air.age_seconds)}
            </span>
          )}
        </p>
        <p style={{ margin: '0.25rem 0', color: 'var(--text-muted)', fontSize: '0.92em' }}>
          {isModeled ? (
            <span>Modeled estimate for your area</span>
          ) : (
            <>
              <strong>{t('stationLabel')}:</strong> {air.station.name ?? 'Unknown'} (
              {t('distanceLabel')}: {air.station.distance_km ?? '—'} km) ·{' '}
              <strong>{t('lastUpdatedLabel')}:</strong> {air.observed_at}
            </>
          )}
        </p>

        <div className="grid-pollutants" style={{ marginTop: '0.9rem' }}>
          {Object.entries(air.pollutants).map(([name, val]) => (
            <div key={name} className="pollutant-tile">
              <div style={{ fontSize: '0.8em', color: 'var(--text-muted)' }}>
                {name.toUpperCase()}
              </div>
              <div style={{ fontWeight: 700 }}>{val !== null ? val : '—'}</div>
            </div>
          ))}
        </div>
      </section>

      <section className="card" aria-labelledby="forecast-heading">
        <h2 id="forecast-heading" style={{ marginTop: 0 }}>
          {t('forecastTitle')}
        </h2>
        <ForecastChart hours={forecast.hours} />
        <div style={{ display: 'flex', flexWrap: 'wrap', gap: '1rem' }}>
          {forecast.best_window && (
            <div>
              <strong>{t('bestWindow')}:</strong> {formatHour(forecast.best_window.start)} –{' '}
              {formatHour(forecast.best_window.end)} ({forecast.best_window.avg_pm25} µg/m³)
            </div>
          )}
          {forecast.worst_window && (
            <div>
              <strong>{t('worstWindow')}:</strong> {formatHour(forecast.worst_window.start)} –{' '}
              {formatHour(forecast.worst_window.end)} ({forecast.worst_window.avg_pm25} µg/m³)
            </div>
          )}
        </div>
        {forecast.stagnation && (
          <p className="badge-warn" style={{ marginTop: '0.75rem' }}>
            {forecast.stagnation_note ?? t('stagnationNote')}
          </p>
        )}
      </section>

      <section className="card" aria-labelledby="impact-heading">
        <h2 id="impact-heading" style={{ marginTop: 0 }}>
          {t('impactTitle')}
        </h2>
        <p>
          Baseline: <strong>{impact.baseline_value}</strong> {impact.unit} → With plan:{' '}
          <strong>{impact.plan_value}</strong> {impact.unit} (illustrative cigarette equivalent:{' '}
          <strong>{impact.cigarettes_eq}</strong>)
        </p>
        <p style={{ fontSize: '0.9em', color: 'var(--text-muted)' }}>
          <strong>{t('confidenceLabel')}:</strong> {impact.confidence}
          {impact.confidence === 'low' ? ` (${t('roughEstimate')})` : ''}
        </p>
      </section>
    </div>
  );
}
