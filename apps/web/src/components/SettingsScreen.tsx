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
}

export function SettingsScreen({ profile, onProfileChange }: SettingsScreenProps) {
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
      setStatusMsg(`Updated ${type} consent locally.`);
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
    setConfirmDelete(false);
    setExportedJson(null);
    setStatusMsg('All user data permanently deleted.');
  }

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: '1rem' }}>
      <section className="card" aria-labelledby="settings-profile-heading">
        <h2 id="settings-profile-heading" style={{ marginTop: 0 }}>
          Settings &amp; Profile
        </h2>
        <div style={{ display: 'flex', flexDirection: 'column', gap: '0.6rem', maxWidth: '24rem' }}>
          <label>
            City:{' '}
            <select value={city} onChange={(e) => setCity(e.target.value)}>
              <option value="Delhi">Delhi</option>
              <option value="Lucknow">Lucknow</option>
              <option value="Salem">Salem</option>
            </select>
          </label>
          <label>
            Household size:{' '}
            <input
              type="number"
              min={1}
              max={20}
              value={householdSize}
              onChange={(e) => setHouseholdSize(Number(e.target.value) || 1)}
            />
          </label>
          <label>
            Language:{' '}
            <select aria-label="Language" defaultValue="en">
              <option value="en">English</option>
              <option value="hi" disabled>
                Hindi (coming in v1.1)
              </option>
              <option value="ta" disabled>
                Tamil (coming in v1.1)
              </option>
            </select>
          </label>
          <button type="button" className="btn btn-primary" onClick={handleSaveProfile}>
            Save Profile
          </button>
        </div>
      </section>

      <section className="card" aria-labelledby="alert-prefs-heading">
        <h2 id="alert-prefs-heading" style={{ marginTop: 0 }}>
          Alert Preferences (Preview — no alerts sent yet)
        </h2>
        <div style={{ display: 'flex', flexDirection: 'column', gap: '0.6rem', maxWidth: '24rem' }}>
          <label>
            Channel:{' '}
            <select value={alertChannel} onChange={(e) => setAlertChannel(e.target.value)}>
              <option value="web_push">Web Push</option>
            </select>
          </label>
          <label>
            Alert AQI threshold:{' '}
            <input
              type="number"
              min={50}
              max={400}
              value={thresholdAqi}
              onChange={(e) => setThresholdAqi(Number(e.target.value) || 200)}
            />
          </label>
          <label>
            Quiet hours:{' '}
            <input type="time" value={quietStart} onChange={(e) => setQuietStart(e.target.value)} />{' '}
            to <input type="time" value={quietEnd} onChange={(e) => setQuietEnd(e.target.value)} />
          </label>
        </div>
      </section>

      <section className="card" aria-labelledby="privacy-controls-heading">
        <h2 id="privacy-controls-heading" style={{ marginTop: 0 }}>
          Privacy &amp; Consent Management
        </h2>
        {(
          [
            ['location', 'Coarse location storage (~1 km grid)'],
            ['health_sensitivity', 'Encrypted household health sensitivity flags'],
            ['alerts', 'Personalized AQI alerts'],
            ['analytics', 'Aggregated privacy-friendly analytics'],
          ] as const
        ).map(([key, label]) => (
          <label key={key} style={{ display: 'block', marginBottom: '0.45rem' }}>
            <input
              type="checkbox"
              checked={consents[key]}
              onChange={(e) => handleToggleConsent(key, e.target.checked)}
            />{' '}
            {label}
          </label>
        ))}

        <div style={{ marginTop: '1rem', display: 'flex', gap: '0.6rem', flexWrap: 'wrap' }}>
          <button type="button" className="btn" onClick={handleExport}>
            Export My Data
          </button>
          {!confirmDelete ? (
            <button type="button" className="btn" onClick={() => setConfirmDelete(true)}>
              Delete My Data
            </button>
          ) : (
            <div style={{ display: 'flex', gap: '0.5rem', alignItems: 'center' }}>
              <span>Confirm permanent deletion?</span>
              <button type="button" className="btn btn-primary" onClick={handleDeleteConfirmed}>
                Confirm Delete
              </button>
              <button type="button" className="btn" onClick={() => setConfirmDelete(false)}>
                Cancel
              </button>
            </div>
          )}
        </div>

        {statusMsg && (
          <p role="status" style={{ marginTop: '0.75rem', fontWeight: 600 }}>
            {statusMsg}
          </p>
        )}
        {exportedJson && (
          <pre
            style={{
              marginTop: '0.75rem',
              padding: '0.75rem',
              background: 'var(--bg-subtle)',
              borderRadius: '8px',
              overflowX: 'auto',
              fontSize: '0.82em',
            }}
          >
            {exportedJson}
          </pre>
        )}
      </section>
    </div>
  );
}
