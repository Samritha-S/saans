# Saans Security Overview

This document describes the threat model, active protections, and known limits of the **Saans** prototype (`apps/api` and `apps/web`).

## 1. Threat Model

Saans handles household health sensitivity flags (for example asthma, children, elderly members), home/work cities, and community clean-air group totals. The primary threats considered are:

- **Cross-user data access (IDOR / broken object-level authorization):** One user reading, modifying, or deleting another user's profile, daily plan, alerts, or community membership.
- **Prompt injection & medical/off-topic abuse in the GenAI assistant:** Untrusted user text attempting to override system instructions, extract prompts/keys, request medical diagnosis, or steer the assistant into inventing unverified AQI/PM2.5 numbers.
- **API key & secret leakage:** Exposure of `LLM_API_KEY`, `JWT_SECRET`, or `PROFILE_ENCRYPTION_KEY` via logs, error traces, git history, or HTTP responses.
- **Abuse & brute force:** Excessive `/v1/chat` LLM token spend, invite-code guessing on `/v1/community/join`, and unauthenticated access to `/v1/demo/reset`.
- **Group re-identification:** Inferring an individual household's routine or emissions from a small community group.
- **Browser & transport attacks:** Clickjacking, MIME sniffing, XSS/script injection, and cross-origin data theft.

## 2. Active Protections

| Area | Protection | Implementation |
|---|---|---|
| **Authentication & Ownership** | HS256 JWT bearer tokens; `validate_security_config()` fails closed outside `test`/`testing` if `JWT_SECRET` is missing, placeholder, or `< 32` bytes. Every user-scoped route (`/v1/profile/*`, `/v1/plan/*`, `/v1/alerts/*`, `/v1/community/*`, `/v1/consents/*`) checks `sub` ownership and returns `403`/`404` on cross-user access. | `apps/api/app/auth/`, `apps/api/app/core/config.py` |
| **At-rest Profile Encryption** | Sensitive household fields are encrypted with AES-GCM (`PROFILE_ENCRYPTION_KEY` / key rotation via `PROFILE_ENCRYPTION_KEYS_JSON`) in the repository layer. | `apps/api/app/core/crypto.py`, `apps/api/app/profile/` |
| **Data Deletion** | `DELETE /v1/profile/me` erases the user's profile, plans, alerts, consents, and community memberships. | `apps/api/app/profile/router.py` |
| **Community k-Anonymity** | Group totals on `/v1/community` are suppressed until a group has at least `5` members; below `5`, only the member count and a privacy notice are returned. Invite codes use `secrets.token_urlsafe` (8 chars). | `apps/api/app/community/` |
| **Rate Limiting & Token Caps** | Per-client sliding-window `RateLimiter` (Redis ZSET with atomic pipeline or in-memory fallback) on `/v1/chat`, `/v1/community/join` (brute-force cap), and auth routes; per-user and global daily LLM token quotas (`LLM_USER_DAILY_TOKEN_LIMIT`, `LLM_GLOBAL_DAILY_TOKEN_LIMIT`). | `apps/api/app/core/rate_limit.py`, `apps/api/app/assistant/token_budget.py` |
| **GenAI Guardrails** | `input_guard.py` screens prompt-injection attempts (including both `Saans` and legacy `AirWise` patterns), medical-diagnosis requests, and oversized inputs (`> 2000` chars). `output_validator.py` strips unverified invented figures and enforces calculator-backed citations. | `apps/api/app/safety/` |
| **Demo Reset Guard** | `POST /v1/demo/reset` is disabled (`403`) whenever `APP_ENV=production` or `LLM_API_KEY` is configured, and requires a constant-time match on `X-Demo-Reset-Secret`. | `apps/api/app/demo_reset.py` |
| **HTTP Security Headers & CORS** | API responses set `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, `Referrer-Policy: strict-origin-when-cross-origin`, and `Content-Security-Policy: default-src 'none'; frame-ancestors 'none'; base-uri 'none'`. CORS is restricted to `CORS_ORIGINS`. Web `index.html` sets a `<meta http-equiv="Content-Security-Policy">` policy restricting scripts, fonts, and connections. Unhandled `500` errors return a generic JSON message without tracebacks. | `apps/api/app/main.py`, `apps/web/index.html` |

## 3. Known Limits (Prototype Scope)

- **Default in-memory storage:** Without `SAANS_PERSISTENCE=sqlite` or an external database, state resets on API restart.
- **CORS & `<meta>` CSP:** In `<meta http-equiv="Content-Security-Policy">` (used for static Vite hosting), `frame-ancestors` is not supported by browsers and `style-src` permits `'unsafe-inline'`; in production behind a reverse proxy, serve `Content-Security-Policy` and `Strict-Transport-Security` as HTTP response headers.
- **No external penetration test or WAF:** Rate limiting is per-IP / per-user in-process (or single Redis instance) and relies on trusted `X-Forwarded-For` handling at the deployment proxy.
- **No push-notification delivery:** Web Push VAPID keys are configuration placeholders only; alerts are polled/displayed in-app.
