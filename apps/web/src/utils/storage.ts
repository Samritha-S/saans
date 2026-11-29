const LEGACY_STORAGE_KEYS: ReadonlyArray<readonly [string, string]> = [
  ['airwise_device_session', 'saans_device_session'],
  ['airwise_cached_air', 'saans_cached_air'],
  ['airwise_cached_plan', 'saans_cached_plan'],
  ['airwise_local_profile', 'saans_local_profile'],
  ['airwise_setup_done', 'saans_setup_done'],
  ['airwise_prefs', 'saans_prefs'],
  ['airwise_community_code', 'saans_community_code'],
  ['airwise_manual_indoor_pm25', 'saans_manual_indoor_pm25'],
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
