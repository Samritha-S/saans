import { afterEach, describe, expect, it, vi } from 'vitest';
import { cleanup, fireEvent, render, screen } from '@testing-library/react';
import { IndoorScreen } from './IndoorScreen';

afterEach(() => {
  cleanup();
  localStorage.clear();
  vi.unstubAllGlobals();
});

describe('IndoorScreen', () => {
  it('shows Your home summary, purifier check in words, indoor vs outdoor on one line, and Why expanders', async () => {
    vi.stubGlobal(
      'fetch',
      vi.fn(async (input: RequestInfo | URL) => {
        if (String(input).includes('/v1/impact/purifier')) {
          return new Response(
            JSON.stringify({
              value: 5.56,
              unit: 'ACH',
              label: 'meets AHAM room-size rating basis',
              confidence: 'low',
              inputs: { cadr: 250, room_volume_m3: 45 },
              assumptions: [
                'AHAM room-size rating basis is 4.8 ACH (manufacturer rating, not a health threshold).',
              ],
              constants_version: '2026.11.3',
              calc_id: 'c_pur',
              metadata: { meets_aham_basis: true },
            }),
            { status: 200 },
          );
        }
        return new Response('{}', { status: 404 });
      }),
    );

    render(<IndoorScreen hasPurifier={false} budgetBand="low" outdoorPm25={145} />);

    expect(screen.getByText(/No air purifier at home · low budget/i)).toBeTruthy();

    fireEvent.click(screen.getByRole('button', { name: /Check purifier size/i }));
    expect(
      await screen.findByText(/Meets the standard room-size rating for this room/i),
    ).toBeTruthy();

    fireEvent.click(screen.getByRole('button', { name: /Basis and assumptions/i }));
    expect(screen.getByText(/manufacturer rating, not a health threshold/i)).toBeTruthy();

    const pmInput = screen.getByRole('spinbutton', { name: /Indoor PM2\.5/i });
    fireEvent.change(pmInput, { target: { value: '48.5' } });
    fireEvent.click(screen.getByRole('button', { name: /Save reading/i }));
    expect(await screen.findByText(/Indoor 48\.5 µg\/m³/i)).toBeTruthy();
    expect(screen.getByText(/Outdoor 145 µg\/m³/i)).toBeTruthy();

    const whyButtons = screen.getAllByRole('button', { name: /^Why$/i });
    expect(whyButtons.length).toBeGreaterThanOrEqual(2);
    fireEvent.click(whyButtons[0]);
    expect(screen.getByText(/Afternoon mixing usually brings/i)).toBeTruthy();
  });
});
