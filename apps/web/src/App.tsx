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
import { IconAsk, IconImpact, IconMore, IconPlan, IconToday } from './components/Icons';
import { TodayScreen } from './components/TodayScreen';
import { OfflineLine } from './components/ui/OfflineLine';
import { FIXTURE_AIR, FIXTURE_DAILY_IMPACT, makeFixtureForecast } from './data/fixtures';
import { t } from './i18n';
import type { CurrentAirData, ForecastData, OnboardingProfile } from './types/saans';
import { formatTimeIST, formatWindowRangeIST } from './utils/ist';
import { migrateLegacyStorage } from './utils/storage';

const PlanScreen = lazy(() =>
  import('./components/PlanScreen').then((m) => ({ default: m.PlanScreen })),
);
const ImpactScreen = lazy(() =>
  import('./components/ImpactScreen').then((m) => ({ default: m.ImpactScreen })),
);
const IndoorScreen = lazy(() =>
  import('./components/IndoorScreen').then((m) => ({ default: m.IndoorScreen })),
);
const OnboardingFlow = lazy(() =>
  import('./components/OnboardingFlow').then((m) => ({ default: m.OnboardingFlow })),
);
const SettingsScreen = lazy(() =>
  import('./components/SettingsScreen').then((m) => ({ default: m.SettingsScreen })),
);
const MoreScreen = lazy(() =>
  import('./components/MoreScreen').then((m) => ({ default: m.MoreScreen })),
);
const ChatScreen = lazy(() =>
  import('./components/ChatScreen').then((m) => ({ default: m.ChatScreen })),
);
const CommunityScreen = lazy(() =>
  import('./components/CommunityScreen').then((m) => ({ default: m.CommunityScreen })),
);

const CACHED_AIR_KEY = 'saans_cached_air';
const CACHED_PLAN_KEY = 'saans_cached_plan';
const LOCAL_PROFILE_KEY = 'saans_local_profile';
const SETUP_DONE_KEY = 'saans_setup_done';
const PREFS_KEY = 'saans_prefs';

migrateLegacyStorage();

type PrimaryTab = 'today' | 'plan' | 'ask' | 'impact' | 'more';
type SubView = PrimaryTab | 'indoor' | 'onboarding' | 'settings' | 'community';
type TextSize = 'normal' | 'large' | 'xlarge';

