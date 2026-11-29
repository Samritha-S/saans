# AirWise Engineering Scorecard

Measured after final edits (`847436b` + `docs/SCORECARD.md`). Both API (`127.0.0.1:8000`) and Web production preview (`localhost:4173`) were running during browser and Lighthouse measurements.

## Scores Summary

| Criterion | Impact | Score | Summary |
|---|---|---|---|
| **Code Quality** | High | **92 / 100** | Strict typing (`mypy --strict`, `tsc -b`), zero lint/format errors, `ToolExecutor` wired, dead title-rewrite no-op removed, `SqlAlchemyProfileRepository` documented as roadmap. |
| **Problem Statement Alignment** | High | **90 / 100** | Deterministic calculator, safety layer, grounded chat, location/lifestyle/cooking/budget/community plan rules, exposure-based wording, privacy-first Neighbourhood Group + No-burn week; draft KB & `measured_literature` remain gated. |
| **Security** | Medium | **91 / 100** | Per-user JWT ownership on `/v1/plan/*`, `/v1/alerts/*`, `/v1/community/*`, `/v1/profile/*`; `cryptography` upgraded to `50.0.2` (0 prod CVEs in `pip-audit` & `npm audit --omit=dev`); 6 dev-only advisories remain. |
| **Efficiency** | Medium | **88 / 100** | `79.44 kB` gzipped entry JS + `4.34 kB` React chunk (well under 200 KB), lazy `LineChart` & routes, shared `httpx.AsyncClient` in lifespan; Lighthouse Performance **86** (FCP/LCP `0.8 s`, TBT `570 ms` under 4× CPU throttle). |
| **Testing** | Low | **94 / 100** | **394/394** API tests (including cross-user 403 isolation, community, shared HTTP client, 62-question KB eval), **23/23** Web tests (including full-screen `axe` in normal/`xlarge`/high-contrast, `CommunityScreen`, `bannedCopy`), **12/12** headless Chrome UX checks. |
| **Accessibility** | Low | **98 / 100** | Lighthouse Accessibility **100** (fixed 24h ribbon target sizes to `>= 26×48px`), `axe-core` clean across all screens in normal/`xlarge`/high-contrast, 0 horizontal overflow at 375px. |

---

## Detailed Evidence & Honest Gaps

### 1. Code Quality — 92 / 100 (High Impact)
- **Evidence:**
  - API: `ruff check .` (`0` errors), `black --check .` (clean), `mypy app` (`Success: no issues found in 67 source files`).
  - Web: `npm run lint` (`eslint . && prettier --check src` — 0 errors), `npm run typecheck` (`tsc -b --noEmit` — 0 errors).
  - Resolved dead code: wired `ToolExecutor` + `TOOL_DEFINITIONS` into live `GeminiLLMAdapter` path (`apps/api/app/assistant/router.py`), removed `_optional_rewrite_titles` no-op (`apps/api/app/planner/router.py`), documented `InMemoryProfileRepository` default vs `SqlAlchemyProfileRepository` Postgres roadmap (`README.md`).
- **What is NOT at 100 and why:**
  - `chat_stream` (`apps/api/app/assistant/router.py`) remains a ~210-line nested async generator.
  - `SqlAlchemyProfileRepository` (`apps/api/app/profile/repository.py`) is not wired behind a live Postgres pool yet.

### 2. Problem Statement Alignment — 90 / 100 (High Impact)
- **Evidence:**
  - **Honesty & wording:** Replaced `"safe to go out"` / `"good time"` phrasing in `AirDayRibbon.tsx` with exposure-based wording (`"Lower exposure than other hours today."`, `"High exposure hour; use the least bad time today if you must go out."`), enforced by `apps/web/src/bannedCopy.test.ts`; `copy.ts` preserves `"not yet verified"` / `"rough estimate"` uncertainty disclosures.
  - **KB 62-question evaluation (`apps/api/tests/test_kb_retrieval.py`):** `43/44` covered queries matched expected document, `8/8` original out-of-scope queries returned `[]`, and `10/10` new off-topic queries (recipes, cricket, politics, medication doses) returned `[]`.
  - **Privacy-first Communities:** `apps/api/app/community/router.py` + `apps/web/src/components/CommunityScreen.tsx` + `docs/screenshots/after_community.png` — invite-code neighbourhood groups showing only anonymous aggregates (`member_count`, `avg_aqi`, `following_plan_count`, `No-burn week` counter), rate-limited (`5/min` create, `10/min` join), zero names/photos/PII.
