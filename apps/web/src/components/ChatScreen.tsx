import { useEffect, useState, type FormEvent } from 'react';
import type { ApiCalcResult } from '../api/client';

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
    setError(null);
    try {
      await fetch(`${API_BASE}/v1/chat/session`, { method: 'DELETE' });
    } catch {
      // Local state cleared even when offline
    }
  }

  async function handleSubmit(e: FormEvent) {
    e.preventDefault();
    const trimmed = input.trim();
    if (!trimmed || sending) return;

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

  return (
    <section aria-labelledby="chat-heading" className="card">
      <div
        style={{
          display: 'flex',
          justifyContent: 'space-between',
          alignItems: 'center',
          gap: '0.5rem',
          flexWrap: 'wrap',
        }}
      >
        <h2 id="chat-heading" style={{ margin: 0 }}>
          AirWise Assistant
        </h2>
        <button type="button" className="btn" onClick={() => void handleClear()} disabled={sending}>
          Clear chat
        </button>
      </div>

      {demoMode && (
        <p
          role="status"
          style={{
            marginTop: '0.75rem',
            padding: '0.5rem 0.75rem',
            borderRadius: '0.5rem',
            border: '1px solid var(--border-subtle)',
            backgroundColor: 'var(--bg-subtle)',
            fontSize: '0.9em',
          }}
        >
          Demo mode, scripted answers
        </p>
      )}

      {isOffline && (
        <p
          role="status"
          style={{
            marginTop: '0.75rem',
            padding: '0.5rem 0.75rem',
            borderRadius: '0.5rem',
            border: '1px solid var(--border-subtle)',
            backgroundColor: 'var(--accent-amber-soft)',
            fontSize: '0.9em',
          }}
        >
          Chat is unavailable while offline. Check Today&apos;s Plan and your cached dashboard data.
        </p>
      )}

      {error && (
        <p role="alert" style={{ color: 'var(--aqi-very-poor)', marginTop: '0.5rem' }}>
          {error}
        </p>
      )}

      <div
        aria-live="polite"
        style={{
          display: 'flex',
          flexDirection: 'column',
          gap: '0.75rem',
          margin: '1rem 0',
          minHeight: '8rem',
        }}
      >
        {messages.length === 0 && (
          <p style={{ color: 'var(--text-muted)', margin: 0 }}>
            Ask about PM2.5 health risks, indoor air cleaners, or ventilation in {city}. Answers use
            only verified institutional sources.
          </p>
        )}

        {messages.map((msg) => (
          <article
            key={msg.id}
            style={{
              padding: '0.75rem',
              borderRadius: '0.5rem',
              border: '1px solid var(--border-subtle)',
              backgroundColor: msg.role === 'user' ? 'var(--bg-subtle)' : 'var(--bg-surface)',
            }}
          >
            <div style={{ fontSize: '0.8em', color: 'var(--text-muted)', marginBottom: '0.25rem' }}>
              {msg.role === 'user' ? 'You' : 'AirWise'}
              {msg.streaming ? ' · typing…' : ''}
            </div>
            <p style={{ margin: 0, whiteSpace: 'pre-wrap' }}>{msg.text}</p>

            {msg.impactCards.length > 0 && (
              <div
                style={{
                  marginTop: '0.75rem',
                  display: 'grid',
                  gap: '0.5rem',
                }}
              >
                {msg.impactCards.map((card) => (
                  <div
                    key={card.calc_id}
                    style={{
                      padding: '0.6rem',
                      borderRadius: '0.4rem',
                      border: '1px solid var(--border-subtle)',
                      backgroundColor: 'var(--bg-subtle)',
                    }}
                  >
                    <strong>
                      {card.value ?? '—'} {card.unit}
                    </strong>{' '}
                    <span>{card.label}</span>
                    {card.confidence === 'low' && (
                      <span
                        style={{
                          marginLeft: '0.5rem',
                          fontSize: '0.8em',
                          color: 'var(--text-muted)',
                        }}
                      >
                        (rough estimate)
                      </span>
                    )}
                    {card.assumptions.length > 0 && (
                      <p
                        style={{
                          margin: '0.35rem 0 0',
                          fontSize: '0.85em',
                          color: 'var(--text-muted)',
                        }}
                      >
                        Assumptions: {card.assumptions.join(' · ')}
                      </p>
                    )}
                  </div>
                ))}
              </div>
            )}

            {msg.citations.length > 0 && (
              <ul
                aria-label="Citations"
                style={{
                  margin: '0.6rem 0 0',
                  paddingLeft: '1.1rem',
                  fontSize: '0.85em',
                }}
              >
                {msg.citations.map((cit) => (
                  <li key={`${cit.id}_${cit.kb_chunk_id}`}>
                    <a href={cit.url} target="_blank" rel="noopener noreferrer">
                      [{cit.id}] {cit.title} ({cit.source}, fetched {cit.fetched_at})
                    </a>
                  </li>
                ))}
              </ul>
            )}
          </article>
        ))}
      </div>

      <form onSubmit={(e) => void handleSubmit(e)} style={{ display: 'flex', gap: '0.5rem' }}>
        <label htmlFor="chat-input" className="sr-only">
          Ask AirWise
        </label>
        <input
          id="chat-input"
          type="text"
          value={input}
          onChange={(e) => setInput(e.target.value)}
          placeholder={
            isOffline ? 'Chat disabled while offline' : 'Ask about PM2.5, air purifiers, or masks…'
          }
          disabled={sending || isOffline}
          style={{
            flex: 1,
            padding: '0.55rem 0.75rem',
            borderRadius: '0.4rem',
            border: '1px solid var(--border-subtle)',
          }}
        />
        <button
          type="submit"
          className="btn btn-primary"
          disabled={sending || isOffline || !input.trim()}
        >
          {sending ? 'Sending…' : 'Send'}
        </button>
      </form>
    </section>
  );
}
