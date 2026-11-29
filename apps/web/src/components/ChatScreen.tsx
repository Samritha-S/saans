import { useEffect, useState, type FormEvent } from 'react';
import type { ApiCalcResult } from '../api/client';
import { cleanCopy } from '../utils/copy';
import { ConfidenceText } from './ui/ConfidenceText';
import { EmergencyInterrupt } from './ui/EmergencyInterrupt';
import { SourceRef } from './ui/SourceRef';

const API_BASE = (import.meta.env.VITE_API_BASE_URL as string | undefined) ?? '';

export interface ChatCitation {
  id: string;
  kb_chunk_id: string;
  source: string;
  title: string;
  url: string;
  fetched_at: string;
}

export interface ChatMessage {
  id: string;
  role: 'user' | 'assistant';
  text: string;
  citations: ChatCitation[];
  impactCards: ApiCalcResult[];
  streaming?: boolean;
}

interface ChatScreenProps {
  city: string;
  isOffline?: boolean;
}

function parseSseBlocks(raw: string): Array<{ event: string; data: string }> {
  const blocks = raw.split(/\r?\n\r?\n/);
  const parsed: Array<{ event: string; data: string }> = [];
  for (const block of blocks) {
    const trimmed = block.trim();
    if (!trimmed) continue;
    let eventName = 'message';
    const dataLines: string[] = [];
    for (const line of trimmed.split(/\r?\n/)) {
      if (line.startsWith('event:')) {
        eventName = line.slice(6).trim();
      } else if (line.startsWith('data:')) {
        dataLines.push(line.slice(5).trim());
      }
    }
    if (dataLines.length > 0) {
      parsed.push({ event: eventName, data: dataLines.join('\n') });
    }
  }
  return parsed;
}

