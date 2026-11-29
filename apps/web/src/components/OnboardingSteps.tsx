import { CITY_PRESETS } from '../data/fixtures';
import { t } from '../i18n';
import type { AgeBand, BudgetBand } from '../types/saans';

export type TextSize = 'normal' | 'large' | 'xlarge';

interface StepFooterProps {
  onBack?: () => void;
  onSkip?: () => void;
  onContinue: () => void;
  continueLabel?: string;
}

export function StepFooter({
  onBack,
  onSkip,
  onContinue,
  continueLabel = 'Continue',
}: StepFooterProps) {
  return (
    <div className="mt-6 flex items-center justify-between gap-4">
      {onBack ? (
        <button
          type="button"
          onClick={onBack}
          className="min-h-12 cursor-pointer border-0 bg-transparent px-4 text-[15px] font-medium text-ink-2 underline"
        >
          Back
        </button>
      ) : onSkip ? (
        <button
          type="button"
          onClick={onSkip}
          className="min-h-12 cursor-pointer border-0 bg-transparent px-4 text-[15px] font-medium text-ink-2 underline"
        >
          Skip
        </button>
      ) : (
        <span />
      )}
      <div className="flex items-center gap-4">
        {onBack && onSkip && (
          <button
            type="button"
            onClick={onSkip}
            className="min-h-12 cursor-pointer border-0 bg-transparent px-4 text-[15px] font-medium text-ink-2 underline"
          >
            Skip
          </button>
        )}
        <button
          type="button"
          onClick={onContinue}
          className="min-h-12 cursor-pointer border-0 bg-teal px-5 text-[15px] font-bold text-teal-text"
        >
          {continueLabel}
        </button>
      </div>
    </div>
  );
}

export function StepLanguageText({
  language,
  localTextSize,
  previewFontSize,
  onLanguageChange,
  onTextSizeSelect,
  onNext,
}: {
  language: 'en';
  localTextSize: TextSize;
  previewFontSize: string;
  onLanguageChange: (lang: 'en') => void;
  onTextSizeSelect: (size: TextSize) => void;
  onNext: () => void;
}) {
  return (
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
            onChange={(e) => onLanguageChange(e.target.value as 'en')}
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
            onChange={(e) => onTextSizeSelect(e.target.value as TextSize)}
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
      <StepFooter onSkip={onNext} onContinue={onNext} />
    </div>
  );
}

export function StepLocation({
  city,
  pincode,
  gpsStatus,
  onGps,
  onCityChange,
  onPincodeChange,
  onBack,
  onNext,
}: {
  city: string;
  pincode: string;
  gpsStatus: string | null;
  onGps: () => void;
  onCityChange: (nextCity: string, nextPin: string) => void;
  onPincodeChange: (pin: string) => void;
  onBack: () => void;
  onNext: () => void;
}) {
  return (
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
            onClick={onGps}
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
              onCityChange(next, CITY_PRESETS[next]?.pincode ?? '');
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
            onChange={(e) => onPincodeChange(e.target.value)}
            maxLength={6}
            className="min-h-12 border border-rule bg-paper px-3 text-ink"
          />
        </label>
      </div>
      <StepFooter onBack={onBack} onSkip={onNext} onContinue={onNext} />
    </div>
  );
}

