import { Suspense, lazy, useEffect, useState } from 'react';
import {
  fetchCurrentAir,
  fetchDailyImpact,
  fetchForecast,
  fetchTodayPlan,
  updatePlanActionStatus,
  type ApiDailyImpact,
  type ApiDailyPlan,
} from './api/client';
import { Dashboard } from './components/Dashboard';
import { ImpactScreen } from './components/ImpactScreen';
import { OnboardingFlow } from './components/OnboardingFlow';
import { PlanScreen } from './components/PlanScreen';
import { SettingsScreen } from './components/SettingsScreen';
import { FIXTURE_AIR, FIXTURE_DAILY_IMPACT, makeFixtureForecast } from './data/fixtures';
import { t } from './i18n';
import type { CurrentAirData, ForecastData, OnboardingProfile } from './types/airwise';

const ChatScreen = lazy(() =>
  import('./components/ChatScreen').then((m) => ({ default: m.ChatScreen })),
);

type Route = 'dashboard' | 'plan' | 'impact' | 'chat' | 'onboarding' | 'settings';
type TextSize = 'normal' | 'large' | 'xlarge';

const DEFAULT_PROFILE: OnboardingProfile = {
  city: 'Delhi',
  pincode: '110001',
  anonymousOnly: true,
  consentLocation: false,
  consentHealth: false,
  householdSize: 2,
  members: [{ ageBand: '18-59', respiratory: null, pregnant: null, cardiac: null }],
  commuteMode: 'two_wheeler',
  cookingFuel: 'lpg',
  hasPurifier: false,
  budgetBand: 'low',
  sensitivityLevel: 'general',
};

export function App() {
  const [route, setRoute] = useState<Route>('dashboard');
  const [profile, setProfile] = useState<OnboardingProfile>(DEFAULT_PROFILE);
  const [textSize, setTextSize] = useState<TextSize>('normal');
  const [highContrast, setHighContrast] = useState(false);

  const [air, setAir] = useState<CurrentAirData>(FIXTURE_AIR.Delhi);
  const [forecast, setForecast] = useState<ForecastData>(makeFixtureForecast('Delhi'));
  const [dailyImpact, setDailyImpact] = useState<ApiDailyImpact | null>(null);
  const [plan, setPlan] = useState<ApiDailyPlan | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [offlineCached, setOfflineCached] = useState(false);

  useEffect(() => {
    document.documentElement.dataset.textSize = textSize;
    document.documentElement.dataset.contrast = highContrast ? 'high' : 'normal';
  }, [textSize, highContrast]);

  useEffect(() => {
    let cancelled = false;
    async function loadData() {
      setLoading(true);
      setError(null);
      try {
        const [liveAir, liveForecast] = await Promise.all([
          fetchCurrentAir(profile.city),
          fetchForecast(profile.city),
        ]);
        if (cancelled) return;
        setAir(liveAir);
        setForecast(liveForecast);
        setOfflineCached(false);

        const pm25 = liveAir.pollutants.pm25 ?? 90;
        const [liveImpact, livePlan] = await Promise.all([
          fetchDailyImpact(pm25, Math.round(pm25 * 0.45)),
          fetchTodayPlan({
            city: profile.city,
            sensitivityLevel: profile.sensitivityLevel,
            hasChild: profile.members.some((m) => m.ageBand === '0-5' || m.ageBand === '6-12'),
            hasPurifier: profile.hasPurifier,
            commuteMode: profile.commuteMode,
          }),
        ]);
        if (cancelled) return;
        setDailyImpact(liveImpact);
        setPlan(livePlan);
      } catch {
        if (cancelled) return;
        setAir(FIXTURE_AIR[profile.city] ?? FIXTURE_AIR.Delhi);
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

  const impactSummary = dailyImpact
    ? {
        baseline_value: dailyImpact.exposure_baseline.value ?? FIXTURE_DAILY_IMPACT.baseline_value,
        plan_value: dailyImpact.exposure_plan.value ?? FIXTURE_DAILY_IMPACT.plan_value,
        unit: dailyImpact.exposure_plan.unit,
        confidence: dailyImpact.exposure_plan.confidence,
        cigarettes_eq: dailyImpact.cigarette_equivalent.value ?? FIXTURE_DAILY_IMPACT.cigarettes_eq,
      }
    : FIXTURE_DAILY_IMPACT;

  return (
    <div className="app-shell">
      <header className="app-header">
        <div>
          <h1 style={{ margin: 0, color: 'var(--brand-primary)' }}>{t('appTitle')}</h1>
          <p style={{ margin: 0, fontSize: '0.9em', color: 'var(--text-muted)' }}>
            {t('appTagline')}
          </p>
        </div>

        <nav aria-label="Primary" className="nav-tabs">
          {(
            [
              ['dashboard', t('navDashboard')],
              ['plan', "Today's Plan"],
              ['impact', 'Impact'],
              ['chat', 'Chat'],
              ['onboarding', t('navOnboarding')],
              ['settings', 'Settings & Privacy'],
            ] as const
          ).map(([key, label]) => (
            <button
              key={key}
              type="button"
              className={`btn ${route === key ? 'btn-primary' : ''}`}
              onClick={() => setRoute(key)}
            >
              {label}
            </button>
          ))}
          <label style={{ display: 'inline-flex', alignItems: 'center', gap: '0.25rem' }}>
            <span style={{ fontSize: '0.85em' }}>{t('textSizeLabel')}</span>
            <select
              aria-label={t('textSizeLabel')}
              value={textSize}
              onChange={(e) => setTextSize(e.target.value as TextSize)}
            >
              <option value="normal">Normal</option>
              <option value="large">Large</option>
              <option value="xlarge">Extra Large</option>
            </select>
          </label>
          <button
            type="button"
            className="btn"
            aria-pressed={highContrast}
            onClick={() => setHighContrast((v) => !v)}
          >
            {t('highContrastLabel')}
          </button>
        </nav>
      </header>

      <main style={{ padding: '1rem 0' }}>
        {route === 'dashboard' && (
          <Dashboard
            city={profile.city}
            air={air}
            forecast={forecast}
            impact={impactSummary}
            loading={loading}
            error={error}
            offlineCached={offlineCached}
            onCityChange={(city) => setProfile((p) => ({ ...p, city }))}
          />
        )}
        {route === 'plan' && (
          <PlanScreen
            plan={plan}
            loading={loading}
            offlineFallback={offlineCached}
            onActionStatus={handleActionStatus}
          />
        )}
        {route === 'impact' && <ImpactScreen impact={dailyImpact} loading={loading} />}
        {route === 'chat' && (
          <Suspense
            fallback={
              <section className="card">
                <p>Loading chat…</p>
              </section>
            }
          >
            <ChatScreen city={profile.city} />
          </Suspense>
        )}
        {route === 'onboarding' && (
          <OnboardingFlow
            initial={profile}
            onComplete={(next) => {
              setProfile(next);
              setRoute('dashboard');
            }}
          />
        )}
        {route === 'settings' && <SettingsScreen profile={profile} onProfileChange={setProfile} />}
      </main>

      <footer className="app-footer">
        <p className="emergency-footer">{t('footerEmergency')}</p>
        <p role="note" style={{ margin: 0 }}>
          {t('footerDisclaimer')}
        </p>
      </footer>
    </div>
  );
}
