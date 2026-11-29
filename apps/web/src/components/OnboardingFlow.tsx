import { useState } from 'react';
import { CITY_PRESETS } from '../data/fixtures';
import { t } from '../i18n';
import type { AgeBand, BudgetBand, OnboardingProfile } from '../types/airwise';
import { aqiCategoryFromValue, verdictForCategory } from '../utils/ist';

type TextSize = 'normal' | 'large' | 'xlarge';

interface OnboardingFlowProps {
  initial: OnboardingProfile;
  textSize?: TextSize;
  onTextSizeChange?: (size: TextSize) => void;
  currentAqi?: number;
  bestWindowText?: string | null;
  onSkip?: () => void;
  onComplete: (profile: OnboardingProfile) => void;
}

const TOTAL_STEPS = 9;

export function OnboardingFlow({
  initial,
  textSize: externalTextSize = 'normal',
  onTextSizeChange,
  currentAqi = 240,
  bestWindowText = null,
  onSkip,
  onComplete,
}: OnboardingFlowProps) {
  const [step, setStep] = useState<number>(1);
  const [language, setLanguage] = useState<'en'>('en');
  const [localTextSize, setLocalTextSize] = useState<TextSize>(externalTextSize);

  const [city, setCity] = useState(initial.city);
  const [pincode, setPincode] = useState(initial.pincode);
  const [gpsStatus, setGpsStatus] = useState<string | null>(null);

  const [householdSize, setHouseholdSize] = useState(initial.householdSize);
  const [ageBand, setAgeBand] = useState<AgeBand>(initial.members[0]?.ageBand ?? '18-59');
  const [respiratory, setRespiratory] = useState<boolean | null>(
    initial.members[0]?.respiratory ?? null,
  );
  const [pregnant, setPregnant] = useState<boolean | null>(initial.members[0]?.pregnant ?? null);
  const [cardiac, setCardiac] = useState<boolean | null>(initial.members[0]?.cardiac ?? null);

  const [commuteMode, setCommuteMode] = useState(initial.commuteMode);
  const [cookingFuel, setCookingFuel] = useState(initial.cookingFuel);
  const [hasPurifier, setHasPurifier] = useState(initial.hasPurifier);
  const [budgetBand, setBudgetBand] = useState<BudgetBand>(initial.budgetBand);

  const [wantsAlerts, setWantsAlerts] = useState(false);
  const [anonymousOnly, setAnonymousOnly] = useState(initial.anonymousOnly);
  const [consentLocation, setConsentLocation] = useState(initial.consentLocation);
  const [consentHealth, setConsentHealth] = useState(initial.consentHealth);

  function handleTextSizeSelect(next: TextSize) {
    setLocalTextSize(next);
    onTextSizeChange?.(next);
  }

  function handleGps() {
    if (!navigator.geolocation) {
      setGpsStatus(t('gpsDenied'));
      return;
    }
    navigator.geolocation.getCurrentPosition(
      () => {
        setGpsStatus('Coarse area selected.');
      },
      () => {
        setGpsStatus(t('gpsDenied'));
      },
      { timeout: 3000 },
    );
  }

  const elevated =
    ageBand === '0-5' ||
    ageBand === '6-12' ||
    ageBand === '60+' ||
    respiratory === true ||
    pregnant === true ||
    cardiac === true;

  function handleFinish() {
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

  const previewFontSize =
    localTextSize === 'xlarge' ? '22px' : localTextSize === 'large' ? '20px' : '18px';
  const verdictCategory = aqiCategoryFromValue(currentAqi);
  const firstVerdict = verdictForCategory(verdictCategory, bestWindowText, elevated);

  const progressPct = Math.round((step / TOTAL_STEPS) * 100);

  return (
    <section aria-labelledby="onboarding-heading" className="py-2">
      <div
        role="progressbar"
        aria-valuenow={step}
        aria-valuemin={1}
        aria-valuemax={TOTAL_STEPS}
        aria-label={`Step ${step} of ${TOTAL_STEPS}`}
        className="mb-4 h-[2px] w-full bg-rule"
      >
        <div className="h-full bg-teal" style={{ width: `${progressPct}%` }} />
      </div>

      <div className="mb-1 flex items-center justify-between gap-2">
        <p className="m-0 text-[13px] text-ink-2">
          Step {step} of {TOTAL_STEPS}
        </p>
        {onSkip && (
          <button
            type="button"
            onClick={onSkip}
            className="min-h-10 cursor-pointer border-0 bg-transparent px-2 text-[14px] font-medium text-ink-2 underline"
          >
            Skip setup for now
          </button>
        )}
      </div>

      {step === 1 && (
        <div>
          <h1
            id="onboarding-heading"
            className="mt-0 mb-3 text-[22px] font-bold md:text-[26px]"
            style={{ fontFamily: 'var(--font-display)' }}
          >
            Language and text size
          </h1>
          <div className="grid gap-4">
            <label className="grid gap-1">
              <span className="text-[15px] font-medium">Language</span>
              <select
                aria-label="Language"
                value={language}
                onChange={(e) => setLanguage(e.target.value as 'en')}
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

            <label className="grid gap-1">
              <span className="text-[15px] font-medium">Text size</span>
              <select
                aria-label="Text size"
                value={localTextSize}
                onChange={(e) => handleTextSizeSelect(e.target.value as TextSize)}
                className="min-h-12 border border-rule bg-paper px-3 text-ink"
              >
                <option value="normal">Normal</option>
                <option value="large">Large</option>
                <option value="xlarge">Extra Large</option>
              </select>
            </label>

            <div className="border-t border-b border-rule py-3" aria-label="Text size preview">
              <div className="text-[13px] text-ink-2">Live preview</div>
              <p className="mt-1 mb-0 font-medium text-ink" style={{ fontSize: previewFontSize }}>
                Air quality today: Keep outdoor time short.
              </p>
            </div>
          </div>

          <div className="mt-6 flex items-center justify-between gap-4">
            <button
              type="button"
              onClick={() => setStep(2)}
              className="min-h-12 cursor-pointer border-0 bg-transparent px-4 text-[15px] font-medium text-ink-2 underline"
            >
              Skip
            </button>
            <button
              type="button"
              onClick={() => setStep(2)}
              className="min-h-12 cursor-pointer border-0 bg-teal px-5 text-[15px] font-bold text-teal-text"
            >
              Continue
            </button>
          </div>
        </div>
      )}

      {step === 2 && (
        <div>
          <h1
            id="onboarding-heading"
            className="mt-0 mb-3 text-[22px] font-bold md:text-[26px]"
            style={{ fontFamily: 'var(--font-display)' }}
          >
            {t('stepLocation')}
          </h1>
          <div className="grid gap-4">
            <div>
              <button
                type="button"
                onClick={handleGps}
                className="min-h-12 cursor-pointer border border-rule bg-paper px-4 text-[15px] font-medium text-ink"
              >
                {t('useGps')}
              </button>
              {gpsStatus && <p className="mt-2 mb-0 text-[15px] text-ink-2">{gpsStatus}</p>}
            </div>

            <label className="grid gap-1" htmlFor="city-select">
              <span className="text-[15px] font-medium">City</span>
              <select
                id="city-select"
                value={city}
                onChange={(e) => {
                  const next = e.target.value;
                  setCity(next);
                  setPincode(CITY_PRESETS[next]?.pincode ?? '');
                }}
                className="min-h-12 border border-rule bg-paper px-3 text-ink"
              >
                <option value="Delhi">Delhi</option>
                <option value="Lucknow">Lucknow</option>
                <option value="Salem">Salem</option>
              </select>
            </label>

            <label className="grid gap-1" htmlFor="pin-input">
              <span className="text-[15px] font-medium">PIN code (optional)</span>
              <input
                id="pin-input"
                value={pincode}
                onChange={(e) => setPincode(e.target.value)}
                maxLength={6}
                className="min-h-12 border border-rule bg-paper px-3 text-ink"
              />
            </label>
          </div>

          <div className="mt-6 flex items-center justify-between gap-4">
            <button
              type="button"
              onClick={() => setStep(1)}
              className="min-h-12 cursor-pointer border-0 bg-transparent px-4 text-[15px] font-medium text-ink-2 underline"
            >
              Back
            </button>
            <div className="flex items-center gap-4">
              <button
                type="button"
                onClick={() => setStep(3)}
                className="min-h-12 cursor-pointer border-0 bg-transparent px-4 text-[15px] font-medium text-ink-2 underline"
              >
                Skip
              </button>
              <button
                type="button"
                onClick={() => setStep(3)}
                className="min-h-12 cursor-pointer border-0 bg-teal px-5 text-[15px] font-bold text-teal-text"
              >
                Continue
              </button>
            </div>
          </div>
        </div>
      )}

      {step === 3 && (
        <div>
          <h1
            id="onboarding-heading"
            className="mt-0 mb-2 text-[22px] font-bold md:text-[26px]"
            style={{ fontFamily: 'var(--font-display)' }}
          >
            {t('stepHousehold')}
          </h1>
          <p className="mt-0 mb-4 text-[15px] text-ink-2">
            Age bands only (no names or dates of birth). Health sensitivity questions are optional.
          </p>

          <div className="grid gap-4">
            <label className="grid gap-1" htmlFor="hh-size">
              <span className="text-[15px] font-medium">Household size</span>
              <input
                id="hh-size"
                type="number"
                min={1}
                max={20}
                value={householdSize}
                onChange={(e) => setHouseholdSize(Number(e.target.value) || 1)}
                className="min-h-12 border border-rule bg-paper px-3 text-ink"
              />
            </label>

            <label className="grid gap-1" htmlFor="age-band">
              <span className="text-[15px] font-medium">Primary member age band</span>
              <select
                id="age-band"
                value={ageBand}
                onChange={(e) => setAgeBand(e.target.value as AgeBand)}
                className="min-h-12 border border-rule bg-paper px-3 text-ink"
              >
                <option value="0-5">0-5</option>
                <option value="6-12">6-12</option>
                <option value="13-17">13-17</option>
                <option value="18-59">18-59</option>
                <option value="60+">60+</option>
              </select>
            </label>

            <fieldset className="border border-rule p-3">
              <legend className="px-1 text-[15px] font-medium">Optional sensitivity flags</legend>
              <div className="grid gap-2">
                <label className="flex min-h-12 items-center gap-2">
                  <input
                    type="checkbox"
                    checked={respiratory === true}
                    onChange={(e) => setRespiratory(e.target.checked ? true : null)}
                    className="h-5 w-5"
                  />
                  <span>Respiratory sensitivity</span>
                </label>
                <label className="flex min-h-12 items-center gap-2">
                  <input
                    type="checkbox"
                    checked={pregnant === true}
                    onChange={(e) => setPregnant(e.target.checked ? true : null)}
                    className="h-5 w-5"
                  />
                  <span>Pregnancy</span>
                </label>
                <label className="flex min-h-12 items-center gap-2">
                  <input
                    type="checkbox"
                    checked={cardiac === true}
                    onChange={(e) => setCardiac(e.target.checked ? true : null)}
                    className="h-5 w-5"
                  />
                  <span>Cardiac sensitivity</span>
                </label>
              </div>
            </fieldset>
          </div>

          <div className="mt-6 flex items-center justify-between gap-4">
            <button
              type="button"
              onClick={() => setStep(2)}
              className="min-h-12 cursor-pointer border-0 bg-transparent px-4 text-[15px] font-medium text-ink-2 underline"
            >
              Back
            </button>
            <div className="flex items-center gap-4">
              <button
                type="button"
                onClick={() => {
                  setRespiratory(null);
                  setPregnant(null);
                  setCardiac(null);
                  setStep(4);
                }}
                className="min-h-12 cursor-pointer border-0 bg-transparent px-4 text-[15px] font-medium text-ink-2 underline"
              >
                Skip
              </button>
              <button
                type="button"
                onClick={() => setStep(4)}
                className="min-h-12 cursor-pointer border-0 bg-teal px-5 text-[15px] font-bold text-teal-text"
              >
                Continue
              </button>
            </div>
          </div>
        </div>
      )}

      {step === 4 && (
        <div>
          <h1
            id="onboarding-heading"
            className="mt-0 mb-3 text-[22px] font-bold md:text-[26px]"
            style={{ fontFamily: 'var(--font-display)' }}
          >
            How you travel and cook
          </h1>
          <div className="grid gap-4">
            <label className="grid gap-1" htmlFor="commute-select">
              <span className="text-[15px] font-medium">Usual commute</span>
              <select
                id="commute-select"
                value={commuteMode}
                onChange={(e) => setCommuteMode(e.target.value)}
                className="min-h-12 border border-rule bg-paper px-3 text-ink"
              >
                <option value="two_wheeler">Two-wheeler</option>
                <option value="petrol_car">Petrol car</option>
                <option value="bus">Bus</option>
                <option value="metro">Metro</option>
                <option value="walking">Walking / Work from home</option>
              </select>
            </label>

            <label className="grid gap-1" htmlFor="cooking-select">
              <span className="text-[15px] font-medium">Cooking fuel</span>
              <select
                id="cooking-select"
                value={cookingFuel}
                onChange={(e) => setCookingFuel(e.target.value)}
                className="min-h-12 border border-rule bg-paper px-3 text-ink"
              >
                <option value="lpg">LPG</option>
                <option value="png">PNG</option>
                <option value="induction">Electric / Induction</option>
                <option value="biomass">Biomass</option>
              </select>
            </label>
          </div>

          <div className="mt-6 flex items-center justify-between gap-4">
            <button
              type="button"
              onClick={() => setStep(3)}
              className="min-h-12 cursor-pointer border-0 bg-transparent px-4 text-[15px] font-medium text-ink-2 underline"
            >
              Back
            </button>
            <div className="flex items-center gap-4">
              <button
                type="button"
                onClick={() => setStep(5)}
                className="min-h-12 cursor-pointer border-0 bg-transparent px-4 text-[15px] font-medium text-ink-2 underline"
              >
                Skip
              </button>
              <button
                type="button"
                onClick={() => setStep(5)}
                className="min-h-12 cursor-pointer border-0 bg-teal px-5 text-[15px] font-bold text-teal-text"
              >
                Continue
              </button>
            </div>
          </div>
        </div>
      )}

      {step === 5 && (
        <div>
          <h1
            id="onboarding-heading"
            className="mt-0 mb-3 text-[22px] font-bold md:text-[26px]"
            style={{ fontFamily: 'var(--font-display)' }}
          >
            Home equipment and budget
          </h1>
          <div className="grid gap-4">
            <label className="flex min-h-12 items-center gap-2">
              <input
                type="checkbox"
                checked={hasPurifier}
                onChange={(e) => setHasPurifier(e.target.checked)}
                className="h-5 w-5"
              />
              <span>Air purifier at home</span>
            </label>

            <label className="grid gap-1" htmlFor="budget-select">
              <span className="text-[15px] font-medium">Budget band for actions</span>
              <select
                id="budget-select"
                value={budgetBand}
                onChange={(e) => setBudgetBand(e.target.value as BudgetBand)}
                className="min-h-12 border border-rule bg-paper px-3 text-ink"
              >
                <option value="free">Free (no-cost actions only)</option>
                <option value="low">Low (masks and simple seals)</option>
                <option value="medium">Medium (HEPA purifier and filters)</option>
              </select>
            </label>
          </div>

          <div className="mt-6 flex items-center justify-between gap-4">
            <button
              type="button"
              onClick={() => setStep(4)}
              className="min-h-12 cursor-pointer border-0 bg-transparent px-4 text-[15px] font-medium text-ink-2 underline"
            >
              Back
            </button>
            <div className="flex items-center gap-4">
              <button
                type="button"
                onClick={() => setStep(6)}
                className="min-h-12 cursor-pointer border-0 bg-transparent px-4 text-[15px] font-medium text-ink-2 underline"
              >
                Skip
              </button>
              <button
                type="button"
                onClick={() => setStep(6)}
                className="min-h-12 cursor-pointer border-0 bg-teal px-5 text-[15px] font-bold text-teal-text"
              >
                Continue
              </button>
            </div>
          </div>
        </div>
      )}

      {step === 6 && (
        <div>
          <h1
            id="onboarding-heading"
            className="mt-0 mb-2 text-[22px] font-bold md:text-[26px]"
            style={{ fontFamily: 'var(--font-display)' }}
          >
            Air quality alerts
          </h1>
          <p className="mt-0 mb-4 text-[15px] text-ink-2">
            We send at most 3 plain-text alerts per day and pause during quiet hours (10:00 PM to
            6:00 AM IST).
          </p>
          <label className="flex min-h-12 items-center gap-2">
            <input
              type="checkbox"
              checked={wantsAlerts}
              onChange={(e) => setWantsAlerts(e.target.checked)}
              className="h-5 w-5"
            />
            <span>Notify me when AQI crosses my household threshold</span>
          </label>

          <div className="mt-6 flex items-center justify-between gap-4">
            <button
              type="button"
              onClick={() => setStep(5)}
              className="min-h-12 cursor-pointer border-0 bg-transparent px-4 text-[15px] font-medium text-ink-2 underline"
            >
              Back
            </button>
            <div className="flex items-center gap-4">
              <button
                type="button"
                onClick={() => {
                  setWantsAlerts(false);
                  setStep(7);
                }}
                className="min-h-12 cursor-pointer border-0 bg-transparent px-4 text-[15px] font-medium text-ink-2 underline"
              >
                Skip
              </button>
              <button
                type="button"
                onClick={() => setStep(7)}
                className="min-h-12 cursor-pointer border-0 bg-teal px-5 text-[15px] font-bold text-teal-text"
              >
                Continue
              </button>
            </div>
          </div>
        </div>
      )}

      {step === 7 && (
        <div>
          <h1
            id="onboarding-heading"
            className="mt-0 mb-2 text-[22px] font-bold md:text-[26px]"
            style={{ fontFamily: 'var(--font-display)' }}
          >
            Location privacy
          </h1>
          <div className="grid gap-2 border-t border-b border-rule py-3 text-[15px] text-ink-2">
            <p className="m-0">
              <strong className="text-ink">What is stored:</strong> Only your selected city or a
              coarse ~1 km area grid. Exact GPS coordinates are never saved.
            </p>
            <p className="m-0">
              <strong className="text-ink">Where:</strong> In this browser by default (anonymous
              mode).
            </p>
            <p className="m-0">
              <strong className="text-ink">How to delete:</strong> Open More → Settings and Privacy
              → Delete My Data anytime.
            </p>
          </div>

          <div className="mt-4 grid gap-2">
            <label className="flex min-h-12 items-center gap-2">
              <input
                type="checkbox"
                checked={anonymousOnly}
                onChange={(e) => setAnonymousOnly(e.target.checked)}
                className="h-5 w-5"
              />
              <span>Stay anonymous on this device (recommended default)</span>
            </label>
            <label className="flex min-h-12 items-center gap-2">
              <input
                type="checkbox"
                checked={consentLocation}
                onChange={(e) => setConsentLocation(e.target.checked)}
                className="h-5 w-5"
              />
              <span>{t('consentLocation')}</span>
            </label>
          </div>

          <div className="mt-6 flex items-center justify-between gap-4">
            <button
              type="button"
              onClick={() => setStep(6)}
              className="min-h-12 cursor-pointer border-0 bg-transparent px-4 text-[15px] font-medium text-ink-2 underline"
            >
              Back
            </button>
            <div className="flex items-center gap-4">
              <button
                type="button"
                onClick={() => {
                  setConsentLocation(false);
                  setStep(8);
                }}
                className="min-h-12 cursor-pointer border-0 bg-transparent px-4 text-[15px] font-medium text-ink-2 underline"
              >
                Skip
              </button>
              <button
                type="button"
                onClick={() => setStep(8)}
                className="min-h-12 cursor-pointer border-0 bg-teal px-5 text-[15px] font-bold text-teal-text"
              >
                Continue
              </button>
            </div>
          </div>
        </div>
      )}

      {step === 8 && (
        <div>
          <h1
            id="onboarding-heading"
            className="mt-0 mb-2 text-[22px] font-bold md:text-[26px]"
            style={{ fontFamily: 'var(--font-display)' }}
          >
            Health sensitivity privacy
          </h1>
          <div className="grid gap-2 border-t border-b border-rule py-3 text-[15px] text-ink-2">
            <p className="m-0">
              <strong className="text-ink">What is stored:</strong> Only age bands and optional
              sensitivity flags. No names or medical records.
            </p>
            <p className="m-0">
              <strong className="text-ink">Where:</strong> In this browser by default, or encrypted
              in your session if you opt in.
            </p>
            <p className="m-0">
              <strong className="text-ink">How to delete:</strong> Withdraw consent or use Delete My
              Data in Settings anytime.
            </p>
          </div>

          <label className="mt-4 flex min-h-12 items-center gap-2">
            <input
              type="checkbox"
              checked={consentHealth}
              onChange={(e) => setConsentHealth(e.target.checked)}
              className="h-5 w-5"
            />
            <span>{t('consentHealth')}</span>
          </label>

          <div className="mt-6 flex items-center justify-between gap-4">
            <button
              type="button"
              onClick={() => setStep(7)}
              className="min-h-12 cursor-pointer border-0 bg-transparent px-4 text-[15px] font-medium text-ink-2 underline"
            >
              Back
            </button>
            <div className="flex items-center gap-4">
              <button
                type="button"
                onClick={() => {
                  setConsentHealth(false);
                  setStep(9);
                }}
                className="min-h-12 cursor-pointer border-0 bg-transparent px-4 text-[15px] font-medium text-ink-2 underline"
              >
                Skip
              </button>
              <button
                type="button"
                onClick={() => setStep(9)}
                className="min-h-12 cursor-pointer border-0 bg-teal px-5 text-[15px] font-bold text-teal-text"
              >
                Continue
              </button>
            </div>
          </div>
        </div>
      )}

      {step === 9 && (
        <div>
          <h1
            id="onboarding-heading"
            className="mt-0 mb-3 text-[22px] font-bold md:text-[26px]"
            style={{ fontFamily: 'var(--font-display)' }}
          >
            Your first verdict for {city}
          </h1>
          <div className="border-t border-b border-rule py-4">
            <div className="tabular-nums text-[44px] font-bold leading-none text-ink">
              AQI {currentAqi}
            </div>
            <div className="mt-1 text-[17px] font-bold text-ink">{verdictCategory}</div>
            <p className="mt-3 mb-0 text-[18px] font-medium text-ink">{firstVerdict}</p>
            <p className="mt-2 mb-0 text-[15px] text-ink-2">
              {anonymousOnly ? 'Anonymous mode on this device.' : 'Session preferences saved.'}
            </p>
          </div>

          <div className="mt-6 flex items-center justify-between gap-4">
            <button
              type="button"
              onClick={() => setStep(8)}
              className="min-h-12 cursor-pointer border-0 bg-transparent px-4 text-[15px] font-medium text-ink-2 underline"
            >
              Back
            </button>
            <button
              type="button"
              onClick={handleFinish}
              className="min-h-12 cursor-pointer border-0 bg-teal px-5 text-[15px] font-bold text-teal-text"
            >
              {t('finishSetup')}
            </button>
          </div>
        </div>
      )}
    </section>
  );
}
