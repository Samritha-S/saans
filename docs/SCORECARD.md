# AirWise Engineering Scorecard

Measured after final polish edits (`bdabe79` / `6e90c06` + `docs/`). Both API (`127.0.0.1:8000`) and Web production preview (`localhost:4173`) were running during browser and Lighthouse measurements.

## Scores Summary

| Criterion | Impact | Score | Summary |
|---|---|---|---|
| **Code Quality** | High | **95 / 100** | `chat_stream` split into 5 typed, unit-tested helpers; strict `ruff` (`C901`), `mypy --strict` (67 files), `eslint`, `prettier`, `tsc -b` all green; `ToolExecutor` wired; `SqlAlchemyProfileRepository` documented as roadmap. |
| **Problem Statement Alignment** | High | **92 / 100** | Deterministic calculator, safety layer, **62/62** KB eval (`44/44` covered, `18/18` off-topic empty), exposure-based wording, privacy-first Neighbourhood Group (5-member k-anonymity threshold, 8-char invite codes, No-burn week); draft KB & `measured_literature` remain gated. |
| **Security** | Medium | **96 / 100** | Per-user JWT ownership on `/v1/plan/*`, `/v1/alerts/*`, `/v1/community/*`, `/v1/profile/*`; **0 known vulnerabilities** in both `pip-audit` and `npm audit`; security headers, input bounds, and non-leaking RFC 7807 `500` handler. |
| **Efficiency** | Medium | **89 / 100** | `79.49 kB` gzipped entry JS + `4.34 kB` React chunk (`< 200 KB`), lazy `LineChart` & routes, `content-visibility: auto`, shared `httpx.AsyncClient` in lifespan; Lighthouse Performance **87** (`FCP 0.8 s, LCP 0.8 s, CLS 0.023, TBT 510 ms`). |
| **Testing** | Low | **95 / 100** | **395/395** API tests, **23/23** Web tests (including full-screen `axe` in normal/`xlarge`/high-contrast, `CommunityScreen`, `bannedCopy`), **12/12** headless Chrome UX checks. |
| **Accessibility** | Low | **99 / 100** | Lighthouse Accessibility **100** (`54×44px` ribbon touch targets at 375px), `axe-core` clean across all screens in normal/`xlarge`/high-contrast, 0 horizontal overflow at 375px. |

---

## Detailed Evidence & Honest Gaps

### 1. Code Quality — 95 / 100 (High Impact)
- **Evidence:**
  - API: `ruff check .` (`0` errors), `ruff check --select E,F,I,UP,B,SIM,C901 app/assistant/router.py` (`0` errors), `mypy app` (`Success: no issues found in 67 source files`).
  - Web: `npm run lint` (`eslint . && prettier --check src` — 0 errors), `npm run typecheck` (`tsc -b --noEmit` — 0 errors).
  - `chat_stream` (`apps/api/app/assistant/router.py`) split into 5 typed helpers: `_run_safety_triage`, `_compute_city_exposure`, `_generate_draft_answer`, `_validate_and_render_answer`, `_format_sse_events`, tested individually by `test_chat_stream_helpers_individually`.
- **What is NOT at 100 and why:**
  - `black --check .` (upgraded to `26.10.1` for `pip-audit`) flags 3 untouched files (`stations.py`, `seed.py`, `ingestion.py`) for minor style reformatting.
  - `SqlAlchemyProfileRepository` (`apps/api/app/profile/repository.py`) remains a roadmap adapter (file/SQLite persistence was intentionally skipped to avoid unencrypted-at-rest health-sensitivity PII and concurrency risk).

