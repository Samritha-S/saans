import type { CurrentAirData, DailyImpactSummary, ForecastData } from '../types/airwise';

export const CITY_PRESETS: Record<string, { city: string; pincode: string }> = {
  Delhi: { city: 'Delhi', pincode: '110001' },
  Lucknow: { city: 'Lucknow', pincode: '226001' },
  Salem: { city: 'Salem', pincode: '636001' },
};

export const FIXTURE_AIR: Record<string, CurrentAirData> = {
  Delhi: {
    cell_id: '28.61_77.21',
    aqi: 348,
    category: 'Very Poor',
    dominant_pollutant: 'PM25',
    pollutants: { pm25: 185, pm10: 310, no2: 64, so2: 14, co: 1.8, o3: 32 },
    source: 'openaq',
    station: {
      id: 'openaq:2501',
      name: 'Anand Vihar, Delhi - DPCC',
      city: 'Delhi',
      distance_km: 4.2,
      representativeness: 'high',
    },
    observed_at: '2026-11-28T11:30:00Z',
    age_seconds: 1200,
    stale: false,
    confidence: 'medium',
    is_modeled_fallback: false,
    provisional: true,
    averaging_note: 'Provisional: 12/24 hourly readings available.',
  },
  Lucknow: {
    cell_id: '26.85_80.95',
    aqi: 267,
    category: 'Poor',
    dominant_pollutant: 'PM25',
    pollutants: { pm25: 110, pm10: 195, no2: 48, so2: 18, co: null, o3: null },
    source: 'waqi',
    station: {
      id: 'waqi:11294',
      name: 'Talkatora District Industries Center, Lucknow - UPPCB',
      city: 'Lucknow',
      distance_km: 5.5,
      representativeness: 'high',
    },
    observed_at: '2026-11-28T11:30:00Z',
    age_seconds: 1800,
    stale: false,
    confidence: 'high',
    is_modeled_fallback: false,
    provisional: false,
  },
  Salem: {
    cell_id: '11.60_78.60',
    aqi: 80,
    category: 'Satisfactory',
    dominant_pollutant: 'PM25',
    pollutants: { pm25: 48, pm10: null, no2: null, so2: null, co: null, o3: null },
    source: 'open-meteo-modeled',
    station: {
      id: 'openaq:8118',
      name: 'Sona College of Technology, Salem - TNPCB',
      city: 'Salem',
      distance_km: 18.4,
      representativeness: 'low',
    },
    observed_at: '2026-11-28T12:00:00Z',
    age_seconds: 600,
    stale: false,
    confidence: 'low',
    is_modeled_fallback: true,
    provisional: true,
    warning: 'Nearest station is over 15 km away; using modeled estimate.',
  },
};

export function makeFixtureForecast(city: string): ForecastData {
  const basePm = city === 'Delhi' ? 170 : city === 'Lucknow' ? 110 : 42;
  const hours = Array.from({ length: 48 }, (_, i) => {
    const dt = new Date(Date.UTC(2026, 10, 28, i, 0, 0));
    const diurnal = Math.sin(((i - 8) / 24) * Math.PI * 2) * (basePm * 0.25);
    return {
      forecast_for: dt.toISOString(),
      pm25_forecast: Math.max(10, Math.round(basePm - diurnal)),
      wind_speed: i % 24 >= 12 && i % 24 <= 16 ? 7.2 : 3.5,
      blh: i % 24 >= 12 && i % 24 <= 16 ? 650 : 240,
    };
  });
  return {
    cell_id: FIXTURE_AIR[city]?.cell_id ?? '28.61_77.21',
    source: 'open-meteo',
    hours,
    best_window: {
      start: hours[13].forecast_for,
      end: hours[15].forecast_for,
      avg_pm25: Math.round((hours[13].pm25_forecast + hours[14].pm25_forecast) / 2),
    },
    worst_window: {
      start: hours[6].forecast_for,
      end: hours[8].forecast_for,
      avg_pm25: Math.round((hours[6].pm25_forecast + hours[7].pm25_forecast) / 2),
    },
    stagnation: true,
    stagnation_note: 'Pollution likely to build up due to low wind and low boundary layer.',
  };
}

export const FIXTURE_DAILY_IMPACT: DailyImpactSummary = {
  baseline_value: 2140,
  plan_value: 1180,
  unit: 'ug*h/m3',
  confidence: 'low',
  cigarettes_eq: 2.2,
};
