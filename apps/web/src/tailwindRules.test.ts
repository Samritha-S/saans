import fs from 'node:fs';
import path from 'node:path';
import { describe, expect, it } from 'vitest';

const FORBIDDEN_CLASS_RE =
  /\b(?:bg-linear|bg-gradient|from-|via-|to-|shadow|rounded-(?:lg|xl|2xl|3xl|full)|purple|violet|indigo|fuchsia|pink)\b/;

function listSourceFiles(dir: string): string[] {
  const out: string[] = [];
  for (const entry of fs.readdirSync(dir, { withFileTypes: true })) {
    const full = path.join(dir, entry.name);
    if (entry.isDirectory()) {
      out.push(...listSourceFiles(full));
    } else if (/\.(ts|tsx|css)$/.test(entry.name) && !/\.test\.(ts|tsx)$/.test(entry.name)) {
      out.push(full);
    }
  }
  return out;
}

describe('Tailwind UI design guardrails', () => {
  it('forbids gradients, shadows, large/pill rounded classes, and purple/pink utilities', () => {
    const srcDir = path.resolve(process.cwd(), 'src');
    const violations: string[] = [];

    for (const file of listSourceFiles(srcDir)) {
      const raw = fs.readFileSync(file, 'utf-8');
      const cleaned = raw.replace(/\/\*[\s\S]*?\*\//g, '').replace(/--shadow-\*:\s*initial;/g, '');
      const lines = cleaned.split(/\r?\n/);
      lines.forEach((line, idx) => {
        const match = FORBIDDEN_CLASS_RE.exec(line);
        if (match) {
          violations.push(`${path.relative(srcDir, file)}:${idx + 1}: ${match[0]}`);
        }
      });
    }

    expect(violations).toEqual([]);
  });
});
