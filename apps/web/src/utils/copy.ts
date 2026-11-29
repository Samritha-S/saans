const RAW_COPY_MAP: Array<[RegExp, string]> = [
  [/\s*\(?TODO-VERIFY[^)]*\)?/gi, ''],
  [/\[\^c(\d+)\]/g, '[$1]'],
  [/\btwo_wheeler\b/g, 'two-wheeler'],
  [/\bkg_co2\b/gi, 'CO2'],
  [/ug\*h\/m3/gi, 'µg/m³'],
  [/\bPM25\b/g, 'PM2.5'],
  [/\bpm25\b/g, 'PM2.5'],
  [/\bindoor_penetration_factor=/gi, 'Outdoor smoke leaking indoors: '],
  [/\bach_windows_closed=/gi, 'Air exchange (windows closed): '],
  [/\bunverified constants used\b/gi, 'constants not yet verified'],
  [/\bvr_light=/gi, 'Light activity breathing rate: '],
  [/\bvr_rest=/gi, 'Resting breathing rate: '],
  [/\s*dimensionless\b/gi, ''],
  [/\bh\^-1\b/g, 'air changes/hr'],
];

/** Replace internal identifiers/units with plain user-facing words. */
export function cleanCopy(text: string): string {
  let out = text;
  for (const [pattern, replacement] of RAW_COPY_MAP) {
    out = out.replace(pattern, replacement);
  }
  return out;
}
