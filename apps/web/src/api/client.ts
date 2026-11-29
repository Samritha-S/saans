import type { CurrentAirData, ForecastData } from '../types/saans';
import { migrateLegacyStorage } from '../utils/storage';

// Single documented storage location for anonymous device-secret continuity (see docs/client-auth.md)
export const DEVICE_SESSION_STORAGE_KEY = 'saans_device_session';
migrateLegacyStorage();

export interface DeviceSession {
  user_id: string;
  device_secret: string;
  access_token: string;
}

export interface ApiPlanAction {
  id: string;
  rule_id: string;
  time_slot: string;
  title: string;
  category: string;
  status: 'pending' | 'done' | 'skipped';
  why_calc_id: string | null;
  why_value: number | null;
  why_unit: string | null;
  why_label: string | null;
  why_confidence: 'high' | 'medium' | 'low' | null;
  why_assumptions: string[];
}

export interface ApiDailyPlan {
  plan_id: string;
  date: string;
  city: string;
  aqi: number;
  rules_version: string;
  actions: ApiPlanAction[];
}

export interface ApiCalcResult {
  value: number | null;
  unit: string;
  label: string;
  confidence: 'high' | 'medium' | 'low';
  inputs: Record<string, unknown>;
  assumptions: string[];
  constants_version: string;
  calc_id: string;
  metadata: Record<string, unknown>;
}

export interface ApiDailyImpact {
  exposure_baseline: ApiCalcResult;
  exposure_plan: ApiCalcResult;
  cigarette_equivalent: ApiCalcResult;
  hours_above_limit_avoided: ApiCalcResult;
}

export interface ConsentRecord {
  id: string;
  type: 'location' | 'health_sensitivity' | 'alerts' | 'analytics';
  granted: boolean;
  policy_version: string;
  ts: string;
}

const API_BASE = (import.meta.env.VITE_API_BASE_URL as string | undefined) ?? '';

function loadSession(): DeviceSession | null {
  try {
    const raw = localStorage.getItem(DEVICE_SESSION_STORAGE_KEY);
    return raw ? (JSON.parse(raw) as DeviceSession) : null;
  } catch {
    return null;
  }
}

function saveSession(session: DeviceSession): void {
  try {
    localStorage.setItem(DEVICE_SESSION_STORAGE_KEY, JSON.stringify(session));
  } catch {
    // Ignore storage quota errors in restricted environments
  }
}

export function clearDeviceSession(): void {
  try {
    localStorage.removeItem(DEVICE_SESSION_STORAGE_KEY);
  } catch {
    // Ignore
  }
}

export async function ensureAnonymousSession(): Promise<DeviceSession> {
  const existing = loadSession();
  if (existing?.access_token && existing.device_secret) {
    return existing;
  }
  const res = await fetch(`${API_BASE}/v1/auth/anonymous`, { method: 'POST' });
  if (!res.ok) {
    throw new Error(`Auth failed (${res.status})`);
  }
  const data = (await res.json()) as DeviceSession;
  const session: DeviceSession = {
    user_id: data.user_id,
    device_secret: data.device_secret,
    access_token: data.access_token,
  };
  saveSession(session);
  return session;
}

async function authFetch(path: string, init: RequestInit = {}): Promise<Response> {
  let session = await ensureAnonymousSession();
  const makeHeaders = (token: string) => ({
    'Content-Type': 'application/json',
    ...(init.headers ?? {}),
    Authorization: `Bearer ${token}`,
  });

  let res = await fetch(`${API_BASE}${path}`, {
    ...init,
    headers: makeHeaders(session.access_token),
  });
  if (res.status === 401) {
    const ref = await fetch(`${API_BASE}/v1/auth/refresh`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        user_id: session.user_id,
        device_secret: session.device_secret,
      }),
    });
    if (ref.ok) {
      const refData = (await ref.json()) as { access_token: string };
      session = { ...session, access_token: refData.access_token };
      saveSession(session);
      res = await fetch(`${API_BASE}${path}`, {
        ...init,
        headers: makeHeaders(session.access_token),
      });
    }
  }
  return res;
}

