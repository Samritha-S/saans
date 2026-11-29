# AirWise Engineering Scorecard

Measured after final edits on commit `b465ccf` (plus `docs/`). Both API (`127.0.0.1:8000`) and Web production preview (`localhost:4173`) were running during browser and Lighthouse measurements.

## Scores Summary

| Criterion | Impact | Score | Summary |
|---|---|---|---|
| **Code Quality** | High | **88 / 100** | Clean modular architecture, strict typing (`mypy --strict`, `tsc -b`), zero lint/format errors; some disconnected/unwired modules remain. |
| **Problem Statement Alignment** | High | **85 / 100** | Deterministic calculator, safety layer, grounded chat, location/lifestyle/cooking/budget/community plan rules; draft KB guides & cooking-fuel calculator remain gated/unverified. |
| **Security** | Medium | **84 / 100** | Fail-closed JWT/encryption, PII redaction, security headers, chat rate limit, cascading delete; `/v1/alerts` & `/v1/plan` lack per-user JWT auth and `npm` devDeps have 6 advisories. |
| **Efficiency** | Medium | **86 / 100** | `83.39 kB` gzipped entry JS (well under 200 KB), lazy routes (`1.5–3.6 kB`), concurrent planner fetches, 1.5s chat air timeout; Lighthouse Performance 86 (TBT 550 ms). |
| **Testing** | Low | **90 / 100** | 388/388 API tests, 22/22 Web unit/a11y/contrast/copy tests, 12/12 headless Chrome 6-task UX checks; SQLAlchemy repo & live Gemini path untested. |
| **Accessibility** | Low | **93 / 100** | Lighthouse Accessibility 96, `axe-core` clean, 48px+ touch targets, `xlarge` text & high-contrast & simple modes, zero horizontal overflow at 375px. |

---

## Detailed Evidence & Honest Gaps

### 1. Code Quality — 88 / 100 (High Impact)
- **Evidence:**
  - API `ruff check .` (`0` errors), `black --check .` (`82 files would be left unchanged`), `mypy app` (`Success: no issues found in 64 source files`).
  - Web `npm run lint` (`eslint . && prettier --check src` — 0 errors), `npm run typecheck` (`tsc -b --noEmit` — 0 errors).
  - Clean separation: `apps/api/app/{air_quality,alerts,assistant,auth,calculator,core,kb,planner,profile,safety}/` and `apps/web/src/components/ui/`.
- **What is NOT at 100 and why:**
  - `SqlAlchemyProfileRepository` (`apps/api/app/profile/repository.py`) is implemented but not wired into `auth/router.py` (which uses `InMemoryProfileRepository`).
  - `ToolExecutor` (`apps/api/app/assistant/tools.py`) is defined but not wired into `assistant/router.py` `chat_stream`.
  - `chat_stream` (`apps/api/app/assistant/router.py`) is still a ~200-line nested async generator.
  - `_optional_rewrite_titles` (`apps/api/app/planner/router.py`) is a no-op wrapper around `FakeLLMAdapter`.

### 2. Problem Statement Alignment — 85 / 100 (High Impact)
- **Evidence:**
  - **Location & lifestyle tailoring:** `apps/api/app/planner/router.py` & `rule_engine.py` tailor plans by `city` (e.g., metro vs bus/carpool in Salem), `sensitivity_level`, `has_child`, `has_elderly`, `has_purifier`, `commute_mode`, `cooking_fuel`, and `budget_band`.
  - **Indoor hacks, sustainable alternatives & communities:** `apps/api/app/planner/rules.yaml` includes `clean_cooking_switch_or_vent`, `diy_gap_seal_low_budget`, `low_cost_indoor_cleaning`, `commute_shift_metro_or_bus`, and `community_clean_window_and_no_burn`.
  - **Explaining direct impact:** Every number comes from `apps/api/app/calculator/formulas.py` (`constants.yaml`), `ImpactScreen.tsx` compares usual vs plan exposure, and `PlanScreen` + `ChatScreen` show assumptions and clickable KB citations.
- **What is NOT at 100 and why:**
  - `measured_literature` constants in `apps/api/app/calculator/constants.yaml` remain `verified: false` (requires human/literature verification), capping dependent outputs at `low` (`rough estimate`) and keeping `calc_cooking_switch` disabled.
  - `kb/drafts/` (`mask_fit.md`, `purifier_care.md`, `ventilation_timing.md`) remain excluded until human clinical/editorial review (`kb/ingest.py`).
  - Chat & UI are English-only (Hindi/Tamil marked coming in v1.1).
  - Alerts run in-memory without live Web Push VAPID delivery.

