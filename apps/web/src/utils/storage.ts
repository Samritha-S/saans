/**
 * Centralized localStorage keys, legacy migration, and safe JSON helpers.
 */

export const STORAGE_KEYS = {
  DEVICE_SESSION: 'saans_device_session',
  CACHED_AIR: 'saans_cached_air',
  CACHED_PLAN: 'saans_cached_plan',
  LOCAL_PROFILE: 'saans_local_profile',
  SETUP_DONE: 'saans_setup_done',
  PREFS: 'saans_prefs',
  COMMUNITY_CODE: 'saans_community_code',
  MANUAL_INDOOR_PM25: 'saans_manual_indoor_pm25',
} as const;

const LEGACY_STORAGE_KEYS: ReadonlyArray<readonly [string, string]> = [
  ['airwise_device_session', STORAGE_KEYS.DEVICE_SESSION],
  ['airwise_cached_air', STORAGE_KEYS.CACHED_AIR],
  ['airwise_cached_plan', STORAGE_KEYS.CACHED_PLAN],
  ['airwise_local_profile', STORAGE_KEYS.LOCAL_PROFILE],
  ['airwise_setup_done', STORAGE_KEYS.SETUP_DONE],
  ['airwise_prefs', STORAGE_KEYS.PREFS],
  ['airwise_community_code', STORAGE_KEYS.COMMUNITY_CODE],
  ['airwise_manual_indoor_pm25', STORAGE_KEYS.MANUAL_INDOOR_PM25],
];

/**
 * One-time migration from legacy `airwise_*` localStorage keys to `saans_*`
 * so existing anonymous sessions and user preferences survive the rebrand.
 */
export function migrateLegacyStorage(): void {
  if (typeof localStorage === 'undefined') return;
  try {
    for (const [oldKey, newKey] of LEGACY_STORAGE_KEYS) {
      const legacyVal = localStorage.getItem(oldKey);
      if (legacyVal !== null && localStorage.getItem(newKey) === null) {
        localStorage.setItem(newKey, legacyVal);
      }
      if (legacyVal !== null) {
        localStorage.removeItem(oldKey);
      }
    }
  } catch {
    // Ignore storage access errors in restricted environments
  }
}

/**
 * Read a raw string from localStorage, returning null if missing or unavailable.
 */
export function readStorageItem(key: string): string | null {
  try {
    return localStorage.getItem(key);
  } catch {
    return null;
  }
}

/**
 * Write a raw string to localStorage, ignoring quota or access errors.
 */
export function writeStorageItem(key: string, value: string): void {
  try {
    localStorage.setItem(key, value);
  } catch {
    // Ignore storage quota errors
  }
}

/**
 * Remove a key from localStorage, ignoring access errors.
 */
export function removeStorageItem(key: string): void {
  try {
    localStorage.removeItem(key);
  } catch {
    // Ignore storage access errors
  }
}

/**
 * Parse a JSON value from localStorage, returning null on parse or access failure.
 */
export function readStorageJson<T>(key: string): T | null {
  const raw = readStorageItem(key);
  if (!raw) return null;
  try {
    return JSON.parse(raw) as T;
  } catch {
    return null;
  }
}

/**
 * Serialize and save a JSON value to localStorage.
 */
export function writeStorageJson(key: string, value: unknown): void {
  writeStorageItem(key, JSON.stringify(value));
}