export async function fetchCurrentAir(city: string): Promise<CurrentAirData> {
  const res = await fetch(`${API_BASE}/v1/air/current?city=${encodeURIComponent(city)}`);
  if (!res.ok) throw new Error(`Current air failed (${res.status})`);
  return (await res.json()) as CurrentAirData;
}

export async function fetchForecast(city: string): Promise<ForecastData> {
  const res = await fetch(`${API_BASE}/v1/air/forecast?city=${encodeURIComponent(city)}&hours=48`);
  if (!res.ok) throw new Error(`Forecast failed (${res.status})`);
  return (await res.json()) as ForecastData;
}

export async function geocodeLocation(
  query: string,
): Promise<{ city: string; pincode: string | null }> {
  const res = await fetch(`${API_BASE}/v1/air/geocode?q=${encodeURIComponent(query)}`);
  if (!res.ok) throw new Error(`Geocode failed (${res.status})`);
  return (await res.json()) as { city: string; pincode: string | null };
}

export async function fetchDailyImpact(
  outdoorPm25: number,
  indoorPm25: number,
): Promise<ApiDailyImpact> {
  const res = await fetch(
    `${API_BASE}/v1/impact/daily?outdoor_pm25=${outdoorPm25}&indoor_pm25=${indoorPm25}`,
  );
  if (!res.ok) throw new Error(`Impact failed (${res.status})`);
  return (await res.json()) as ApiDailyImpact;
}

export async function fetchTodayPlan(params: {
  city: string;
  sensitivityLevel: string;
  hasChild: boolean;
  hasElderly?: boolean;
  hasPurifier: boolean;
  commuteMode: string;
  cookingFuel?: string;
  budgetBand?: string;
}): Promise<ApiDailyPlan> {
  const qs = new URLSearchParams({
    city: params.city,
    sensitivity_level: params.sensitivityLevel,
    has_child: String(params.hasChild),
    has_elderly: String(Boolean(params.hasElderly)),
    has_purifier: String(params.hasPurifier),
    commute_mode: params.commuteMode,
    cooking_fuel: params.cookingFuel ?? 'lpg',
    budget_band: params.budgetBand ?? 'low',
  });
  const res = await authFetch(`/v1/plan/today?${qs.toString()}`);
  if (!res.ok) throw new Error(`Plan failed (${res.status})`);
  return (await res.json()) as ApiDailyPlan;
}

export async function updatePlanActionStatus(
  actionId: string,
  status: 'pending' | 'done' | 'skipped',
): Promise<ApiPlanAction> {
  const res = await authFetch(`/v1/plan/actions/${encodeURIComponent(actionId)}`, {
    method: 'POST',
    body: JSON.stringify({ status }),
  });
  if (!res.ok) throw new Error(`Action update failed (${res.status})`);
  return (await res.json()) as ApiPlanAction;
}

export async function recordConsent(
  type: ConsentRecord['type'],
  granted: boolean,
): Promise<ConsentRecord> {
  const res = await authFetch('/v1/consents', {
    method: 'POST',
    body: JSON.stringify({ type, granted, policy_version: '2026.11' }),
  });
  if (!res.ok) throw new Error(`Consent failed (${res.status})`);
  return (await res.json()) as ConsentRecord;
}

export async function fetchConsents(): Promise<ConsentRecord[]> {
  const res = await authFetch('/v1/consents');
  if (!res.ok) throw new Error(`Get consents failed (${res.status})`);
  return (await res.json()) as ConsentRecord[];
}

export async function updateRemoteProfile(payload: Record<string, unknown>): Promise<void> {
  const res = await authFetch('/v1/profile', {
    method: 'PUT',
    body: JSON.stringify(payload),
  });
  if (!res.ok) throw new Error(`Profile update failed (${res.status})`);
}

export async function exportRemoteProfile(): Promise<unknown> {
  const res = await authFetch('/v1/profile/export');
  if (!res.ok) throw new Error(`Export failed (${res.status})`);
  return (await res.json()) as unknown;
}

