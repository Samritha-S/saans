const RAW_COPY_MAP: Array<[RegExp, string]> = [
  [/\btwo_wheeler\b/g, 'two-wheeler'],
  [/\bkg_co2\b/gi, 'CO2'],
  [/ug\*h\/m3/gi, 'µg/m³'],
  [/\bPM25\b/g, 'PM2.5'],
  [/\bpm25\b/g, 'PM2.5'],
];

/** Replace internal identifiers/units with plain user-facing words. */
export function cleanCopy(text: string): string {
  let out = text;
  for (const [pattern, replacement] of RAW_COPY_MAP) {
    out = out.replace(pattern, replacement);
  }
  return out;
}
