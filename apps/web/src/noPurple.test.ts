import fs from 'node:fs';
import path from 'node:path';
import { describe, expect, it } from 'vitest';

function rgbToHue(r: number, g: number, b: number): { h: number; s: number } {
  const rn = r / 255;
  const gn = g / 255;
  const bn = b / 255;
  const max = Math.max(rn, gn, bn);
  const min = Math.min(rn, gn, bn);
  const d = max - min;
  if (d === 0) return { h: 0, s: 0 };
  const s = d / (1 - Math.abs(max + min - 1));
  let h = 0;
  if (max === rn) h = ((gn - bn) / d) % 6;
  else if (max === gn) h = (bn - rn) / d + 2;
  else h = (rn - gn) / d + 4;
  h = Math.round(h * 60);
  if (h < 0) h += 360;
  return { h, s };
}

function walkFiles(dir: string): string[] {
  const out: string[] = [];
  for (const entry of fs.readdirSync(dir, { withFileTypes: true })) {
    const full = path.join(dir, entry.name);
    if (entry.isDirectory()) out.push(...walkFiles(full));
    else if (/\.(css|ts|tsx)$/.test(entry.name) && !entry.name.endsWith('noPurple.test.ts')) {
      out.push(full);
    }
  }
  return out;
}

describe('Color palette policy (no purple anywhere)', () => {
  it('contains zero hex/rgb/hsl colors in the 250-320 degree purple/violet/magenta hue range', () => {
    const srcDir = path.resolve(__dirname);
    const files = walkFiles(srcDir);
    const violations: string[] = [];

    const hexRe = /#([0-9a-fA-F]{6}|[0-9a-fA-F]{3})\b/g;
    const hslRe = /hsla?\(\s*(\d+(?:\.\d+)?)\s*,\s*(\d+(?:\.\d+)?)%/g;

    for (const file of files) {
      const content = fs.readFileSync(file, 'utf-8');
      for (const m of content.matchAll(hexRe)) {
        const hex = m[1];
        const full =
          hex.length === 3
            ? hex
                .split('')
                .map((c: string) => c + c)
                .join('')
            : hex;
        const r = parseInt(full.slice(0, 2), 16);
        const g = parseInt(full.slice(2, 4), 16);
        const b = parseInt(full.slice(4, 6), 16);
        const { h, s } = rgbToHue(r, g, b);
        if (s > 0.1 && h >= 250 && h <= 320) {
          violations.push(`${path.basename(file)}: #${hex} (hue=${h})`);
        }
      }
      for (const m of content.matchAll(hslRe)) {
        const h = Number(m[1]);
        const s = Number(m[2]);
        if (s > 10 && h >= 250 && h <= 320) {
          violations.push(`${path.basename(file)}: hsl(${h}, ${s}%)`);
        }
      }
    }

    expect(violations).toEqual([]);
  });
});