- **What is NOT at 100 and why:**
  - `measured_literature` constants in `apps/api/app/calculator/constants.yaml` remain `verified: false` (requires human verification), keeping dependent estimates `low` confidence and `calc_cooking_switch` disabled.
  - `kb/drafts/` guides (`mask_fit.md`, `purifier_care.md`, `ventilation_timing.md`) remain excluded until human clinical/editorial review.
  - Chat & UI are English-only; Web Push VAPID delivery is not live.

### 3. Security — 91 / 100 (Medium Impact)
- **Evidence:**
  - Per-user JWT ownership enforced on `/v1/plan/*` (`apps/api/app/planner/router.py`, `repository.py`), `/v1/alerts/*` (`apps/api/app/alerts/router.py`), `/v1/community/*`, and `/v1/profile/*` — verified by cross-user `403` tests in `test_plan_endpoints.py`, `test_alerts.py`, and `test_community.py`.
  - `pip-audit`: upgraded `pip` (`26.3`) and `cryptography` (`50.0.2`, updated `pyproject.toml`), reducing findings from **26 vulnerabilities in 4 packages** to **6 vulnerabilities in 2 dev-only packages** (`black 24.10.0`, `pytest 8.4.2`) — **0 production Python CVEs**.
  - `npm audit --omit=dev`: **0 production vulnerabilities**. Full `npm audit` reports **6 dev-only advisories** (`vitest@2.1.8` and its transitive `@vitest/mocker`, `esbuild`, `tinypool`, `vite`, `vite-node`), all requiring a breaking major upgrade to `vitest@5.1.2`.
  - Security headers (`X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, `Referrer-Policy`), `ChatRequest` field bounds (`max_length=2000`), and non-leaking RFC 7807 `500` handler verified in `apps/api/tests/test_security_hardening.py`.
- **What is NOT at 100 and why:**
  - 6 dev-only `vitest` advisories and 2 dev-only Python tool advisories (`black`, `pytest`) remain.
  - `tests/heldout/` emergency recall gate was not run/inspected (prohibited by rules; requires human release gate).

### 4. Efficiency — 88 / 100 (Medium Impact)
- **Evidence:**
  - Shared `httpx.AsyncClient` created in FastAPI lifespan (`apps/api/app/core/http_client.py`, `main.py`) with `10s`/`3s` timeouts and `40`/`15` connection limits, reused across `OpenAQAdapter`, `WaqiAdapter`, `OpenMeteoAdapter`, and `GeminiLLMAdapter` (verified by `test_shared_http_client_lifespan_reused_and_closed`).
  - Production bundle (`vite build`): `index` **79.44 kB** gzipped + `react` **4.34 kB** gzipped + lazy `LineChart` (**1.40 kB**) + lazy routes (**1.59–3.62 kB**).
  - **Lighthouse (production preview `http://localhost:4173` + API `http://127.0.0.1:8000`):**
    - **Before:** Performance `86`, Accessibility `96` (`target-size`), Best Practices `96`, SEO `91` (`FCP 0.8 s, LCP 0.8 s, CLS 0.032, TBT 550 ms`).
    - **After:** Performance `86`, **Accessibility `100`**, Best Practices `96`, SEO `91` (`FCP 0.8 s, LCP 0.8 s, CLS 0.023, TBT 570 ms`).
- **What is NOT at 100 and why:**
  - Lighthouse Performance stayed at **86** (4 points below 90) because React 19 initial hydration + 24-button ribbon mount yields `TBT 570 ms` under Lighthouse's 4× CPU slowdown, even though `FCP` and `LCP` are both `0.8 s`.
  - `AirQualityService` does not wire a live Redis instance when running without Docker Redis.

### 5. Testing — 94 / 100 (Low Impact)
- **Evidence:**
  - API `pytest -q`: **394 passed** in 47.78s.
  - Web `vitest run --run`: **12 test files, 23 tests passed** in 29.93s.
  - Headless Chrome 6-task + `xlarge` walkthrough: **12/12 passed**.
- **What is NOT at 100 and why:**
  - `SqlAlchemyProfileRepository`, `RateLimiter` Redis path, and live `GeminiLLMAdapter` HTTP calls are not exercised against live Postgres/Redis/Gemini in CI.

### 6. Accessibility — 98 / 100 (Low Impact)
- **Evidence:**
  - Lighthouse Accessibility: **100** (up from 96 after switching `AirDayRibbon` to 12-column mobile rows so every hour block is `>= 26×48px`).
  - `apps/web/src/a11y.test.tsx`: `axe-core` passes with 0 violations on `App`, `IndoorScreen`, `ChatScreen`, `CommunityScreen`, `PlanScreen`, `ImpactScreen`, `MoreScreen`, `SettingsScreen`, and `OnboardingFlow` across `normal`, `xlarge`, and `high`-contrast modes.
- **What is NOT at 100 and why:**
  - Manual screen-reader testing (TalkBack/NVDA) has not been performed by a human.