export function ChatScreen({ city, isOffline = false }: ChatScreenProps) {
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [input, setInput] = useState('');
  const [sending, setSending] = useState(false);
  const [demoMode, setDemoMode] = useState(true);
  const [menuOpen, setMenuOpen] = useState(false);
  const [emergencyText, setEmergencyText] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let cancelled = false;
    async function loadStatus() {
      try {
        const res = await fetch(`${API_BASE}/v1/chat/status`);
        if (!res.ok || cancelled) return;
        const data = (await res.json()) as { demo_mode?: unknown };
        if (!cancelled && typeof data.demo_mode === 'boolean') {
          setDemoMode(data.demo_mode);
        }
      } catch {
        // Keep demoMode default when offline
      }
    }
    void loadStatus();
    return () => {
      cancelled = true;
    };
  }, []);

  async function handleClear() {
    setMessages([]);
    setMenuOpen(false);
    setError(null);
    try {
      await fetch(`${API_BASE}/v1/chat/session`, { method: 'DELETE' });
    } catch {
      // Local state cleared even when offline
    }
  }

  async function sendMessage(textToSend: string) {
    const trimmed = textToSend.trim();
    if (!trimmed || sending || isOffline) return;

    const userMsg: ChatMessage = {
      id: `u_${Date.now()}`,
      role: 'user',
      text: trimmed,
      citations: [],
      impactCards: [],
    };
    const assistantId = `a_${Date.now()}`;
    const assistantMsg: ChatMessage = {
      id: assistantId,
      role: 'assistant',
      text: '',
      citations: [],
      impactCards: [],
      streaming: true,
    };

    setMessages((prev) => [...prev, userMsg, assistantMsg]);
    setInput('');
    setSending(true);
    setError(null);

    const applySseEvent = (event: string, dataStr: string) => {
      try {
        const payload = JSON.parse(dataStr) as Record<string, unknown>;
        if (event === 'safety') {
          if (typeof payload.demo_mode === 'boolean') {
            setDemoMode(payload.demo_mode);
          }
          if (payload.decision === 'emergency' && typeof payload.text === 'string') {
            setEmergencyText(payload.text);
          }
          if (typeof payload.text === 'string' && payload.text) {
            setMessages((prev) =>
              prev.map((m) => (m.id === assistantId ? { ...m, text: String(payload.text) } : m)),
            );
          }
        } else if (event === 'token') {
          const chunk = typeof payload.text === 'string' ? payload.text : '';
          setMessages((prev) =>
            prev.map((m) => (m.id === assistantId ? { ...m, text: m.text + chunk } : m)),
          );
        } else if (event === 'citation') {
          const citation = payload as unknown as ChatCitation;
          setMessages((prev) =>
            prev.map((m) =>
              m.id === assistantId ? { ...m, citations: [...m.citations, citation] } : m,
            ),
          );
        } else if (event === 'impact_card') {
          const card = payload as unknown as ApiCalcResult;
          setMessages((prev) =>
            prev.map((m) =>
              m.id === assistantId ? { ...m, impactCards: [...m.impactCards, card] } : m,
            ),
          );
        } else if (event === 'done') {
          if (typeof payload.demo_mode === 'boolean') {
            setDemoMode(payload.demo_mode);
          }
          setMessages((prev) =>
            prev.map((m) => (m.id === assistantId ? { ...m, streaming: false } : m)),
          );
        }
      } catch {
        // Ignore malformed SSE JSON chunk
      }
    };

    try {
      const res = await fetch(`${API_BASE}/v1/chat`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ message: trimmed, city, language: 'en' }),
      });
      if (!res.ok) {
        throw new Error(`Chat request failed (${res.status})`);
      }

      if (res.body && typeof res.body.getReader === 'function') {
        const reader = res.body.getReader();
        const decoder = new TextDecoder();
        let buffer = '';
        while (true) {
          const { done, value } = await reader.read();
          if (done) break;
          buffer += decoder.decode(value, { stream: true });
          const lastSep = buffer.lastIndexOf('\n\n');
          if (lastSep !== -1) {
            const complete = buffer.slice(0, lastSep + 2);
            buffer = buffer.slice(lastSep + 2);
            for (const item of parseSseBlocks(complete)) {
              applySseEvent(item.event, item.data);
            }
          }
        }
        if (buffer.trim()) {
          for (const item of parseSseBlocks(buffer)) {
            applySseEvent(item.event, item.data);
          }
        }
      } else {
        const fullText = await res.text();
        for (const item of parseSseBlocks(fullText)) {
          applySseEvent(item.event, item.data);
        }
      }
    } catch {
      setError('Could not reach the assistant right now. Check that the API is running.');
      setMessages((prev) =>
        prev.map((m) =>
          m.id === assistantId
            ? {
                ...m,
                text: m.text || 'Unable to fetch a grounded answer while offline.',
                streaming: false,
              }
            : m,
        ),
      );
    } finally {
      setMessages((prev) =>
        prev.map((m) => (m.id === assistantId ? { ...m, streaming: false } : m)),
      );
      setSending(false);
    }
  }

  function handleSubmit(e: FormEvent) {
    e.preventDefault();
    void sendMessage(input);
  }

  const suggestedQuestions = [
    `What are the health effects of PM2.5 in ${city}?`,
    'How do portable air cleaners reduce indoor particles?',
    'When should I open windows during high pollution?',
  ];

  return (
    <section aria-labelledby="chat-heading" className="flex min-h-[65vh] flex-col py-2">
      {emergencyText && (
        <EmergencyInterrupt message={emergencyText} onDismiss={() => setEmergencyText(null)} />
      )}

      <div className="relative flex items-center justify-between gap-2">
        <h1
          id="chat-heading"
          className="m-0 text-[22px] font-bold md:text-[26px]"
          style={{ fontFamily: 'var(--font-display)' }}
        >
          AirWise Assistant
        </h1>
        <button
          type="button"
          aria-label="Chat menu"
          aria-expanded={menuOpen}
          onClick={() => setMenuOpen((v) => !v)}
          className="min-h-12 min-w-12 cursor-pointer border-0 bg-transparent text-[20px] font-bold text-ink"
        >
          ...
        </button>

        {menuOpen && (
          <div className="absolute top-12 right-0 z-20 border border-rule bg-paper p-2">
            <button
              type="button"
              onClick={() => void handleClear()}
              disabled={sending}
              className="min-h-12 cursor-pointer border-0 bg-transparent px-3 text-[15px] font-medium text-teal underline"
            >
              Clear chat
            </button>
          </div>
        )}
      </div>

      {demoMode && (
        <p role="status" className="mt-1 mb-0 text-[15px] text-ink-2">
          Demo mode: scripted answers.
        </p>
      )}

      {isOffline && (
        <p role="status" className="mt-2 mb-0 text-[15px] text-ink">
          Chat is unavailable while offline. Check Today&apos;s Plan and your cached data.
        </p>
      )}

      {error && (
        <p role="alert" className="mt-2 mb-0 text-[15px] text-ink">
          {error}
        </p>
      )}

      <div aria-live="polite" className="my-4 flex flex-1 flex-col gap-5 pb-20 md:pb-4">
        {messages.length === 0 && (
          <div className="grid gap-3 border-t border-rule pt-4">
            <p className="m-0 text-ink-2">
              Ask about PM2.5 health risks, indoor air cleaners, or ventilation in {city}. Answers
              use only approved sources.
            </p>
            <div className="grid gap-1">
              {suggestedQuestions.map((q) => (
                <button
                  key={q}
                  type="button"
                  disabled={sending || isOffline}
                  onClick={() => void sendMessage(q)}
                  className="min-h-12 cursor-pointer border-0 bg-transparent p-0 text-left text-[15px] font-medium text-teal underline"
                >
                  {q}
                </button>
              ))}
            </div>
          </div>
        )}

        {messages.map((msg) => (
          <article key={msg.id} className="border-t border-rule pt-3">
            <div className="mb-1 text-[13px] font-medium text-ink-2">
              {msg.role === 'user' ? 'You' : 'AirWise'}
              {msg.streaming ? ' · typing…' : ''}
            </div>
            <p
              className={`m-0 whitespace-pre-wrap text-[18px] ${
                msg.role === 'user' ? 'text-ink-2' : 'text-ink'
              }`}
            >
              {cleanCopy(msg.text)}
            </p>

            {msg.impactCards.length > 0 && (
              <div className="mt-3 grid gap-2">
                {msg.impactCards.map((card) => (
                  <div key={card.calc_id} className="border-y border-rule py-2 text-[15px]">
                    <strong className="tabular-nums">
                      {card.value ?? '—'} {cleanCopy(card.unit)}
                    </strong>{' '}
                    <span>{cleanCopy(card.label)}</span>{' '}
                    <ConfidenceText confidence={card.confidence} />
                    {card.assumptions.length > 0 && (
                      <p className="mt-1 mb-0 text-[13px] text-ink-2">
                        Assumptions: {card.assumptions.map((a) => cleanCopy(a)).join(' · ')}
                      </p>
                    )}
                  </div>
                ))}
              </div>
            )}

            {msg.citations.length > 0 && (
              <div className="mt-2 flex flex-wrap items-center gap-2" aria-label="Citations">
                <span className="text-[13px] text-ink-2">Sources:</span>
                {msg.citations.map((cit, idx) => (
                  <SourceRef
                    key={`${cit.id}_${cit.kb_chunk_id}`}
                    item={{
                      index: idx + 1,
                      title: cit.title,
                      source: cit.source,
                      url: cit.url,
                      fetchedAt: cit.fetched_at,
                    }}
                  />
                ))}
              </div>
            )}
          </article>
        ))}
      </div>

      <form
        onSubmit={handleSubmit}
        className="sticky bottom-[60px] flex gap-2 border-t border-rule bg-paper pt-3 pb-2 md:static"
      >
        <label htmlFor="chat-input" className="sr-only">
          Ask AirWise
        </label>
        <input
          id="chat-input"
          type="text"
          value={input}
          onChange={(e) => setInput(e.target.value)}
          placeholder={
            isOffline ? 'Chat disabled while offline' : 'Ask about PM2.5 or air cleaners…'
          }
          disabled={sending || isOffline}
          className="min-h-12 flex-1 rounded-sm border border-rule bg-paper px-3 text-[16px] text-ink"
        />
        <button
          type="submit"
          disabled={sending || isOffline || !input.trim()}
          className="min-h-12 cursor-pointer rounded-sm border-0 bg-teal px-4 text-[15px] font-medium text-teal-text"
        >
          {sending ? 'Sending…' : 'Send'}
        </button>
      </form>
    </section>
  );
}
