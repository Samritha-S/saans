import type { ConfidenceLevel, NaqiCategory, SensitivityLevel } from '@airwise/shared';

export type AgeBand = '0-5' | '6-12' | '13-17' | '18-59' | '60+';
export type BudgetBand = 'free' | 'low' | 'medium';

export interface HouseholdMemberInput {
  ageBand: AgeBand;
  pregnant: boolean | null;
  respiratory: boolean | null;
  cardiac: boolean | null;
}

export interface OnboardingProfile {
  city: string;
  pincode: string;
  anonymousOnly: boolean;
  consentLocation: boolean;
  consentHealth: boolean;
  householdSize: number;
  members: HouseholdMemberInput[];
  commuteMode: string;
  cookingFuel: string;
  hasPurifier: boolean;
  budgetBand: BudgetBand;
  sensitivityLevel: SensitivityLevel;
}

export interface CurrentAirData {
  cell_id: string;
  aqi: number;
  category: NaqiCategory;
  dominant_pollutant: string;
  pollutants: Record<string, number | null>;
  source: string;
  station: {
    id: string | null;
    name: string | null;
    city: string | null;
    distance_km: number | null;
    representativeness: 'high' | 'low';
  };
  observed_at: string;
  age_seconds: number;
  stale: boolean;
  confidence: ConfidenceLevel;
  is_modeled_fallback: boolean;
  provisional: boolean;
  averaging_note?: string | null;
  warning?: string | null;
}

export interface ForecastHourPoint {
  forecast_for: string;
  pm25_forecast: number;
  wind_speed: number;
  blh: number;
}

export interface ForecastData {
  cell_id: string;
  source: string;
  hours: ForecastHourPoint[];
  best_window: { start: string; end: string; avg_pm25: number } | null;
  worst_window: { start: string; end: string; avg_pm25: number } | null;
  stagnation: boolean;
  stagnation_note: string | null;
}

export interface DailyImpactSummary {
  baseline_value: number;
  plan_value: number;
  unit: string;
  confidence: ConfidenceLevel;
  cigarettes_eq: number;
}
