import { afterEach, describe, expect, it } from 'vitest';
import { migrateLegacyStorage } from './storage';

afterEach(() => {
  localStorage.clear();
});

describe('migrateLegacyStorage', () => {
  it('migrates legacy localStorage keys to saans_* without overwriting newer keys', () => {
    localStorage.setItem('airwise_device_session', '{"user_id":"u1"}');
    localStorage.setItem('airwise_setup_done', 'true');
    localStorage.setItem('saans_setup_done', 'false');

    migrateLegacyStorage();

    expect(localStorage.getItem('saans_device_session')).toBe('{"user_id":"u1"}');
    expect(localStorage.getItem('airwise_device_session')).toBeNull();
    expect(localStorage.getItem('saans_setup_done')).toBe('false');
    expect(localStorage.getItem('airwise_setup_done')).toBeNull();
  });
});