export function StepHousehold({
  householdSize,
  ageBand,
  respiratory,
  pregnant,
  cardiac,
  onHouseholdSizeChange,
  onAgeBandChange,
  onRespiratoryChange,
  onPregnantChange,
  onCardiacChange,
  onBack,
  onSkip,
  onNext,
}: {
  householdSize: number;
  ageBand: AgeBand;
  respiratory: boolean | null;
  pregnant: boolean | null;
  cardiac: boolean | null;
  onHouseholdSizeChange: (size: number) => void;
  onAgeBandChange: (band: AgeBand) => void;
  onRespiratoryChange: (val: boolean | null) => void;
  onPregnantChange: (val: boolean | null) => void;
  onCardiacChange: (val: boolean | null) => void;
  onBack: () => void;
  onSkip: () => void;
  onNext: () => void;
}) {
  return (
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
            onChange={(e) => onHouseholdSizeChange(Number(e.target.value) || 1)}
            className="min-h-12 border border-rule bg-paper px-3 text-ink"
          />
        </label>

        <label className="grid gap-1" htmlFor="age-band">
          <span className="text-[15px] font-medium">Primary member age band</span>
          <select
            id="age-band"
            value={ageBand}
            onChange={(e) => onAgeBandChange(e.target.value as AgeBand)}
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
                onChange={(e) => onRespiratoryChange(e.target.checked ? true : null)}
                className="h-5 w-5"
              />
              <span>Respiratory sensitivity</span>
            </label>
            <label className="flex min-h-12 items-center gap-2">
              <input
                type="checkbox"
                checked={pregnant === true}
                onChange={(e) => onPregnantChange(e.target.checked ? true : null)}
                className="h-5 w-5"
              />
              <span>Pregnancy</span>
            </label>
            <label className="flex min-h-12 items-center gap-2">
              <input
                type="checkbox"
                checked={cardiac === true}
                onChange={(e) => onCardiacChange(e.target.checked ? true : null)}
                className="h-5 w-5"
              />
              <span>Cardiac sensitivity</span>
            </label>
          </div>
        </fieldset>
      </div>
      <StepFooter onBack={onBack} onSkip={onSkip} onContinue={onNext} />
    </div>
  );
}

export function StepCommuteCook({
  commuteMode,
  cookingFuel,
  onCommuteChange,
  onCookingChange,
  onBack,
  onNext,
}: {
  commuteMode: string;
  cookingFuel: string;
  onCommuteChange: (mode: string) => void;
  onCookingChange: (fuel: string) => void;
  onBack: () => void;
  onNext: () => void;
}) {
  return (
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
            onChange={(e) => onCommuteChange(e.target.value)}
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
            onChange={(e) => onCookingChange(e.target.value)}
            className="min-h-12 border border-rule bg-paper px-3 text-ink"
          >
            <option value="lpg">LPG</option>
            <option value="png">PNG</option>
            <option value="induction">Electric / Induction</option>
            <option value="biomass">Biomass</option>
          </select>
        </label>
      </div>
      <StepFooter onBack={onBack} onSkip={onNext} onContinue={onNext} />
    </div>
  );
}

export function StepEquipmentBudget({
  hasPurifier,
  budgetBand,
  onPurifierChange,
  onBudgetChange,
  onBack,
  onNext,
}: {
  hasPurifier: boolean;
  budgetBand: BudgetBand;
  onPurifierChange: (val: boolean) => void;
  onBudgetChange: (band: BudgetBand) => void;
  onBack: () => void;
  onNext: () => void;
}) {
  return (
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
            onChange={(e) => onPurifierChange(e.target.checked)}
            className="h-5 w-5"
          />
          <span>Air purifier at home</span>
        </label>

        <label className="grid gap-1" htmlFor="budget-select">
          <span className="text-[15px] font-medium">Budget band for actions</span>
          <select
            id="budget-select"
            value={budgetBand}
            onChange={(e) => onBudgetChange(e.target.value as BudgetBand)}
            className="min-h-12 border border-rule bg-paper px-3 text-ink"
          >
            <option value="free">Free (no-cost actions only)</option>
            <option value="low">Low (masks and simple seals)</option>
            <option value="medium">Medium (HEPA purifier and filters)</option>
          </select>
        </label>
      </div>
      <StepFooter onBack={onBack} onSkip={onNext} onContinue={onNext} />
    </div>
  );
}