export async function deleteRemoteProfile(): Promise<void> {
  const res = await authFetch('/v1/profile', { method: 'DELETE' });
  if (!res.ok) throw new Error(`Delete failed (${res.status})`);
  clearDeviceSession();
}

export async function fetchPurifierSuitability(
  cadr: number,
  roomVolumeM3: number,
): Promise<ApiCalcResult> {
  const params = new URLSearchParams({
    cadr: String(cadr),
    room_volume_m3: String(roomVolumeM3),
  });
  const res = await fetch(`${API_BASE}/v1/impact/purifier?${params.toString()}`);
  if (!res.ok) throw new Error(`Purifier calculation failed (${res.status})`);
  return (await res.json()) as ApiCalcResult;
}

export interface ApiWeeklySummary {
  week_label: string;
  city: string;
  actions_completed: number;
  actions_total: number;
  weekly_score: ApiCalcResult;
  uses_default_hours: boolean;
  routine_note: string | null;
  share_text: string;
}

export async function fetchWeeklySummary(
  city: string,
  actionsCompleted = 4,
  actionsTotal = 7,
): Promise<ApiWeeklySummary> {
  const params = new URLSearchParams({
    city,
    actions_completed: String(actionsCompleted),
    actions_total: String(actionsTotal),
  });
  const res = await fetch(`${API_BASE}/v1/summary/weekly?${params.toString()}`);
  if (!res.ok) throw new Error(`Weekly summary failed (${res.status})`);
  return (await res.json()) as ApiWeeklySummary;
}

export interface ApiCommunityGroup {
  invite_code: string;
  label: string;
  city: string;
  member_count: number;
  aggregates_hidden: boolean;
  avg_aqi: number | null;
  following_plan_count: number | null;
  challenge_title: string;
  challenge_participants: number | null;
  user_following_plan: boolean;
  user_joined_challenge: boolean;
}

export async function createCommunityGroup(
  label: string,
  city: string,
): Promise<ApiCommunityGroup> {
  const res = await authFetch('/v1/community/groups', {
    method: 'POST',
    body: JSON.stringify({ label, city }),
  });
  if (!res.ok) throw new Error(`Create group failed (${res.status})`);
  return (await res.json()) as ApiCommunityGroup;
}

export async function joinCommunityGroup(inviteCode: string): Promise<ApiCommunityGroup> {
  const res = await authFetch('/v1/community/groups/join', {
    method: 'POST',
    body: JSON.stringify({ invite_code: inviteCode }),
  });
  if (!res.ok) throw new Error(`Join group failed (${res.status})`);
  return (await res.json()) as ApiCommunityGroup;
}

export async function fetchCommunityGroup(inviteCode: string): Promise<ApiCommunityGroup> {
  const res = await authFetch(`/v1/community/groups/${encodeURIComponent(inviteCode)}`);
  if (!res.ok) throw new Error(`Fetch group failed (${res.status})`);
  return (await res.json()) as ApiCommunityGroup;
}

export async function toggleCommunityPlan(
  inviteCode: string,
  optedIn: boolean,
): Promise<ApiCommunityGroup> {
  const res = await authFetch(`/v1/community/groups/${encodeURIComponent(inviteCode)}/plan`, {
    method: 'POST',
    body: JSON.stringify({ opted_in: optedIn }),
  });
  if (!res.ok) throw new Error(`Update plan count failed (${res.status})`);
  return (await res.json()) as ApiCommunityGroup;
}

export async function toggleCommunityChallenge(
  inviteCode: string,
  optedIn: boolean,
): Promise<ApiCommunityGroup> {
  const res = await authFetch(`/v1/community/groups/${encodeURIComponent(inviteCode)}/challenge`, {
    method: 'POST',
    body: JSON.stringify({ opted_in: optedIn }),
  });
  if (!res.ok) throw new Error(`Update challenge failed (${res.status})`);
  return (await res.json()) as ApiCommunityGroup;
}
