import axe from 'axe-core';
import { afterEach, describe, expect, it, vi } from 'vitest';
import { cleanup, fireEvent, render, screen } from '@testing-library/react';
import { App } from './App';
import { ChatScreen } from './components/ChatScreen';
import { IndoorScreen } from './components/IndoorScreen';
import { FIXTURE_AIR, makeFixtureForecast } from './data/fixtures';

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
  });

  it('shows offline banner with cached data age and disables chat when offline', async () => {
    localStorage.setItem(
      'airwise_cached_air',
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
