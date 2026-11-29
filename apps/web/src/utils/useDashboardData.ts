import { useEffect, useState } from 'react';
import {
  fetchCurrentAir,
  fetchDailyImpact,
  fetchForecast,
  fetchTodayPlan,
  updatePlanActionStatus,
  type ApiDailyImpact,
  type ApiDailyPlan,
} from '../api/client';
import { FIXTURE_AIR, makeFixtureForecast } from '../data/fixtures';
import type { CurrentAirData, ForecastData, OnboardingProfile } from '../types/saans';
import { STORAGE_KEYS, readStorageJson, writeStorageJson } from './storage';

const DEFAULT_FALLBACK_PM25 = 90;
const INDOOR_PM25_RATIO = 0.45;

export interface DashboardDataState {
  air: CurrentAirData;
  forecast: ForecastData;
  dailyImpact: ApiDailyImpact | null;
  plan: ApiDailyPlan | null;
  loading: boolean;
  error: string | null;
  offlineCached: boolean;
  cachedAtMs: number;
  handleActionStatus: (actionId: string, status: 'done' | 'skipped' | 'pending') => Promise<void>;
}

/**
 * Custom hook managing air quality, forecast, daily plan, and impact fetching with offline localStorage caching.
 */
export function useDashboardData(profile: OnboardingProfile): DashboardDataState {
  const [air, setAir] = useState<CurrentAirData>(() => FIXTURE_AIR.Delhi);
  const [forecast, setForecast] = useState<ForecastData>(() => makeFixtureForecast('Delhi'));
  const [dailyImpact, setDailyImpact] = useState<ApiDailyImpact | null>(null);
  const [plan, setPlan] = useState<ApiDailyPlan | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [offlineCached, setOfflineCached] = useState(false);
  const [cachedAtMs, setCachedAtMs] = useState<number>(() => Date.now());

  useEffect(() => {
    let cancelled = false;
    async function loadData() {
      setError(null);
      try {
        const initialPm25 =
          (FIXTURE_AIR[profile.city] ?? FIXTURE_AIR.Delhi).pollutants.pm25 ?? DEFAULT_FALLBACK_PM25;
        const [liveAir, liveForecast, livePlan, initialImpact] = await Promise.all([
          fetchCurrentAir(profile.city),
          fetchForecast(profile.city),
          fetchTodayPlan({
            city: profile.city,
            sensitivityLevel: profile.sensitivityLevel,
            hasChild: profile.members.some((m) => m.ageBand === '0-5' || m.ageBand === '6-12'),
            hasElderly: profile.members.some((m) => m.ageBand === '60+'),
            hasPurifier: profile.hasPurifier,
            commuteMode: profile.commuteMode,
            cookingFuel: profile.cookingFuel,
            budgetBand: profile.budgetBand,
          }),
          fetchDailyImpact(initialPm25, Math.round(initialPm25 * INDOOR_PM25_RATIO)),
        ]);
        if (cancelled) return;
        const pm25 = liveAir.pollutants.pm25 ?? DEFAULT_FALLBACK_PM25;
        const liveImpact =
          pm25 !== initialPm25
            ? await fetchDailyImpact(pm25, Math.round(pm25 * INDOOR_PM25_RATIO))
            : initialImpact;
        if (cancelled) return;
        const nowMs = Date.now();
        setAir(liveAir);
        setForecast(liveForecast);
        setDailyImpact(liveImpact);
        setPlan(livePlan);
        setOfflineCached(false);
        setCachedAtMs(nowMs);
        writeStorageJson(STORAGE_KEYS.CACHED_AIR, { data: liveAir, cachedAt: nowMs });
        writeStorageJson(STORAGE_KEYS.CACHED_PLAN, { data: livePlan, cachedAt: nowMs });
      } catch {
        if (cancelled) return;
        const parsedAir = readStorageJson<{ data: CurrentAirData; cachedAt: number }>(
          STORAGE_KEYS.CACHED_AIR,
        );
        if (parsedAir?.data) {
          setAir(parsedAir.data);
          setCachedAtMs(parsedAir.cachedAt);
        } else {
          setAir(FIXTURE_AIR[profile.city] ?? FIXTURE_AIR.Delhi);
        }
        const parsedPlan = readStorageJson<{ data: ApiDailyPlan; cachedAt: number }>(
          STORAGE_KEYS.CACHED_PLAN,
        );
        if (parsedPlan?.data) {
          setPlan(parsedPlan.data);
        }
        setForecast(makeFixtureForecast(profile.city));
        setOfflineCached(true);
      } finally {
        if (!cancelled) setLoading(false);
      }
    }
    void loadData();
    return () => {
      cancelled = true;
    };
  }, [
    profile.city,
    profile.sensitivityLevel,
    profile.hasPurifier,
    profile.commuteMode,
    profile.cookingFuel,
    profile.budgetBand,
    profile.members,
  ]);

  async function handleActionStatus(actionId: string, status: 'done' | 'skipped' | 'pending') {
    if (!plan) return;
    setPlan({
      ...plan,
      actions: plan.actions.map((a) => (a.id === actionId ? { ...a, status } : a)),
    });
    try {
      await updatePlanActionStatus(actionId, status);
    } catch {
      // Optimistic local state retained when offline
    }
  }

  return {
    air,
    forecast,
    dailyImpact,
    plan,
    loading,
    error,
    offlineCached,
    cachedAtMs,
    handleActionStatus,
  };
}
