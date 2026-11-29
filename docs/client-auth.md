# Client Anonymous Auth & Device-Secret Storage

## Where the Device Secret Is Stored

Saans stores the anonymous session credentials in **one** `localStorage` key defined in `apps/web/src/api/client.ts` (with one-time migration from `airwise_device_session` via `migrateLegacyStorage()`):

- Key: `saans_device_session`
- Value: JSON `{ "user_id": "<uuid>", "device_secret": "<random-32B-token>", "access_token": "<short-lived-jwt>" }`

Tokens and `device_secret` values are **never** logged to `console` or analytics.

## Refresh Flow

1. On first authenticated action (profile/consent/export/delete), the client calls `POST /v1/auth/anonymous`.
2. When a request returns `401 Unauthorized` (after the 60-minute JWT expires), the client calls `POST /v1/auth/refresh` with `{ user_id, device_secret }` to mint a fresh short-lived JWT and retries the request once.
3. On `DELETE /v1/profile`, the server deletes the user and revokes `device_secret_hash`, and the client clears `saans_device_session`.

## XSS Tradeoff

- **Why `localStorage` for MVP anonymous mode:** `localStorage` works across offline PWA reloads, Vite/CDN static origins, and zero-login anonymous sessions without requiring cross-site cookie configuration.
- **Tradeoff:** Any JavaScript executing in the origin (XSS) can read `localStorage`, including `device_secret`.
- **Mitigations:** Strict Content Security Policy (CSP), zero `dangerouslySetInnerHTML` in React components, short-lived (60-minute) JWTs, rate-limited `/v1/auth/refresh`, and moving authenticated/cross-device sessions to `HttpOnly; Secure; SameSite=Lax` cookies when optional login is enabled.
