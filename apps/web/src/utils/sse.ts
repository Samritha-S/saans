/**
 * Server-Sent Events (SSE) frame parser and stream consumer.
 */

export interface SseFrame {
  event: string;
  data: string;
}

/**
 * Parse raw SSE text containing one or more double-newline-separated blocks.
 */
export function parseSseBlocks(raw: string): SseFrame[] {
  const blocks = raw.split(/\r?\n\r?\n/);
  const parsed: SseFrame[] = [];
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

/**
 * Consume an HTTP response body (ReadableStream or fallback text) and invoke `onFrame` for each SSE event.
 */
export async function consumeSseResponse(
  res: Response,
  onFrame: (event: string, data: string) => void,
): Promise<void> {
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
          onFrame(item.event, item.data);
        }
      }
    }
    if (buffer.trim()) {
      for (const item of parseSseBlocks(buffer)) {
        onFrame(item.event, item.data);
      }
    }
    return;
  }

  const fullText = await res.text();
  for (const item of parseSseBlocks(fullText)) {
    onFrame(item.event, item.data);
  }
}
