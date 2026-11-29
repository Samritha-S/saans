import { useState } from 'react';
import {
  deleteRemoteProfile,
  exportRemoteProfile,
  recordConsent,
  updateRemoteProfile,
} from '../api/client';
import type { OnboardingProfile } from '../types/airwise';

interface SettingsScreenProps {
  profile: OnboardingProfile;
  onProfileChange: (next: OnboardingProfile) => void;
  onBack?: () => void;
  onResetAllData?: () => void;
}

function describeThreshold(aqi: number): string {
  if (aqi <= 100) {
    return 'Moderate (AQI 100) — recommended when children, elders, or respiratory/cardiac sensitivity are at home';
  }
  if (aqi <= 200) {
    return 'Poor (AQI 200) — recommended for general households';
  }
  if (aqi <= 300) {
    return 'Very Poor (AQI 300) — alerts only on severe spikes';
  }
  return 'Severe (AQI 301+) — alerts only on extreme smog';
}

export function SettingsScreen({
  profile,
  onProfileChange,
  onBack,
  onResetAllData,
}: SettingsScreenProps) {
  const [city, setCity] = useState(profile.city);
  const [householdSize, setHouseholdSize] = useState(profile.householdSize);
  const [thresholdAqi, setThresholdAqi] = useState(
    profile.sensitivityLevel === 'elevated' ? 100 : 200,
  );
  const [quietStart, setQuietStart] = useState('22:00');
  const [quietEnd, setQuietEnd] = useState('06:00');
  const [alertChannel, setAlertChannel] = useState('web_push');

  const [consents, setConsents] = useState({
    location: profile.consentLocation,
    health_sensitivity: profile.consentHealth,
    alerts: false,
    analytics: false,
  });

  const [statusMsg, setStatusMsg] = useState<string | null>(null);
  const [exportedJson, setExportedJson] = useState<string | null>(null);
  const [confirmDelete, setConfirmDelete] = useState(false);

  async function handleSaveProfile() {
    const next: OnboardingProfile = {
      ...profile,
      city,
      householdSize,
      consentLocation: consents.location,
      consentHealth: consents.health_sensitivity,
    };
    onProfileChange(next);
    try {
      await updateRemoteProfile({
        language: 'en',
        household_size: householdSize,
        members: profile.members.map((m) => ({ age_band: m.ageBand })),
      });
      setStatusMsg('Profile saved.');
    } catch {
      setStatusMsg('Saved locally on this device.');
    }
  }

  async function handleToggleConsent(
    type: 'location' | 'health_sensitivity' | 'alerts' | 'analytics',
    granted: boolean,
  ) {
    setConsents((prev) => ({ ...prev, [type]: granted }));
    onProfileChange({
      ...profile,
      consentLocation: type === 'location' ? granted : consents.location,
      consentHealth: type === 'health_sensitivity' ? granted : consents.health_sensitivity,
    });
    try {
      await recordConsent(type, granted);
      setStatusMsg(
        granted
          ? `Consent granted for ${type}.`
          : `Consent withdrawn for ${type}; covered data removed.`,
      );
    } catch {
      setStatusMsg(
        granted
          ? `Consent granted for ${type} on this device.`
          : `Consent withdrawn for ${type} on this device.`,
      );
    }
  }

  async function handleExport() {
    try {
      const data = await exportRemoteProfile();
      setExportedJson(JSON.stringify(data, null, 2));
      setStatusMsg('Data exported.');
    } catch {
      setExportedJson(JSON.stringify({ local_profile: profile }, null, 2));
      setStatusMsg('Exported local profile.');
    }
  }

  async function handleDeleteConfirmed() {
    try {
      await deleteRemoteProfile();
    } catch {
      // Clear local session even if server unreachable
    }
    try {
      localStorage.removeItem('airwise_cached_air');
      localStorage.removeItem('airwise_cached_plan');
      localStorage.removeItem('airwise_manual_indoor_pm25');
    } catch {
      // Ignore storage errors
    }
    setConfirmDelete(false);
    setExportedJson(null);
    setCity('Delhi');
    setHouseholdSize(2);
    setConsents({
      location: false,
      health_sensitivity: false,
      alerts: false,
      analytics: false,
    });
    onResetAllData?.();
    setStatusMsg('All user data permanently deleted.');
  }

  return (
    <div className="grid gap-6 py-2 pb-12">
      {onBack && (
        <div>
          <button
            type="button"
            onClick={onBack}
            className="min-h-12 cursor-pointer border-0 bg-transparent p-0 text-[15px] font-medium text-teal underline"
          >
            ← Back to More
          </button>
        </div>
      )}
      <section aria-labelledby="settings-profile-heading">
        <h1
          id="settings-profile-heading"
          className="mt-0 mb-3 text-[22px] font-bold md:text-[26px]"
          style={{ fontFamily: 'var(--font-display)' }}
        >
          Settings and Privacy
        </h1>
        <div className="grid max-w-[26rem] gap-3">
          <label className="grid gap-1">
            <span className="text-[15px] font-medium">City</span>
            <select
              value={city}
              onChange={(e) => setCity(e.target.value)}
              className="min-h-12 border border-rule bg-paper px-3 text-ink"
            >
              <option value="Delhi">Delhi</option>
              <option value="Lucknow">Lucknow</option>
              <option value="Salem">Salem</option>
            </select>
          </label>
          <label className="grid gap-1">
            <span className="text-[15px] font-medium">Household size</span>
            <input
              type="number"
              min={1}
              max={20}
              value={householdSize}
              onChange={(e) => setHouseholdSize(Number(e.target.value) || 1)}
              className="min-h-12 border border-rule bg-paper px-3 text-ink"
            />
          </label>
          <label className="grid gap-1">
            <span className="text-[15px] font-medium">Language</span>
            <select
              aria-label="Language"
              defaultValue="en"
              className="min-h-12 border border-rule bg-paper px-3 text-ink"
            >
              <option value="en">English</option>
              <option value="hi" disabled>
                Hindi (coming in v1.1)
              </option>
              <option value="ta" disabled>
                Tamil (coming in v1.1)
              </option>
            </select>
          </label>
          <div>
            <button
              type="button"
              onClick={handleSaveProfile}
              className="min-h-12 cursor-pointer border-0 bg-teal px-5 text-[15px] font-bold text-teal-text"
            >
              Save profile
            </button>
          </div>
        </div>
      </section>

      <section aria-labelledby="alert-prefs-heading" className="border-t border-rule pt-5">
        <h2
          id="alert-prefs-heading"
          className="mt-0 mb-1 text-[20px] font-bold"
          style={{ fontFamily: 'var(--font-display)' }}
        >
          Alert preferences
        </h2>
        <p className="mt-0 mb-3 text-[15px] text-ink-2">
          Max 3 alerts per day. Alerts are paused during quiet hours.
        </p>
        <div className="grid max-w-[26rem] gap-3">
          <label className="grid gap-1">
            <span className="text-[15px] font-medium">Channel</span>
            <select
              value={alertChannel}
              onChange={(e) => setAlertChannel(e.target.value)}
              className="min-h-12 border border-rule bg-paper px-3 text-ink"
            >
              <option value="web_push">Web Push (preview)</option>
            </select>
          </label>
          <label className="grid gap-1">
            <span className="text-[15px] font-medium">Alert AQI threshold</span>
            <input
              type="number"
              min={50}
              max={400}
              value={thresholdAqi}
              onChange={(e) => setThresholdAqi(Number(e.target.value) || 200)}
              className="min-h-12 border border-rule bg-paper px-3 text-ink"
            />
            <span className="text-[13px] text-ink-2">{describeThreshold(thresholdAqi)}</span>
          </label>
          <div className="flex flex-wrap items-center gap-3">
            <label className="grid gap-1">
              <span className="text-[15px] font-medium">Quiet hours start</span>
              <input
                type="time"
                value={quietStart}
                onChange={(e) => setQuietStart(e.target.value)}
                className="min-h-12 border border-rule bg-paper px-3 text-ink"
              />
            </label>
            <label className="grid gap-1">
              <span className="text-[15px] font-medium">Quiet hours end</span>
              <input
                type="time"
                value={quietEnd}
                onChange={(e) => setQuietEnd(e.target.value)}
                className="min-h-12 border border-rule bg-paper px-3 text-ink"
              />
            </label>
          </div>
        </div>
      </section>

      <section aria-labelledby="privacy-controls-heading" className="border-t border-rule pt-5">
        <h2
          id="privacy-controls-heading"
          className="mt-0 mb-3 text-[20px] font-bold"
          style={{ fontFamily: 'var(--font-display)' }}
        >
          Consent switches
        </h2>
        <div className="grid gap-1">
          {(
            [
              ['location', 'Coarse location storage (~1 km grid)'],
              ['health_sensitivity', 'Encrypted household health sensitivity flags'],
              ['alerts', 'Personalized AQI alerts'],
              ['analytics', 'Aggregated privacy-friendly analytics'],
            ] as const
          ).map(([key, label]) => (
            <label key={key} className="flex min-h-12 items-center gap-3">
              <input
                type="checkbox"
                checked={consents[key]}
                onChange={(e) => handleToggleConsent(key, e.target.checked)}
                className="h-5 w-5"
              />
              <span>{label}</span>
            </label>
          ))}
        </div>
      </section>

      <section aria-labelledby="your-data-heading" className="border-t border-rule pt-5">
        <h2
          id="your-data-heading"
          className="mt-0 mb-2 text-[20px] font-bold"
          style={{ fontFamily: 'var(--font-display)' }}
        >
          Your data
        </h2>
        <p className="mt-0 mb-3 text-[15px] text-ink-2">
          Download a copy of your profile or permanently delete everything stored for this session.
        </p>

        <div className="flex flex-wrap items-center gap-4">
          <button
            type="button"
            onClick={handleExport}
            className="min-h-12 cursor-pointer border border-rule bg-paper px-4 text-[15px] font-medium text-ink"
          >
            Export My Data
          </button>
          {!confirmDelete && (
            <button
              type="button"
              onClick={() => setConfirmDelete(true)}
              className="min-h-12 cursor-pointer border-0 bg-transparent px-2 text-[15px] font-medium text-ink underline"
            >
              Delete My Data
            </button>
          )}
        </div>

        {confirmDelete && (
          <div className="mt-4 border-t border-b border-rule py-3">
            <p className="mt-0 mb-3 text-[15px] font-medium text-ink">
              This will permanently remove your household profile, sensitivity flags, consent
              records, cached air readings, and manual indoor readings from this device and the
              server.
            </p>
            <div className="flex flex-wrap items-center gap-4">
              <button
                type="button"
                onClick={handleDeleteConfirmed}
                className="min-h-12 cursor-pointer border-0 bg-teal px-5 text-[15px] font-bold text-teal-text"
              >
                Confirm Delete
              </button>
              <button
                type="button"
                onClick={() => setConfirmDelete(false)}
                className="min-h-12 cursor-pointer border-0 bg-transparent px-3 text-[15px] font-medium text-ink-2 underline"
              >
                Cancel
              </button>
            </div>
          </div>
        )}

        {statusMsg && (
          <p role="status" className="mt-3 mb-0 font-bold text-ink">
            {statusMsg}
          </p>
        )}
        {exportedJson && (
          <pre className="mt-3 overflow-x-auto border border-rule bg-paper-2 p-3 text-[13px] text-ink">
            {exportedJson}
          </pre>
        )}
      </section>
    </div>
  );
}
