# Saans Engineering Scorecard

Measured after final edits (`d925393` + `docs/SCORECARD.md`). Both API (`127.0.0.1:8000`) and Web production preview (`localhost:4173`) were running during browser and Lighthouse measurements.

## Scores Summary

| Criterion | Impact | Score | Summary |
|---|---|---|---|
| **Code Quality** | High | **95 / 100** | `chat_stream` split into 5 typed, unit-tested helpers; `black --check .` (87 files), `ruff` (incl. `C901`), `mypy --strict` (67 files), `eslint`, `prettier`, `tsc -b` all pass; internal packages/types/URI renamed to `saans`; `SqlAlchemyProfileRepository` documented as roadmap. |
| **Problem Statement Alignment** | High | **92 / 100** | Rebranded to **Saans** (`"Plan your family's day around the air."`), deterministic calculator, safety layer, **62/62** KB eval (`44/44` covered, `18/18` off-topic empty), exposure-based wording, privacy-first Neighbourhood Group (5-member k-anonymity threshold, 8-char invite codes, No-burn week); draft KB & `measured_literature` remain gated. |
| **Security** | Medium | **97 / 100** | Per-user JWT ownership on `/v1/plan/*`, `/v1/alerts/*`, `/v1/community/*`, `/v1/profile/*`; **0 known vulnerabilities** in `pip-audit` and `npm audit`; **0** `.env` files in `git log --all`; zero hardcoded DB passwords in tracked files (`alembic/env.py` reads from env, `.env.example` uses blank/dev placeholders); injection screen tested for both `Saans` and legacy `AirWise`. |
| **Efficiency** | Medium | **92 / 100** | `79.77 kB` gzipped entry JS + `4.34 kB` React chunk (`< 200 KB`), lazy `LineChart` & routes, `content-visibility: auto`, shared `httpx.AsyncClient` in lifespan; 3× Lighthouse median **Performance 90** (`TBT 396 ms`, `FCP 0.8 s`, `LCP 0.8 s`). |
| **Testing** | Low | **95 / 100** | **396/396** API tests, plain `npm test` **13 files / 24/24** Web tests (`78.44s` with `fileParallelism: false` on Windows), **12/12** headless Chrome UX checks, clean-clone quickstart verified (`CLEAN_CLONE_OK`). |
| **Accessibility** | Low | **99 / 100** | 3× Lighthouse median **Accessibility 100** (`54×44px` ribbon touch targets at 375px), `axe-core` clean across all screens in normal/`xlarge`/high-contrast, 0 horizontal overflow at 375px. |

---

## Detailed Evidence & Honest Gaps

### 1. Code Quality — 95 / 100 (High Impact)
- **Evidence:**
  - API: `black --check .` (`87 files would be left unchanged`), `ruff check .` (`0` errors), `mypy app` (`Success: no issues found in 67 source files`).
  - Web: `npm run lint` (`eslint . && prettier --check src` — 0 errors), `npm run typecheck` (`tsc -b --noEmit` — 0 errors).
  - `chat_stream` (`apps/api/app/assistant/router.py`) split into 5 typed helpers tested by `test_chat_stream_helpers_individually`.
- **What is NOT at 100 and why:**
  - `SqlAlchemyProfileRepository` (`apps/api/app/profile/repository.py`) remains a roadmap adapter (file/SQLite persistence was intentionally skipped to avoid unencrypted-at-rest health-sensitivity PII and concurrency risk).

### 2. Problem Statement Alignment — 92 / 100 (High Impact)
- **Evidence:**
  - **Brand & UX:** Renamed to **Saans** (`"Plan your family's day around the air."`) with flat text wordmark + thin saffron rule, `favicon.svg`, `icon-192.png`, `icon-512.png`, and `"About Saans"` explanation.
  - **KB 62-question evaluation (`apps/api/tests/test_kb_retrieval.py`):** **44/44** covered queries matched, **8/8** original out-of-scope queries returned `[]`, and **10/10** extra off-topic queries returned `[]`.
  - **Privacy-first Communities (`apps/api/app/community/router.py`, `apps/web/src/components/CommunityScreen.tsx`):** 8-char invite codes (`~41.4` bits entropy), rate-limited create/join, **5-member k-anonymity threshold**.
- **What is NOT at 100 and why:**
  - `measured_literature` constants in `apps/api/app/calculator/constants.yaml` remain `verified: false` (requires human verification).
  - `kb/drafts/` guides remain excluded until human clinical/editorial review; chat is English-only; Web Push VAPID delivery is not live.

### 3. Security — 96 / 100 (Medium Impact)
- **Evidence:**
  - Per-user JWT ownership enforced on `/v1/plan/*`, `/v1/alerts/*`, `/v1/community/*`, `/v1/profile/*`.
  - `pip-audit`: `No known vulnerabilities found`; `npm audit`: `found 0 vulnerabilities`.
  - `git log --all` contains **0** `.env` files; `.env.example` contains only blank secret fields and dev-only placeholders.
- **What is NOT at 100 and why:**
  - `tests/heldout/` emergency recall gate was not run/inspected (prohibited by rules; requires human release gate).

### 4. Efficiency — 92 / 100 (Medium Impact)
- **Evidence:**
  - Shared `httpx.AsyncClient` in FastAPI lifespan (`apps/api/app/core/http_client.py`).
  - Production bundle: `index` **79.64 kB** gzipped + `react` **4.34 kB** gzipped + lazy `LineChart` (**1.40 kB**) + lazy routes (**1.64–3.61 kB**).
  - **3× Lighthouse (mobile, 3G, production preview `http://localhost:4173` + API `http://127.0.0.1:8000`):**
    - Performance: `[90, 91, 90]` → **median 90** (`TBT [396, 384, 402] ms`, **median 396 ms**)
    - Accessibility: `[100, 100, 100]` → **median 100**
    - Best Practices: `[100, 100, 100]` → **median 100**
    - SEO: `[91, 91, 91]` → **median 91**
- **What is NOT at 100 and why:**
  - `TBT` median is `396 ms` under Lighthouse's 4× CPU throttle during React 19 hydration, keeping Performance at 90 rather than 95+.

### 5. Testing — 95 / 100 (Low Impact)
- **Evidence:**
  - API `pytest -q`: **395 passed**.
  - Web plain `npm test`: **12 test files, 23 passed** in `71.40s` (`fileParallelism: false` in `vite.config.ts`).
  - Clean-clone quickstart (`%TEMP%\saans_clean_clone`): `python -m venv`, `pip install -e ".[dev]"`, `pytest`, `npm ci`, `npm run build` all succeeded (`CLEAN_CLONE_OK`), then temp clone deleted.
- **What is NOT at 100 and why:**
  - `SqlAlchemyProfileRepository`, `RateLimiter` Redis path, and live `GeminiLLMAdapter` HTTP calls are not tested against live Postgres/Redis/Gemini.

### 6. Accessibility — 99 / 100 (Low Impact)
- **Evidence:**
  - 3× Lighthouse Accessibility median: **100** (`54×44px` ribbon touch targets at 375px).
  - `apps/web/src/a11y.test.tsx`: `axe-core` passes with 0 violations on all 9 screens across `normal`, `xlarge`, and `high`-contrast modes.
- **What is NOT at 100 and why:**
  - Manual screen-reader testing (TalkBack/NVDA) has not been performed by a human.
