import { afterEach, describe, expect, it, vi } from 'vitest';
import { cleanup, fireEvent, render, screen } from '@testing-library/react';
import type { OnboardingProfile } from '../types/airwise';
import { MoreScreen } from './MoreScreen';
import { OnboardingFlow } from './OnboardingFlow';
import { SettingsScreen } from './SettingsScreen';
import { Hero } from './ui/Hero';

afterEach(() => {
  cleanup();
  localStorage.clear();
  vi.unstubAllGlobals();
});

const SAMPLE_PROFILE: OnboardingProfile = {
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

describe('Phase U4 screens', () => {
  it('OnboardingFlow walks one question per screen with progress rule, live preview, consents, and first verdict', () => {
    const onComplete = vi.fn();
    render(
      <OnboardingFlow
        initial={SAMPLE_PROFILE}
        currentAqi={310}
        bestWindowText="3:00 PM to 5:00 PM"
        onComplete={onComplete}
      />,
    );

    expect(screen.getByRole('progressbar')).toBeTruthy();
    expect(screen.getByLabelText('Text size preview')).toBeTruthy();
    fireEvent.change(screen.getByRole('combobox', { name: /Text size/i }), {
      target: { value: 'large' },
    });
    expect(screen.getByText(/Air quality today: Keep outdoor time short\./i)).toBeTruthy();

    // Advance through steps 1..8
    for (let s = 1; s <= 6; s++) {
      fireEvent.click(screen.getByRole('button', { name: /Continue/i }));
    }
    // Step 7: Location privacy (anonymous default)
    expect(screen.getByRole('heading', { name: /Location privacy/i })).toBeTruthy();
    expect(screen.getByText(/coarse ~1 km area grid/i)).toBeTruthy();
    fireEvent.click(screen.getByRole('button', { name: /Skip/i }));

    // Step 8: Health sensitivity privacy
    expect(screen.getByRole('heading', { name: /Health sensitivity privacy/i })).toBeTruthy();
    expect(screen.getByText(/No names or medical records/i)).toBeTruthy();
    fireEvent.click(screen.getByRole('button', { name: /Continue/i }));

    // Step 9: First real verdict
    expect(screen.getByText(/AQI 310/i)).toBeTruthy();
    expect(screen.getByText(/Very Poor/i)).toBeTruthy();
    fireEvent.click(screen.getByRole('button', { name: /Save & View Dashboard/i }));
    expect(onComplete).toHaveBeenCalledTimes(1);
  });

  it('MoreScreen lists all U4 items including Simple mode, About this data, and Help', () => {
    const onToggleSimple = vi.fn();
    render(
      <MoreScreen
        textSize="normal"
        highContrast={false}
        simpleMode={false}
        onTextSizeChange={vi.fn()}
        onToggleHighContrast={vi.fn()}
        onToggleSimpleMode={onToggleSimple}
        onNavigateSubView={vi.fn()}
      />,
    );

    expect(screen.getByRole('button', { name: /Indoor/i })).toBeTruthy();
    expect(screen.getByRole('button', { name: /Alerts/i })).toBeTruthy();
    expect(screen.getByRole('button', { name: /Settings and Privacy/i })).toBeTruthy();
    expect(screen.getByRole('combobox', { name: /Language/i })).toBeTruthy();
    expect(screen.getByRole('combobox', { name: /Text size/i })).toBeTruthy();
    expect(screen.getByRole('button', { name: /High contrast/i })).toBeTruthy();
    fireEvent.click(screen.getByRole('button', { name: /Simple mode/i }));
    expect(onToggleSimple).toHaveBeenCalledTimes(1);
    expect(screen.getByRole('button', { name: /About this data/i })).toBeTruthy();
    expect(screen.getByRole('button', { name: /Help/i })).toBeTruthy();
  });

  it('SettingsScreen handles consent withdrawal, threshold in words, and delete confirmation', async () => {
    vi.stubGlobal(
      'fetch',
      vi.fn(async () => new Response(JSON.stringify({ status: 'ok' }), { status: 200 })),
    );

    render(<SettingsScreen profile={SAMPLE_PROFILE} onProfileChange={vi.fn()} />);

    expect(screen.getByText(/Poor \(AQI 200\)/i)).toBeTruthy();

    const locCheckbox = screen.getByRole('checkbox', { name: /Coarse location storage/i });
    fireEvent.click(locCheckbox);
    expect(await screen.findByText(/Consent granted for location/i)).toBeTruthy();
    fireEvent.click(locCheckbox);
    expect(
      await screen.findByText(/Consent withdrawn for location; covered data removed\./i),
    ).toBeTruthy();

    fireEvent.click(screen.getByRole('button', { name: /Delete My Data/i }));
    expect(
      screen.getByText(/permanently remove your household profile, sensitivity flags/i),
    ).toBeTruthy();
    fireEvent.click(screen.getByRole('button', { name: /Confirm Delete/i }));
    expect(await screen.findByText(/All user data permanently deleted\./i)).toBeTruthy();
  });

  it('Hero shows plain fallback when Web Speech is unsupported', () => {
    render(
      <Hero
        aqi={220}
        category="Poor"
        verdict="Keep outdoor time short."
        isEstimated={false}
        simpleMode={true}
      />,
    );
    fireEvent.click(screen.getByRole('button', { name: /Listen to verdict/i }));
    expect(screen.getByText(/Read-aloud is not supported in this browser\./i)).toBeTruthy();
  });
});
