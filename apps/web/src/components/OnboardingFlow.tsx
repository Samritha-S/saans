import { useState } from 'react';
import { CITY_PRESETS } from '../data/fixtures';
import { t } from '../i18n';
import type { AgeBand, BudgetBand, OnboardingProfile } from '../types/airwise';

interface OnboardingFlowProps {
  initial: OnboardingProfile;
  onComplete: (profile: OnboardingProfile) => void;
}

export function OnboardingFlow({ initial, onComplete }: OnboardingFlowProps) {
  const [step, setStep] = useState<1 | 2 | 3 | 4>(1);
  const [city, setCity] = useState(initial.city);
  const [pincode, setPincode] = useState(initial.pincode);
  const [gpsStatus, setGpsStatus] = useState<string | null>(null);

  const [householdSize, setHouseholdSize] = useState(initial.householdSize);
  const [ageBand, setAgeBand] = useState<AgeBand>(initial.members[0]?.ageBand ?? '18-59');
  const [respiratory, setRespiratory] = useState<boolean | null>(null);
  const [pregnant, setPregnant] = useState<boolean | null>(null);
  const [cardiac, setCardiac] = useState<boolean | null>(null);

  const [commuteMode, setCommuteMode] = useState(initial.commuteMode);
  const [cookingFuel, setCookingFuel] = useState(initial.cookingFuel);
  const [hasPurifier, setHasPurifier] = useState(initial.hasPurifier);
  const [budgetBand, setBudgetBand] = useState<BudgetBand>(initial.budgetBand);

  const [anonymousOnly, setAnonymousOnly] = useState(initial.anonymousOnly);
  const [consentLocation, setConsentLocation] = useState(initial.consentLocation);
  const [consentHealth, setConsentHealth] = useState(initial.consentHealth);

  function handleGps() {
    if (!navigator.geolocation) {
      setGpsStatus(t('gpsDenied'));
      return;
    }
    navigator.geolocation.getCurrentPosition(
      () => {
        setGpsStatus('Location detected — coarse area selected.');
      },
      () => {
        setGpsStatus(t('gpsDenied'));
      },
      { timeout: 3000 },
    );
  }

  function handleFinish() {
    const elevated =
      ageBand === '0-5' ||
      ageBand === '6-12' ||
      ageBand === '60+' ||
      respiratory === true ||
      pregnant === true ||
      cardiac === true;

    onComplete({
      city,
      pincode,
      anonymousOnly,
      consentLocation,
      consentHealth,
      householdSize,
      members: [{ ageBand, respiratory, pregnant, cardiac }],
      commuteMode,
      cookingFuel,
      hasPurifier,
      budgetBand,
      sensitivityLevel: elevated ? 'elevated' : 'general',
    });
  }

  return (
    <section className="card" aria-labelledby="onboarding-heading">
      <h2 id="onboarding-heading">{t('onboardingTitle')}</h2>

      {step === 1 && (
        <div>
          <h3>{t('stepLocation')}</h3>
          <button type="button" className="btn" onClick={handleGps}>
            {t('useGps')}
          </button>
          {gpsStatus && <p>{gpsStatus}</p>}
          <div style={{ marginTop: '0.75rem' }}>
            <label htmlFor="city-select">City: </label>
            <select
              id="city-select"
              value={city}
              onChange={(e) => {
                const next = e.target.value;
                setCity(next);
                setPincode(CITY_PRESETS[next]?.pincode ?? '');
              }}
            >
              <option value="Delhi">Delhi</option>
              <option value="Lucknow">Lucknow</option>
              <option value="Salem">Salem</option>
            </select>
          </div>
          <div style={{ marginTop: '0.5rem' }}>
            <label htmlFor="pin-input">PIN code: </label>
            <input
              id="pin-input"
              value={pincode}
              onChange={(e) => setPincode(e.target.value)}
              maxLength={6}
            />
          </div>
          <div style={{ marginTop: '1rem' }}>
            <button type="button" className="btn btn-primary" onClick={() => setStep(2)}>
              Next
            </button>
          </div>
        </div>
      )}

      {step === 2 && (
        <div>
          <h3>{t('stepHousehold')}</h3>
          <p style={{ fontSize: '0.9em', color: 'var(--text-muted)' }}>
            Age bands only (no names or dates of birth). Every health sensitivity field is optional.
          </p>
          <div>
            <label htmlFor="hh-size">Household size: </label>
            <input
              id="hh-size"
              type="number"
              min={1}
              max={20}
              value={householdSize}
              onChange={(e) => setHouseholdSize(Number(e.target.value) || 1)}
            />
          </div>
          <div style={{ marginTop: '0.5rem' }}>
            <label htmlFor="age-band">Primary member age band: </label>
            <select
              id="age-band"
              value={ageBand}
              onChange={(e) => setAgeBand(e.target.value as AgeBand)}
            >
              <option value="0-5">0-5</option>
              <option value="6-12">6-12</option>
              <option value="13-17">13-17</option>
              <option value="18-59">18-59</option>
              <option value="60+">60+</option>
            </select>
          </div>

          <fieldset style={{ marginTop: '0.75rem', borderRadius: '8px' }}>
            <legend>Optional sensitivity flags</legend>
            <div style={{ display: 'flex', gap: '0.5rem', alignItems: 'center' }}>
              <label>
                <input
                  type="checkbox"
                  checked={respiratory === true}
                  onChange={(e) => setRespiratory(e.target.checked)}
                />{' '}
                Respiratory sensitivity
              </label>
              <button type="button" className="btn" onClick={() => setRespiratory(null)}>
                {t('skipLabel')}
              </button>
            </div>
            <div
              style={{ display: 'flex', gap: '0.5rem', alignItems: 'center', marginTop: '0.4rem' }}
            >
              <label>
                <input
                  type="checkbox"
                  checked={pregnant === true}
                  onChange={(e) => setPregnant(e.target.checked)}
                />{' '}
                Pregnancy
              </label>
              <button type="button" className="btn" onClick={() => setPregnant(null)}>
                {t('skipLabel')}
              </button>
            </div>
            <div
              style={{ display: 'flex', gap: '0.5rem', alignItems: 'center', marginTop: '0.4rem' }}
            >
              <label>
                <input
                  type="checkbox"
                  checked={cardiac === true}
                  onChange={(e) => setCardiac(e.target.checked)}
                />{' '}
                Cardiac sensitivity
              </label>
              <button type="button" className="btn" onClick={() => setCardiac(null)}>
                {t('skipLabel')}
              </button>
            </div>
          </fieldset>

          <div style={{ marginTop: '1rem', display: 'flex', gap: '0.5rem' }}>
            <button type="button" className="btn" onClick={() => setStep(1)}>
              Back
            </button>
            <button type="button" className="btn btn-primary" onClick={() => setStep(3)}>
              Next
            </button>
          </div>
        </div>
      )}

      {step === 3 && (
        <div>
          <h3>{t('stepLifestyle')}</h3>
          <div>
            <label htmlFor="commute-select">Commute: </label>
            <select
              id="commute-select"
              value={commuteMode}
              onChange={(e) => setCommuteMode(e.target.value)}
            >
              <option value="two_wheeler">Two-wheeler</option>
              <option value="petrol_car">Petrol car</option>
              <option value="bus">Bus</option>
              <option value="metro">Metro</option>
              <option value="walking">Walking / WFH</option>
            </select>
          </div>
          <div style={{ marginTop: '0.5rem' }}>
            <label htmlFor="cooking-select">Cooking fuel: </label>
            <select
              id="cooking-select"
              value={cookingFuel}
              onChange={(e) => setCookingFuel(e.target.value)}
            >
              <option value="lpg">LPG</option>
              <option value="png">PNG</option>
              <option value="induction">Electric / Induction</option>
              <option value="biomass">Biomass</option>
            </select>
          </div>
          <div style={{ marginTop: '0.5rem' }}>
            <label>
              <input
                type="checkbox"
                checked={hasPurifier}
                onChange={(e) => setHasPurifier(e.target.checked)}
              />{' '}
              Air purifier at home
            </label>
          </div>
          <div style={{ marginTop: '0.5rem' }}>
            <label htmlFor="budget-select">Budget band: </label>
            <select
              id="budget-select"
              value={budgetBand}
              onChange={(e) => setBudgetBand(e.target.value as BudgetBand)}
            >
              <option value="free">Free</option>
              <option value="low">Low</option>
              <option value="medium">Medium</option>
            </select>
          </div>
          <div style={{ marginTop: '1rem', display: 'flex', gap: '0.5rem' }}>
            <button type="button" className="btn" onClick={() => setStep(2)}>
              Back
            </button>
            <button type="button" className="btn btn-primary" onClick={() => setStep(4)}>
              Next
            </button>
          </div>
        </div>
      )}

      {step === 4 && (
        <div>
          <h3>{t('stepConsent')}</h3>
          <label style={{ display: 'block', marginBottom: '0.5rem' }}>
            <input
              type="checkbox"
              checked={anonymousOnly}
              onChange={(e) => setAnonymousOnly(e.target.checked)}
            />{' '}
            {t('anonymousModeLabel')}
          </label>
          <label style={{ display: 'block', marginBottom: '0.5rem' }}>
            <input
              type="checkbox"
              checked={consentLocation}
              onChange={(e) => setConsentLocation(e.target.checked)}
            />{' '}
            {t('consentLocation')}
          </label>
          <label style={{ display: 'block', marginBottom: '0.5rem' }}>
            <input
              type="checkbox"
              checked={consentHealth}
              onChange={(e) => setConsentHealth(e.target.checked)}
            />{' '}
            {t('consentHealth')}
          </label>
          <div style={{ marginTop: '1rem', display: 'flex', gap: '0.5rem' }}>
            <button type="button" className="btn" onClick={() => setStep(3)}>
              Back
            </button>
            <button type="button" className="btn btn-primary" onClick={handleFinish}>
              {t('finishSetup')}
            </button>
          </div>
        </div>
      )}
    </section>
  );
}