function routeFromHash(): SubView {
  const hash = window.location.hash.replace('#', '').toLowerCase();
  if (
    hash === 'plan' ||
    hash === 'ask' ||
    hash === 'impact' ||
    hash === 'more' ||
    hash === 'indoor' ||
    hash === 'onboarding' ||
    hash === 'settings' ||
    hash === 'community'
  ) {
    return hash;
  }
  return 'today';
}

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
  const [route, setRoute] = useState<SubView>(() => routeFromHash());
  const [profile, setProfile] = useState<OnboardingProfile>(() => {
    try {
      const raw = localStorage.getItem(LOCAL_PROFILE_KEY);
      if (raw) return { ...DEFAULT_PROFILE, ...(JSON.parse(raw) as Partial<OnboardingProfile>) };
    } catch {
      // Ignore storage errors
    }
    return DEFAULT_PROFILE;
  });
  const [setupDone, setSetupDone] = useState<boolean>(() => {
    try {
      return localStorage.getItem(SETUP_DONE_KEY) === 'true';
    } catch {
      return false;
    }
  });
  const [textSize, setTextSize] = useState<TextSize>(() => {
    try {
      const raw = localStorage.getItem(PREFS_KEY);
      if (raw) {
        const parsed = JSON.parse(raw) as { textSize?: TextSize };
        if (parsed.textSize) return parsed.textSize;
      }
    } catch {
      // Ignore
    }
    return 'normal';
  });
  const [highContrast, setHighContrast] = useState(() => {
    try {
      const raw = localStorage.getItem(PREFS_KEY);
      if (raw) return Boolean((JSON.parse(raw) as { highContrast?: boolean }).highContrast);
    } catch {
      // Ignore
    }
    return false;
  });
  const [simpleMode, setSimpleMode] = useState(() => {
    try {
      const raw = localStorage.getItem(PREFS_KEY);
      if (raw) return Boolean((JSON.parse(raw) as { simpleMode?: boolean }).simpleMode);
    } catch {
      // Ignore
    }
    return false;
  });

  const [air, setAir] = useState<CurrentAirData>(() => FIXTURE_AIR.Delhi);
  const [forecast, setForecast] = useState<ForecastData>(() => makeFixtureForecast('Delhi'));
  const [dailyImpact, setDailyImpact] = useState<ApiDailyImpact | null>(null);
  const [plan, setPlan] = useState<ApiDailyPlan | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [offlineCached, setOfflineCached] = useState(false);
  const [isOffline, setIsOffline] = useState(
    typeof navigator !== 'undefined' ? !navigator.onLine : false,
  );
  const [cachedAtMs, setCachedAtMs] = useState<number>(() => Date.now());

  function navigateTo(next: SubView) {
    setRoute(next);
    if (window.location.hash !== `#${next}`) {
      window.location.hash = next;
    }
  }

  useEffect(() => {
    const onHashChange = () => setRoute(routeFromHash());
    window.addEventListener('hashchange', onHashChange);
    return () => window.removeEventListener('hashchange', onHashChange);
  }, []);

  useEffect(() => {
    const handleOnline = () => setIsOffline(false);
    const handleOffline = () => setIsOffline(true);
    window.addEventListener('online', handleOnline);
    window.addEventListener('offline', handleOffline);
    return () => {
      window.removeEventListener('online', handleOnline);
      window.removeEventListener('offline', handleOffline);
    };
  }, []);

  useEffect(() => {
    document.documentElement.dataset.textSize = textSize;
    document.documentElement.dataset.contrast = highContrast ? 'high' : 'normal';
    document.documentElement.dataset.simple = simpleMode ? 'true' : 'false';
    try {
      localStorage.setItem(PREFS_KEY, JSON.stringify({ textSize, highContrast, simpleMode }));
    } catch {
      // Ignore
    }
  }, [textSize, highContrast, simpleMode]);

  useEffect(() => {
    try {
      localStorage.setItem(LOCAL_PROFILE_KEY, JSON.stringify(profile));
    } catch {
      // Ignore
    }
  }, [profile]);

  useEffect(() => {
    let cancelled = false;
    async function loadData() {
      setError(null);
      try {
        const initialPm25 = (FIXTURE_AIR[profile.city] ?? FIXTURE_AIR.Delhi).pollutants.pm25 ?? 90;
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
          fetchDailyImpact(initialPm25, Math.round(initialPm25 * 0.45)),
        ]);
        if (cancelled) return;
        const pm25 = liveAir.pollutants.pm25 ?? 90;
        const liveImpact =
          pm25 !== initialPm25
            ? await fetchDailyImpact(pm25, Math.round(pm25 * 0.45))
            : initialImpact;
        if (cancelled) return;
        const nowMs = Date.now();
        setAir(liveAir);
        setForecast(liveForecast);
        setDailyImpact(liveImpact);
        setPlan(livePlan);
        setOfflineCached(false);
        setCachedAtMs(nowMs);
        try {
          localStorage.setItem(CACHED_AIR_KEY, JSON.stringify({ data: liveAir, cachedAt: nowMs }));
          localStorage.setItem(
            CACHED_PLAN_KEY,
            JSON.stringify({ data: livePlan, cachedAt: nowMs }),
          );
        } catch {
          // Ignore storage quota errors
        }
      } catch {
        if (cancelled) return;
        try {
          const rawAir = localStorage.getItem(CACHED_AIR_KEY);
          if (rawAir) {
            const parsedAir = JSON.parse(rawAir) as { data: CurrentAirData; cachedAt: number };
            setAir(parsedAir.data);
            setCachedAtMs(parsedAir.cachedAt);
          } else {
            setAir(FIXTURE_AIR[profile.city] ?? FIXTURE_AIR.Delhi);
          }
          const rawPlan = localStorage.getItem(CACHED_PLAN_KEY);
          if (rawPlan) {
            const parsedPlan = JSON.parse(rawPlan) as { data: ApiDailyPlan; cachedAt: number };
            setPlan(parsedPlan.data);
          }
        } catch {
          setAir(FIXTURE_AIR[profile.city] ?? FIXTURE_AIR.Delhi);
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

  const impactSummary = dailyImpact
    ? {
        baseline_value: dailyImpact.exposure_baseline.value ?? FIXTURE_DAILY_IMPACT.baseline_value,
        plan_value: dailyImpact.exposure_plan.value ?? FIXTURE_DAILY_IMPACT.plan_value,
        unit: dailyImpact.exposure_plan.unit,
        confidence: dailyImpact.exposure_plan.confidence,
        cigarettes_eq: dailyImpact.cigarette_equivalent.value ?? FIXTURE_DAILY_IMPACT.cigarettes_eq,
      }
    : FIXTURE_DAILY_IMPACT;

  const activePrimary: PrimaryTab =
    route === 'indoor' || route === 'onboarding' || route === 'settings' || route === 'community'
      ? 'more'
      : route;

  const navItems: Array<{ key: PrimaryTab; label: string; icon: React.ReactNode }> = [
    { key: 'today', label: 'Today', icon: <IconToday size={20} /> },
    { key: 'plan', label: 'Plan', icon: <IconPlan size={20} /> },
    { key: 'ask', label: 'Ask', icon: <IconAsk size={20} /> },
    { key: 'impact', label: 'Impact', icon: <IconImpact size={20} /> },
    { key: 'more', label: 'More', icon: <IconMore size={20} /> },
  ];

  const hasSensitive =
    profile.sensitivityLevel === 'elevated' ||
    profile.members.some(
      (m) =>
        m.ageBand === '0-5' ||
        m.ageBand === '6-12' ||
        m.ageBand === '60+' ||
        m.respiratory ||
        m.pregnant ||
        m.cardiac,
    );

  const bestWindowText = forecast.best_window
    ? formatWindowRangeIST(forecast.best_window.start, forecast.best_window.end)
    : null;

  return (
    <div className="flex min-h-screen flex-col pb-[76px] md:flex-row md:pb-0">
      <a
        href="#main-content"
        className="sr-only focus:not-sr-only focus:fixed focus:top-2 focus:left-2 focus:z-50 focus:bg-teal focus:px-3 focus:py-2 focus:text-teal-text"
      >
        Skip to main content
      </a>

      <nav
        aria-label="Primary"
        className="fixed right-0 bottom-0 left-0 z-40 grid grid-cols-5 border-t border-rule bg-paper md:sticky md:top-0 md:h-screen md:w-[200px] md:shrink-0 md:grid-cols-1 md:content-start md:gap-2 md:border-t-0 md:border-r md:px-3 md:py-5"
      >
        <div className="hidden px-3 pb-3 md:block">
          <div
            className="inline-block border-b-2 border-saffron pb-0.5 text-[22px] font-bold tracking-tight text-ink"
            style={{ fontFamily: 'var(--font-display)' }}
          >
            Saans
          </div>
          <p className="mt-1 mb-0 text-[13px] text-ink-2">
            Plan your family&apos;s day around the air.
          </p>
        </div>
        {navItems.map((item) => {
          const isActive = activePrimary === item.key;
          return (
            <button
              key={item.key}
              type="button"
              aria-current={isActive ? 'page' : undefined}
              onClick={() => navigateTo(item.key)}
              className={`flex min-h-14 cursor-pointer flex-col items-center justify-center gap-0.5 border-0 border-t-[3px] px-1 py-1 text-[13px] md:min-h-12 md:flex-row md:justify-start md:gap-3 md:border-t-0 md:border-l-[3px] md:px-3 md:py-2 md:text-[15px] ${
                isActive
                  ? 'border-teal bg-paper-2 font-bold text-ink'
                  : 'border-transparent bg-transparent font-medium text-ink-2'
              }`}
            >
              {item.icon}
              <span>{item.label}</span>
            </button>
          );
        })}
      </nav>

      <div className="flex flex-1 flex-col">
        <main id="main-content" tabIndex={-1} className="flex-1 py-4 pb-8">
          <div className="mx-auto mb-2 flex max-w-[960px] items-baseline justify-between px-5 md:hidden">
            <span
              className="inline-block border-b-2 border-saffron pb-0.5 text-[18px] font-bold tracking-tight text-ink"
              style={{ fontFamily: 'var(--font-display)' }}
            >
              Saans
            </span>
            <span className="text-[13px] text-ink-2">
              Plan your family&apos;s day around the air.
            </span>
          </div>
          {(isOffline || offlineCached) && (
            <div className="mx-auto max-w-[960px] px-5">
              <OfflineLine timeLabel={`${formatTimeIST(new Date(cachedAtMs))} IST`} />
            </div>
          )}

          {route === 'today' && (
            <TodayScreen
              city={profile.city}
              air={air}
              forecast={forecast}
              impact={impactSummary}
              plan={plan}
              loading={loading}
              error={error}
              hasSensitiveMember={hasSensitive}
              profileIsEmpty={!setupDone && profile.members.length <= 1 && !profile.consentHealth}
              simpleMode={simpleMode}
              onCityChange={(city) => setProfile((p) => ({ ...p, city }))}
              onOpenPlan={() => navigateTo('plan')}
              onOpenImpact={() => navigateTo('impact')}
              onOpenOnboarding={() => navigateTo('onboarding')}
            />
          )}
          {route !== 'today' && (
            <div className="mx-auto max-w-[760px] px-5">
              {route === 'plan' && (
                <Suspense fallback={<p>Loading plan…</p>}>
                  <PlanScreen
                    plan={plan}
                    forecast={forecast}
                    loading={loading}
                    offlineFallback={offlineCached}
                    bestWindowText={bestWindowText}
                    simpleMode={simpleMode}
                    onActionStatus={handleActionStatus}
                  />
                </Suspense>
              )}
              {route === 'ask' && (
                <Suspense fallback={<p>Loading assistant…</p>}>
                  <ChatScreen city={profile.city} isOffline={isOffline} />
                </Suspense>
              )}
              {route === 'impact' && (
                <Suspense fallback={<p>Loading impact…</p>}>
                  <ImpactScreen
                    impact={dailyImpact}
                    forecast={forecast}
                    loading={loading}
                    city={profile.city}
                    actionsCompleted={
                      plan ? plan.actions.filter((a) => a.status === 'done').length : undefined
                    }
                    actionsTotal={plan ? plan.actions.length : undefined}
                  />
                </Suspense>
              )}
              {route === 'more' && (
                <Suspense fallback={<p>Loading menu…</p>}>
                  <MoreScreen
                    textSize={textSize}
                    highContrast={highContrast}
                    simpleMode={simpleMode}
                    onTextSizeChange={setTextSize}
                    onToggleHighContrast={() => setHighContrast((v) => !v)}
                    onToggleSimpleMode={() => setSimpleMode((v) => !v)}
                    onNavigateSubView={(sub) => navigateTo(sub)}
                  />
                </Suspense>
              )}
              {route === 'indoor' && (
                <Suspense fallback={<p>Loading indoor tools…</p>}>
                  <IndoorScreen
                    hasPurifier={profile.hasPurifier}
                    budgetBand={profile.budgetBand}
                    outdoorPm25={air.pollutants.pm25 ?? null}
                  />
                </Suspense>
              )}
              {route === 'onboarding' && (
                <Suspense fallback={<p>Loading setup…</p>}>
                  <OnboardingFlow
                    initial={profile}
                    textSize={textSize}
                    onTextSizeChange={setTextSize}
                    currentAqi={air.aqi}
                    bestWindowText={bestWindowText}
                    onSkip={() => {
                      setSetupDone(true);
                      try {
                        localStorage.setItem(SETUP_DONE_KEY, 'true');
                      } catch {
                        // Ignore
                      }
                      navigateTo('today');
                    }}
                    onComplete={(next) => {
                      setProfile(next);
                      setSetupDone(true);
                      try {
                        localStorage.setItem(SETUP_DONE_KEY, 'true');
                      } catch {
                        // Ignore
                      }
                      navigateTo('today');
                    }}
                  />
                </Suspense>
              )}
              {route === 'community' && (
                <Suspense fallback={<p>Loading neighbourhood group…</p>}>
                  <CommunityScreen city={profile.city} onBack={() => navigateTo('more')} />
                </Suspense>
              )}
              {route === 'settings' && (
                <Suspense fallback={<p>Loading settings…</p>}>
                  <SettingsScreen
                    profile={profile}
                    onProfileChange={setProfile}
                    onBack={() => navigateTo('more')}
                    onResetAllData={() => {
                      setProfile(DEFAULT_PROFILE);
                      setSetupDone(false);
                      setTextSize('normal');
                      setHighContrast(false);
                      setSimpleMode(false);
                      try {
                        localStorage.removeItem(LOCAL_PROFILE_KEY);
                        localStorage.removeItem(SETUP_DONE_KEY);
                        localStorage.removeItem(PREFS_KEY);
                        localStorage.removeItem('saans_community_code');
                      } catch {
                        // Ignore
                      }
                    }}
                  />
                </Suspense>
              )}
            </div>
          )}
        </main>

        <footer className="mx-auto w-full max-w-[960px] border-t border-rule px-5 py-4 text-[15px] text-ink-2">
          <p className="mt-0 mb-1 font-bold text-ink">{t('footerEmergency')}</p>
          <p role="note" className="m-0">
            {t('footerDisclaimer')}
          </p>
        </footer>
      </div>
    </div>
  );
}
