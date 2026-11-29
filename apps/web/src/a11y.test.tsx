import axe from 'axe-core';
import { afterEach, describe, expect, it, vi } from 'vitest';
import { cleanup, fireEvent, render, screen } from '@testing-library/react';
import { App } from './App';
import { ChatScreen } from './components/ChatScreen';
import { CommunityScreen } from './components/CommunityScreen';
import { ImpactScreen } from './components/ImpactScreen';
import { IndoorScreen } from './components/IndoorScreen';
import { MoreScreen } from './components/MoreScreen';
import { OnboardingFlow } from './components/OnboardingFlow';
import { PlanScreen } from './components/PlanScreen';
import { SettingsScreen } from './components/SettingsScreen';
import { FIXTURE_AIR, makeFixtureForecast } from './data/fixtures';
import type { OnboardingProfile } from './types/saans';

async function expectNoAxeViolations(container: HTMLElement) {
  const results = await axe.run(container, {
    rules: {
      // jsdom does not compute CSS layout/color contrast reliably
      'color-contrast': { enabled: false },
    },
  });
  expect(results.violations).toEqual([]);
}

afterEach(() => {
  cleanup();
  localStorage.clear();
  vi.unstubAllGlobals();
});

describe('Accessibility and Offline PWA', () => {
  it('passes automated axe accessibility checks on App, IndoorScreen, and ChatScreen', async () => {
    vi.stubGlobal(
      'fetch',
      vi.fn(async (input: RequestInfo | URL) => {
        const url = String(input);
        if (url.includes('/v1/air/current')) {
          return new Response(JSON.stringify(FIXTURE_AIR.Delhi), { status: 200 });
        }
        if (url.includes('/v1/air/forecast')) {
          return new Response(JSON.stringify(makeFixtureForecast('Delhi')), { status: 200 });
        }
        if (url.includes('/v1/chat/status')) {
          return new Response(JSON.stringify({ demo_mode: true }), { status: 200 });
        }
        return new Response('{}', { status: 404 });
      }),
    );

    const appRender = render(<App />);
    await screen.findByRole('status', { name: /AQI 348, Very Poor/i });
    expect(screen.getByRole('link', { name: /Skip to main content/i }).getAttribute('href')).toBe(
      '#main-content',
    );
    await expectNoAxeViolations(appRender.container);
    appRender.unmount();

    const indoorRender = render(<IndoorScreen hasPurifier={true} budgetBand="medium" />);
    await expectNoAxeViolations(indoorRender.container);
    indoorRender.unmount();

    const chatRender = render(<ChatScreen city="Delhi" />);
    await expectNoAxeViolations(chatRender.container);
    chatRender.unmount();

    const sampleProfile: OnboardingProfile = {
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

    for (const [textSize, contrast] of [
      ['normal', 'normal'],
      ['xlarge', 'normal'],
      ['normal', 'high'],
    ] as const) {
      document.documentElement.dataset.textSize = textSize;
      document.documentElement.dataset.contrast = contrast;
      const screens = [
        render(<CommunityScreen city="Delhi" />),
        render(
          <PlanScreen
            plan={null}
            forecast={makeFixtureForecast('Delhi')}
            loading={false}
            offlineFallback={false}
            onActionStatus={vi.fn()}
          />,
        ),
        render(<ImpactScreen impact={null} loading={false} city="Delhi" />),
        render(
          <MoreScreen
            textSize={textSize}
            highContrast={contrast === 'high'}
            simpleMode={false}
            onTextSizeChange={vi.fn()}
            onToggleHighContrast={vi.fn()}
            onToggleSimpleMode={vi.fn()}
            onNavigateSubView={vi.fn()}
          />,
        ),
        render(<SettingsScreen profile={sampleProfile} onProfileChange={vi.fn()} />),
        render(<OnboardingFlow initial={sampleProfile} onComplete={vi.fn()} />),
      ];
      for (const s of screens) {
        await expectNoAxeViolations(s.container);
        s.unmount();
      }
    }
    delete document.documentElement.dataset.textSize;
    delete document.documentElement.dataset.contrast;
  }, 15000);

  it('shows offline banner with cached data age and disables chat when offline', async () => {
    localStorage.setItem(
      'saans_cached_air',
      JSON.stringify({
        data: FIXTURE_AIR.Delhi,
        cachedAt: Date.now() - 5 * 60_000,
      }),
    );

    vi.stubGlobal(
      'fetch',
      vi.fn(async () => {
        throw new Error('Network offline');
      }),
    );

    render(<App />);
    expect(await screen.findByText(/You're offline\. Showing data from/i)).toBeTruthy();

    fireEvent(window, new Event('offline'));
    fireEvent.click(screen.getByRole('button', { name: /^Ask$/i }));
    expect(await screen.findByText(/Chat is unavailable while offline/i)).toBeTruthy();
    const sendBtn = screen.getByRole('button', { name: /^Send$/i }) as HTMLButtonElement;
    expect(sendBtn.disabled).toBe(true);
  });
});

describe('Keyboard navigation and reduced motion', () => {
  it('provides a skip link to #main-content and keyboard-accessible tabs', async () => {
    const { container } = render(<App />);
    const skipLink = screen.getByRole('link', { name: /skip to main content/i });
    expect(skipLink.getAttribute('href')).toBe('#main-content');
    const main = container.querySelector('#main-content');
    expect(main).not.toBeNull();

    const nav = screen.getByRole('navigation', { name: /primary/i });
    const buttons = nav.querySelectorAll('button');
    expect(buttons.length).toBe(5);
    buttons[1].focus();
    expect(document.activeElement).toBe(buttons[1]);
  });

  it('closes Sheet dialog when Escape is pressed', async () => {
    const { Sheet } = await import('./components/ui/Sheet');
    const onClose = vi.fn();
    render(
      <Sheet open title="Keyboard Sheet" onClose={onClose}>
        <button type="button">Inside sheet</button>
      </Sheet>,
    );
    const dialog = screen.getByRole('dialog', { name: /keyboard sheet/i });
    expect(dialog.getAttribute('aria-modal')).toBe('true');

    fireEvent.keyDown(window, { key: 'Escape' });
    expect(onClose).toHaveBeenCalledTimes(1);
  });

  it('renders cleanly when prefers-reduced-motion: reduce is active', () => {
    const originalMatchMedia = window.matchMedia;
    Object.defineProperty(window, 'matchMedia', {
      writable: true,
      value: (query: string) => ({
        matches: query.includes('prefers-reduced-motion: reduce'),
        media: query,
        onchange: null,
        addListener: () => {},
        removeListener: () => {},
        addEventListener: () => {},
        removeEventListener: () => {},
        dispatchEvent: () => false,
      }),
    });
    try {
      render(<App />);
      expect(window.matchMedia('(prefers-reduced-motion: reduce)').matches).toBe(true);
      expect(screen.getByRole('navigation', { name: /primary/i })).toBeTruthy();
    } finally {
      Object.defineProperty(window, 'matchMedia', {
        writable: true,
        value: originalMatchMedia,
      });
    }
  });
});
