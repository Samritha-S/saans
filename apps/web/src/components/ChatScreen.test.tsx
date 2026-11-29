import { afterEach, describe, expect, it, vi } from 'vitest';
import { cleanup, fireEvent, render, screen, waitFor } from '@testing-library/react';
import { ChatScreen } from './ChatScreen';
import { App } from '../App';
import { FIXTURE_AIR, makeFixtureForecast } from '../data/fixtures';

function sseResponse(blocks: Array<{ event: string; data: Record<string, unknown> }>) {
  const body = blocks.map((b) => `event: ${b.event}\ndata: ${JSON.stringify(b.data)}\n\n`).join('');
  return new Response(body, {
    status: 200,
    headers: { 'Content-Type': 'text/event-stream' },
  });
}

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
});

describe('ChatScreen', () => {
  it('shows demo banner only in demo mode and hides it when a real LLM key is active', async () => {
    vi.stubGlobal(
      'fetch',
      vi.fn(async (input: RequestInfo | URL) => {
        if (String(input).includes('/v1/chat/status')) {
          return new Response(JSON.stringify({ demo_mode: true, model: 'fake-llm-v1' }), {
            status: 200,
          });
        }
        return new Response('{}', { status: 404 });
      }),
    );

    const { unmount } = render(<ChatScreen city="Delhi" />);
    expect(await screen.findByText(/Demo mode: scripted answers\./i)).toBeTruthy();
    expect(screen.getByText(/approved sources/i)).toBeTruthy();
    unmount();

    vi.stubGlobal(
      'fetch',
      vi.fn(async (input: RequestInfo | URL) => {
        if (String(input).includes('/v1/chat/status')) {
          return new Response(JSON.stringify({ demo_mode: false, model: 'gemini-2.5-flash' }), {
            status: 200,
          });
        }
        return new Response('{}', { status: 404 });
      }),
    );

    render(<ChatScreen city="Delhi" />);
    await waitFor(() => {
      expect(screen.queryByText(/Demo mode: scripted answers/i)).toBeNull();
    });
  });

  it('opens source sheet for citations, clears chat via menu, handles emergency and no-verified-guidance', async () => {
    const fetchMock = vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
      const url = String(input);
      if (url.includes('/v1/chat/status')) {
        return new Response(JSON.stringify({ demo_mode: true }), { status: 200 });
      }
      if (url.includes('/v1/chat/session') && init?.method === 'DELETE') {
        return new Response(JSON.stringify({ cleared: true }), { status: 200 });
      }
      if (url.includes('/v1/chat') && init?.method === 'POST') {
        const parsed = JSON.parse(String(init.body)) as { message: string };
        if (parsed.message.toLowerCase().includes('chest pain')) {
          return sseResponse([
            {
              event: 'safety',
              data: {
                decision: 'emergency',
                text: 'This sounds like a medical emergency. Call 112 immediately.',
                demo_mode: true,
              },
            },
            { event: 'done', data: { demo_mode: true } },
          ]);
        }
        if (parsed.message.toLowerCase().includes('xylophone')) {
          return sseResponse([
            {
              event: 'token',
              data: { text: "I don't have verified guidance on that specific question." },
            },
            { event: 'done', data: { demo_mode: true } },
          ]);
        }
        return sseResponse([
          { event: 'token', data: { text: 'PM2.5 penetrates deep into the lungs.' } },
          {
            event: 'citation',
            data: {
              id: 'c1',
              kb_chunk_id: 'who_ambient_air_c0',
              source: 'WHO',
              title: 'Ambient Air Quality',
              url: 'https://www.who.int/news-room/fact-sheets/detail/ambient-(outdoor)-air-quality-and-health',
              fetched_at: '2026-11-28',
            },
          },
          { event: 'done', data: { demo_mode: true } },
        ]);
      }
      return new Response('{}', { status: 404 });
    });
    vi.stubGlobal('fetch', fetchMock);

    render(<ChatScreen city="Delhi" />);

    const input = screen.getByPlaceholderText(/Ask about PM2.5/i);
    const sendBtn = screen.getByRole('button', { name: /^Send$/i });

    // 1. Grounded answer with numbered SourceRef opening a Sheet containing link
    fireEvent.change(input, { target: { value: 'What are PM2.5 health effects?' } });
    fireEvent.click(sendBtn);

    const srcBtn = await screen.findByRole('button', { name: /Source 1: Ambient Air Quality/i });
    fireEvent.click(srcBtn);
    const citationLink = (await screen.findByRole('link', {
      name: /who\.int/i,
    })) as HTMLAnchorElement;
    expect(citationLink.href).toContain('who.int');
    fireEvent.click(screen.getByRole('button', { name: /^Close$/i }));

    // 2. Clear chat lives inside "..." menu
    fireEvent.click(screen.getByRole('button', { name: /Chat menu/i }));
    fireEvent.click(screen.getByRole('button', { name: /Clear chat/i }));
    await waitFor(() => {
      expect(screen.queryByRole('button', { name: /Source 1: Ambient Air Quality/i })).toBeNull();
    });
    expect(
      fetchMock.mock.calls.some(
        ([u, i]) => String(u).includes('/v1/chat/session') && i?.method === 'DELETE',
      ),
    ).toBe(true);

    // 3. No-verified-guidance state
    fireEvent.change(input, { target: { value: 'What is the xylophone policy?' } });
    fireEvent.click(sendBtn);
    expect(
      await screen.findByText(/I don't have verified guidance on that specific question/i),
    ).toBeTruthy();

    // 4. Emergency state opens EmergencyInterrupt
    fireEvent.change(input, { target: { value: 'I have severe chest pain' } });
    fireEvent.click(sendBtn);
    const callLink = (await screen.findByRole('link', { name: /Call 112/i })) as HTMLAnchorElement;
    expect(callLink.href).toContain('tel:112');
  });

  it('keeps persistent 112 and prototype footer visible on the Ask route', async () => {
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

    render(<App />);
    fireEvent.click(screen.getByRole('button', { name: /^Ask$/i }));
    expect(await screen.findByRole('heading', { name: /AirWise Assistant/i })).toBeTruthy();
    expect(screen.getByText('If this is an emergency, call 112.')).toBeTruthy();
    expect(screen.getByText(/Prototype, not medical advice/i)).toBeTruthy();
  });
});
