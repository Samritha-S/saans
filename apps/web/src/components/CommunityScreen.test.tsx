import { afterEach, describe, expect, it, vi } from 'vitest';
import { cleanup, fireEvent, render, screen } from '@testing-library/react';
import { CommunityScreen } from './CommunityScreen';

afterEach(() => {
  cleanup();
  localStorage.clear();
  vi.unstubAllGlobals();
});

describe('CommunityScreen', () => {
  it('creates a neighbourhood group showing only aggregates and toggles No-burn week', async () => {
    vi.stubGlobal(
      'fetch',
      vi.fn(async (input: RequestInfo | URL) => {
        const url = String(input);
        if (url.includes('/v1/auth/anonymous')) {
          return new Response(
            JSON.stringify({ user_id: 'u1', device_secret: 'sec', access_token: 'tok' }),
            { status: 201 },
          );
        }
        if (url.endsWith('/v1/community/groups')) {
          return new Response(
            JSON.stringify({
              invite_code: 'AB12CD34',
              label: 'Mayur Vihar',
              city: 'Delhi',
              member_count: 1,
              aggregates_hidden: true,
              avg_aqi: null,
              following_plan_count: null,
              challenge_title: 'No-burn week (zero leaf or waste burning)',
              challenge_participants: null,
              user_following_plan: false,
              user_joined_challenge: false,
            }),
            { status: 201 },
          );
        }
        if (url.includes('/challenge')) {
          return new Response(
            JSON.stringify({
              invite_code: 'AB12CD34',
              label: 'Mayur Vihar',
              city: 'Delhi',
              member_count: 5,
              aggregates_hidden: false,
              avg_aqi: 290,
              following_plan_count: 0,
              challenge_title: 'No-burn week (zero leaf or waste burning)',
              challenge_participants: 1,
              user_following_plan: false,
              user_joined_challenge: true,
            }),
            { status: 200 },
          );
        }
        return new Response('{}', { status: 404 });
      }),
    );

    render(<CommunityScreen city="Delhi" />);
    expect(screen.getByText(/no names, photos, or individual activity/i)).toBeTruthy();

    fireEvent.change(screen.getByLabelText(/Area or RWA name/i), {
      target: { value: 'Mayur Vihar' },
    });
    fireEvent.click(screen.getByRole('button', { name: /Create group/i }));

    expect(await screen.findByText(/Invite code: AB12CD34/i)).toBeTruthy();
    expect(screen.getByText(/Not enough members yet to show group totals\./i)).toBeTruthy();

    fireEvent.click(screen.getByRole('checkbox', { name: /No-burn week/i }));
    expect(await screen.findByText(/1 joined/i)).toBeTruthy();
  });
});