### 2. Problem Statement Alignment — 92 / 100 (High Impact)
- **Evidence:**
  - **KB 62-question evaluation (`apps/api/tests/test_kb_retrieval.py`):** **44/44** covered queries matched (`"What percentage of the world lives where WHO guidelines are not met?"` fixed by preserving uppercase `WHO` and `worldwide`→`world`), **8/8** original out-of-scope queries returned `[]`, and **10/10** extra off-topic queries returned `[]`.
  - **Privacy-first Communities (`apps/api/app/community/router.py`, `apps/web/src/components/CommunityScreen.tsx`):** 8-character invite codes (`~41.4` bits entropy via `secrets.choice`), rate-limited create (`5/min`) and join (`10/min`), and **5-member k-anonymity threshold** (`aggregates_hidden: true` below 5 members, showing `"Not enough members yet to show group totals."`).
- **What is NOT at 100 and why:**
  - `measured_literature` constants in `apps/api/app/calculator/constants.yaml` remain `verified: false` (requires human verification).
  - `kb/drafts/` guides remain excluded until human clinical/editorial review; chat is English-only; Web Push VAPID delivery is not live.

### 3. Security — 96 / 100 (Medium Impact)
- **Evidence:**
  - Per-user JWT ownership enforced on `/v1/plan/*`, `/v1/alerts/*`, `/v1/community/*`, `/v1/profile/*` (`test_plan_endpoints.py`, `test_alerts.py`, `test_community.py`).
  - `pip-audit`: **`No known vulnerabilities found`** (upgraded `pip`, `cryptography`, `black`, `pytest`, `pytest-asyncio`).
  - `npm audit`: **`found 0 vulnerabilities`** (upgraded `vitest` to `5.1.2`).
- **What is NOT at 100 and why:**
  - `tests/heldout/` emergency recall gate was not run/inspected (prohibited by rules; requires human release gate).

### 4. Efficiency — 89 / 100 (Medium Impact)
- **Evidence:**
  - Shared `httpx.AsyncClient` in FastAPI lifespan (`apps/api/app/core/http_client.py`, `test_shared_http_client_lifespan_reused_and_closed`).
  - Production bundle: `index` **79.49 kB** gzipped + `react` **4.34 kB** gzipped + lazy `LineChart` (**1.40 kB**) + lazy routes (**1.59–3.62 kB**).
  - **Lighthouse (mobile, production preview `http://localhost:4173` + API `http://127.0.0.1:8000`):**
    - **Before:** Performance `86`, Accessibility `96`, Best Practices `96`, SEO `91` (`FCP 0.8 s, LCP 0.8 s, CLS 0.032, TBT 550 ms`).
    - **After:** Performance `87`, **Accessibility `100`**, Best Practices `96`, SEO `91` (`FCP 0.8 s, LCP 0.8 s, CLS 0.023, TBT 510 ms`).
- **What is NOT at 100 and why:**
  - Lighthouse Performance is **87** (3 points below 90) because React 19 initial hydration + 24-button ribbon mount yields `TBT 510 ms` under Lighthouse's 4× CPU throttle (`FCP` and `LCP` are both `0.8 s`).

### 5. Testing — 95 / 100 (Low Impact)
- **Evidence:**
  - API `pytest -q`: **395 passed** in 77.88s.
  - Web `vitest run --no-file-parallelism`: **12 test files, 23 tests passed** in 117.10s.
  - Headless Chrome 6-task + `xlarge` walkthrough: **12/12 passed**.
- **What is NOT at 100 and why:**
  - `SqlAlchemyProfileRepository`, `RateLimiter` Redis path, and live `GeminiLLMAdapter` HTTP calls are not tested against live Postgres/Redis/Gemini.

### 6. Accessibility — 99 / 100 (Low Impact)
- **Evidence:**
  - Lighthouse Accessibility: **100** (`grid-cols-6` on mobile gives `54×44px` touch targets on all 24 ribbon blocks at 375px).
  - `apps/web/src/a11y.test.tsx`: `axe-core` passes with 0 violations on all 9 screens across `normal`, `xlarge`, and `high`-contrast modes.
- **What is NOT at 100 and why:**
  - Manual screen-reader testing (TalkBack/NVDA) has not been performed by a human.
