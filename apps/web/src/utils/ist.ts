import type { NaqiCategory } from '@airwise/shared';

const TIME_IST_FORMATTER = new Intl.DateTimeFormat('en-IN', {
  timeZone: 'Asia/Kolkata',
  hour: 'numeric',
  minute: '2-digit',
  hour12: true,
});

const HOUR_IST_FORMATTER = new Intl.DateTimeFormat('en-IN', {
  timeZone: 'Asia/Kolkata',
  hour: 'numeric',
  hour12: true,
});

export function formatTimeIST(isoOrDate: string | Date): string {
  const date = typeof isoOrDate === 'string' ? new Date(isoOrDate) : isoOrDate;
  if (Number.isNaN(date.getTime())) return 'recently';
  return TIME_IST_FORMATTER.format(date).toUpperCase();
}

export function formatHourIST(isoOrDate: string | Date): string {
  const date = typeof isoOrDate === 'string' ? new Date(isoOrDate) : isoOrDate;
  if (Number.isNaN(date.getTime())) return '';
  return HOUR_IST_FORMATTER.format(date).toUpperCase();
}

export function formatWindowRangeIST(startIso: string, endIso: string): string {
  return `${formatTimeIST(startIso)} to ${formatTimeIST(endIso)}`;
}

export function aqiCategoryFromValue(aqi: number): NaqiCategory {
  if (aqi <= 50) return 'Good';
  if (aqi <= 100) return 'Satisfactory';
  if (aqi <= 200) return 'Moderate';
  if (aqi <= 300) return 'Poor';
  if (aqi <= 400) return 'Very Poor';
  return 'Severe';
}

export function pm25ToApproxAqi(pm25: number): number {
  if (pm25 <= 30) return Math.round((pm25 / 30) * 50);
  if (pm25 <= 60) return Math.round(50 + ((pm25 - 30) / 30) * 50);
  if (pm25 <= 90) return Math.round(100 + ((pm25 - 60) / 30) * 100);
  if (pm25 <= 120) return Math.round(200 + ((pm25 - 90) / 30) * 100);
  if (pm25 <= 250) return Math.round(300 + ((pm25 - 120) / 130) * 100);
  return Math.min(500, Math.round(400 + ((pm25 - 250) / 130) * 100));
}

export function aqiFieldTokens(category: NaqiCategory): { bg: string; fg: string } {
  switch (category) {
    case 'Good':
      return { bg: 'var(--aqi-good)', fg: 'var(--aqi-text-good)' };
    case 'Satisfactory':
      return { bg: 'var(--aqi-satisfactory)', fg: 'var(--aqi-text-satisfactory)' };
    case 'Moderate':
      return { bg: 'var(--aqi-moderate)', fg: 'var(--aqi-text-moderate)' };
    case 'Poor':
      return { bg: 'var(--aqi-poor)', fg: 'var(--aqi-text-poor)' };
    case 'Very Poor':
      return { bg: 'var(--aqi-very-poor)', fg: 'var(--aqi-text-very-poor)' };
    case 'Severe':
      return { bg: 'var(--aqi-severe)', fg: 'var(--aqi-text-severe)' };
  }
}

export function verdictForCategory(
  category: NaqiCategory,
  bestWindowText: string | null,
  hasSensitive: boolean,
): string {
  switch (category) {
    case 'Good':
      return 'Air is clean. Normal routines are fine.';
    case 'Satisfactory':
      return 'Air is acceptable. People sensitive to pollution may feel mild effects.';
    case 'Moderate':
      return hasSensitive
        ? 'Limit long outdoor exercise. Children and elders should take it easy.'
        : 'Limit long outdoor exercise today.';
    case 'Poor':
      return bestWindowText
        ? `Keep outdoor time short. Best time to go out is ${bestWindowText}. Wear an N95 mask if you must be out.`
        : 'Keep outdoor time short. Wear an N95 mask if you must be out.';
    case 'Very Poor':
      return bestWindowText
        ? `Keep children and elders indoors today. Best time to go out is ${bestWindowText}.`
        : 'Keep children and elders indoors today.';
    case 'Severe':
      return bestWindowText
        ? `Stay indoors if you can. Keep windows closed except ${bestWindowText}.`
        : 'Stay indoors if you can. Keep windows closed today.';
  }
}
