import { useState } from 'react';
import { t } from '../i18n';
import type { AgeBand, BudgetBand, OnboardingProfile } from '../types/saans';
import { aqiCategoryFromValue, verdictForCategory } from '../utils/ist';
import {
  StepAlerts,
  StepCommuteCook,
  StepEquipmentBudget,
  StepFirstVerdict,
  StepHealthPrivacy,
  StepHousehold,
  StepLanguageText,
  StepLocation,
  StepLocationPrivacy,
  type TextSize,
} from './OnboardingSteps';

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
const GPS_TIMEOUT_MS = 3000;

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
      () => setGpsStatus('Coarse area selected.'),
      () => setGpsStatus(t('gpsDenied')),
      { timeout: GPS_TIMEOUT_MS },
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
        <StepLanguageText
          language={language}
          localTextSize={localTextSize}
          previewFontSize={previewFontSize}
          onLanguageChange={setLanguage}
          onTextSizeSelect={handleTextSizeSelect}
          onNext={() => setStep(2)}
        />
      )}

      {step === 2 && (
        <StepLocation
          city={city}
          pincode={pincode}
          gpsStatus={gpsStatus}
          onGps={handleGps}
          onCityChange={(nextCity, nextPin) => {
            setCity(nextCity);
            setPincode(nextPin);
          }}
          onPincodeChange={setPincode}
          onBack={() => setStep(1)}
          onNext={() => setStep(3)}
        />
      )}

      {step === 3 && (
        <StepHousehold
          householdSize={householdSize}
          ageBand={ageBand}
          respiratory={respiratory}
          pregnant={pregnant}
          cardiac={cardiac}
          onHouseholdSizeChange={setHouseholdSize}
          onAgeBandChange={setAgeBand}
          onRespiratoryChange={setRespiratory}
          onPregnantChange={setPregnant}
          onCardiacChange={setCardiac}
          onBack={() => setStep(2)}
          onSkip={() => {
            setRespiratory(null);
            setPregnant(null);
            setCardiac(null);
            setStep(4);
          }}
          onNext={() => setStep(4)}
        />
      )}

      {step === 4 && (
        <StepCommuteCook
          commuteMode={commuteMode}
          cookingFuel={cookingFuel}
          onCommuteChange={setCommuteMode}
          onCookingChange={setCookingFuel}
          onBack={() => setStep(3)}
          onNext={() => setStep(5)}
        />
      )}

      {step === 5 && (
        <StepEquipmentBudget
          hasPurifier={hasPurifier}
          budgetBand={budgetBand}
          onPurifierChange={setHasPurifier}
          onBudgetChange={setBudgetBand}
          onBack={() => setStep(4)}
          onNext={() => setStep(6)}
        />
      )}

      {step === 6 && (
        <StepAlerts
          wantsAlerts={wantsAlerts}
          onWantsAlertsChange={setWantsAlerts}
          onBack={() => setStep(5)}
          onSkip={() => {
            setWantsAlerts(false);
            setStep(7);
          }}
          onNext={() => setStep(7)}
        />
      )}

      {step === 7 && (
        <StepLocationPrivacy
          anonymousOnly={anonymousOnly}
          consentLocation={consentLocation}
          onAnonymousChange={setAnonymousOnly}
          onConsentLocationChange={setConsentLocation}
          onBack={() => setStep(6)}
          onSkip={() => {
            setConsentLocation(false);
            setStep(8);
          }}
          onNext={() => setStep(8)}
        />
      )}

      {step === 8 && (
        <StepHealthPrivacy
          consentHealth={consentHealth}
          onConsentHealthChange={setConsentHealth}
          onBack={() => setStep(7)}
          onSkip={() => {
            setConsentHealth(false);
            setStep(9);
          }}
          onNext={() => setStep(9)}
        />
      )}

      {step === 9 && (
        <StepFirstVerdict
          city={city}
          currentAqi={currentAqi}
          verdictCategory={verdictCategory}
          firstVerdict={firstVerdict}
          anonymousOnly={anonymousOnly}
          onBack={() => setStep(8)}
          onFinish={handleFinish}
        />
      )}
    </section>
  );
}
