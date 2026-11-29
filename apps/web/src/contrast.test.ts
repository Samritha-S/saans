import { readFileSync } from 'node:fs';
import { resolve } from 'node:path';
import { describe, expect, it } from 'vitest';

function hexToRgb(hex: string): [number, number, number] {
  const clean = hex.replace('#', '');
  const r = parseInt(clean.slice(0, 2), 16);
  const g = parseInt(clean.slice(2, 4), 16);
  const b = parseInt(clean.slice(4, 6), 16);
  return [r, g, b];
}

function relativeLuminance(hex: string): number {
  const [r, g, b] = hexToRgb(hex).map((v) => {
    const s = v / 255;
    return s <= 0.03928 ? s / 12.92 : Math.pow((s + 0.055) / 1.055, 2.4);
  });
  return 0.2126 * r + 0.7152 * g + 0.0722 * b;
}

function contrastRatio(hex1: string, hex2: string): number {
  const l1 = relativeLuminance(hex1);
  const l2 = relativeLuminance(hex2);
  const lighter = Math.max(l1, l2);
  const darker = Math.min(l1, l2);
  return (lighter + 0.05) / (darker + 0.05);
}

function extractRootTokens(css: string): Record<string, string> {
  const rootMatch = css.match(/:root\s*\{([\s\S]*?)\}/);
  const tokens: Record<string, string> = {};
  if (!rootMatch) return tokens;
  const re = /(--[a-z0-9-]+)\s*:\s*(#[0-9a-fA-F]{6})\s*;/g;
  let m: RegExpExecArray | null;
  while ((m = re.exec(rootMatch[1])) !== null) {
    tokens[m[1]] = m[2].toLowerCase();
  }
  return tokens;
}

describe('Design token WCAG AA contrast', () => {
  it('ensures every text/surface and AQI field/text token pair meets >= 4.5:1', () => {
    const css = readFileSync(resolve(process.cwd(), 'src/styles/tokens.css'), 'utf-8');
    const t = extractRootTokens(css);

    const pairs: Array<[string, string, string]> = [
      ['ink on paper', t['--ink'], t['--paper']],
      ['ink on paper-2', t['--ink'], t['--paper-2']],
      ['ink-2 on paper', t['--ink-2'], t['--paper']],
      ['ink-2 on paper-2', t['--ink-2'], t['--paper-2']],
      ['teal on paper', t['--teal'], t['--paper']],
      ['teal-text on teal', t['--teal-text'], t['--teal']],
      ['ink on saffron', t['--ink'], t['--saffron']],
      ['aqi-text-good on aqi-good', t['--aqi-text-good'], t['--aqi-good']],
      [
        'aqi-text-satisfactory on aqi-satisfactory',
        t['--aqi-text-satisfactory'],
        t['--aqi-satisfactory'],
      ],
      ['aqi-text-moderate on aqi-moderate', t['--aqi-text-moderate'], t['--aqi-moderate']],
      ['aqi-text-poor on aqi-poor', t['--aqi-text-poor'], t['--aqi-poor']],
      ['aqi-text-very-poor on aqi-very-poor', t['--aqi-text-very-poor'], t['--aqi-very-poor']],
      ['aqi-text-severe on aqi-severe', t['--aqi-text-severe'], t['--aqi-severe']],
    ];

    for (const [label, fg, bg] of pairs) {
      expect(fg, `Missing fg for ${label}`).toBeTruthy();
      expect(bg, `Missing bg for ${label}`).toBeTruthy();
      const ratio = contrastRatio(fg, bg);
      expect(
        ratio,
        `${label} (${fg} on ${bg}) ratio ${ratio.toFixed(2)} < 4.5`,
      ).toBeGreaterThanOrEqual(4.5);
    }
  });
});