### 3. Security — 84 / 100 (Medium Impact)
- **Evidence:**
  - Fail-closed JWT & encryption key validation outside `test` mode (`apps/api/app/core/config.py`).
  - PII redaction (`apps/api/app/safety/input_guard.py`, `profile/context_builder.py`) and masked `LLM_API_KEY` (`assistant/llm_adapter.py`).
  - Security response headers (`X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, `Referrer-Policy`) in `apps/api/app/main.py`.
  - Rate limiting on auth, profile export/delete, and `POST /v1/chat` (`30/min`).
  - Cascading `DELETE /v1/profile` clears `ProfileRepository` + `InMemoryAlertStore` + browser `localStorage` + React state.
  - `npm audit --omit=dev`: `found 0 vulnerabilities`.
- **What is NOT at 100 and why:**
  - `npm audit` (including devDependencies) reports `6` vulnerabilities (`3 moderate, 1 high, 2 critical` in dev tooling).
  - `pip-audit` is not installed in `apps/api/.venv` (`No module named pip_audit`), so Python dependency CVEs were not scanned automatically.
  - `/v1/alerts/*` and `/v1/plan/*` do not yet enforce per-user JWT ownership.
  - Safety emergency recall on `tests/heldout/` was not run/inspected (prohibited by rules; requires human release gate).

### 4. Efficiency — 86 / 100 (Medium Impact)
- **Evidence:**
  - Production bundle (`vite build`): `index.js` **83.39 kB** gzipped (target `< 200 kB`), CSS **5.39 kB** gzipped, lazy route chunks **1.50–3.60 kB** gzipped.
  - Lighthouse (production preview + live API): **Performance 86**, FCP **0.8 s**, LCP **0.8 s**, CLS **0.032**, TBT **550 ms**.
  - Concurrent `asyncio.gather` in `planner/router.py` and 1.5s bounded air lookup in `assistant/router.py`.
- **What is NOT at 100 and why:**
  - Lighthouse TBT is `550 ms` (preventing 95+ Performance).
  - `OpenAQAdapter`, `WaqiAdapter`, `OpenMeteoAdapter`, and `GeminiLLMAdapter` create a new `httpx.AsyncClient` per request instead of a shared pool.
  - `AirQualityService` does not wire Redis caching when `redis_client` is `None` in router dependencies.

### 5. Testing — 90 / 100 (Low Impact)
- **Evidence:**
  - API `pytest -q`: **388 passed** in 28.78s (including safety red-team, NAQI breakpoints, calculator property tests, KB retrieval, planner, profile/privacy, chat SSE).
  - Web `vitest run --run`: **11 test files, 22 tests passed** in 14.72s (including `axe-core`, `contrast.test.ts`, `noPurple.test.ts`, `tailwindRules.test.ts`, `bannedCopy.test.ts`).
  - Headless Chrome 6-task + `xlarge` text verification (`verify_tasks.mjs`): **12/12 passed** at 375×812.
- **What is NOT at 100 and why:**
  - `SqlAlchemyProfileRepository` and `RateLimiter` Redis path are untested against live Postgres/Redis.
  - `GeminiLLMAdapter` live API path is untested without a key.

### 6. Accessibility — 93 / 100 (Low Impact)
- **Evidence:**
  - Lighthouse **Accessibility 96**, Best Practices **96**, SEO **91**.
  - `axe-core` automated checks pass on `App`, `IndoorScreen`, and `ChatScreen`.
  - Skip link, `aria-current="page"`, 48px+ touch targets, color + shape markers (`AqiMarker`), `Normal`/`Large`/`Extra Large` text sizes, High Contrast mode, Simple mode, zero horizontal overflow at 375px.
- **What is NOT at 100 and why:**
  - Lighthouse Accessibility is 96 (4 points shy of 100); full screen-reader (TalkBack/NVDA) manual testing was not performed.

---

## Raw Command Outputs (Final Run)

- **API (`ruff`, `black`, `mypy`, `pytest`):** `All checks passed!`, `82 files would be left unchanged.`, `Success: no issues found in 64 source files`, `388 passed, 65 warnings in 28.78s`.
- **Web (`npm run lint`, `npm run typecheck`, `npm test`, `npm run build`):** `All matched files use Prettier code style!`, `tsc -b --noEmit` exit 0, `Test Files 11 passed (11), Tests 22 passed (22)`, `dist/assets/index-B9HKVGGQ.js 265.93 kB | gzip: 83.39 kB`.
- **Dependency Audits:** `npm audit --omit=dev` → `found 0 vulnerabilities`; full `npm audit` → `6 vulnerabilities (3 moderate, 1 high, 2 critical)`; `pip-audit` → `No module named pip_audit`.
- **Lighthouse (production preview `http://localhost:4173` + API `http://127.0.0.1:8000`):** `performance: 86, accessibility: 96, best-practices: 96, seo: 91` (`FCP: 0.8 s, LCP: 0.8 s, CLS: 0.032, TBT: 550 ms`).