export function StepAlerts({
  wantsAlerts,
  onWantsAlertsChange,
  onBack,
  onSkip,
  onNext,
}: {
  wantsAlerts: boolean;
  onWantsAlertsChange: (val: boolean) => void;
  onBack: () => void;
  onSkip: () => void;
  onNext: () => void;
}) {
  return (
    <div>
      <h1
        id="onboarding-heading"
        className="mt-0 mb-2 text-[22px] font-bold md:text-[26px]"
        style={{ fontFamily: 'var(--font-display)' }}
      >
        Air quality alerts
      </h1>
      <p className="mt-0 mb-4 text-[15px] text-ink-2">
        We send at most 3 plain-text alerts per day and pause during quiet hours (10:00 PM to 6:00
        AM IST).
      </p>
      <label className="flex min-h-12 items-center gap-2">
        <input
          type="checkbox"
          checked={wantsAlerts}
          onChange={(e) => onWantsAlertsChange(e.target.checked)}
          className="h-5 w-5"
        />
        <span>Notify me when AQI crosses my household threshold</span>
      </label>
      <StepFooter onBack={onBack} onSkip={onSkip} onContinue={onNext} />
    </div>
  );
}

export function StepLocationPrivacy({
  anonymousOnly,
  consentLocation,
  onAnonymousChange,
  onConsentLocationChange,
  onBack,
  onSkip,
  onNext,
}: {
  anonymousOnly: boolean;
  consentLocation: boolean;
  onAnonymousChange: (val: boolean) => void;
  onConsentLocationChange: (val: boolean) => void;
  onBack: () => void;
  onSkip: () => void;
  onNext: () => void;
}) {
  return (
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
          <strong className="text-ink">What is stored:</strong> Only your selected city or a coarse
          ~1 km area grid. Exact GPS coordinates are never saved.
        </p>
        <p className="m-0">
          <strong className="text-ink">Where:</strong> In this browser by default (anonymous mode).
        </p>
        <p className="m-0">
          <strong className="text-ink">How to delete:</strong> Open More → Settings and Privacy →
          Delete My Data anytime.
        </p>
      </div>

      <div className="mt-4 grid gap-2">
        <label className="flex min-h-12 items-center gap-2">
          <input
            type="checkbox"
            checked={anonymousOnly}
            onChange={(e) => onAnonymousChange(e.target.checked)}
            className="h-5 w-5"
          />
          <span>Stay anonymous on this device (recommended default)</span>
        </label>
        <label className="flex min-h-12 items-center gap-2">
          <input
            type="checkbox"
            checked={consentLocation}
            onChange={(e) => onConsentLocationChange(e.target.checked)}
            className="h-5 w-5"
          />
          <span>{t('consentLocation')}</span>
        </label>
      </div>
      <StepFooter onBack={onBack} onSkip={onSkip} onContinue={onNext} />
    </div>
  );
}

export function StepHealthPrivacy({
  consentHealth,
  onConsentHealthChange,
  onBack,
  onSkip,
  onNext,
}: {
  consentHealth: boolean;
  onConsentHealthChange: (val: boolean) => void;
  onBack: () => void;
  onSkip: () => void;
  onNext: () => void;
}) {
  return (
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
          <strong className="text-ink">Where:</strong> In this browser by default, or encrypted in
          your session if you opt in.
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
          onChange={(e) => onConsentHealthChange(e.target.checked)}
          className="h-5 w-5"
        />
        <span>{t('consentHealth')}</span>
      </label>
      <StepFooter onBack={onBack} onSkip={onSkip} onContinue={onNext} />
    </div>
  );
}

export function StepFirstVerdict({
  city,
  currentAqi,
  verdictCategory,
  firstVerdict,
  anonymousOnly,
  onBack,
  onFinish,
}: {
  city: string;
  currentAqi: number;
  verdictCategory: string;
  firstVerdict: string;
  anonymousOnly: boolean;
  onBack: () => void;
  onFinish: () => void;
}) {
  return (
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
      <StepFooter onBack={onBack} onContinue={onFinish} continueLabel={t('finishSetup')} />
    </div>
  );
}
