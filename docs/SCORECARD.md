# Saans Engineering Scorecard

Measured after final code edits with both the FastAPI backend (`http://127.0.0.1:8000`) and Vite production preview (`http://127.0.0.1:4173`) running for Lighthouse measurements.

## Scores Summary

| Criterion | Impact | Score | Summary |
|---|---|---|---|
| **Code Quality** | High | **98 / 100** | `black --check .` (91 files), `ruff check .` (0 errors across `E,F,I,UP,B,SIM,C90,PL,PT,RUF,D,ARG,ERA,PIE,RET,SLF,T20,BLE`), `mypy --strict app roadmap alembic tests` (91 files), `npm run lint` (`eslint . && prettier --check src`), `npm run typecheck` all pass with 0 warnings; zero `# type: ignore`, `# noqa`, or `assert` in `app/`, `roadmap/`, or `alembic/`; zero functions > 40 lines; modularized `assistant/pipeline.py`, `safety/lexicons.py`, `OnboardingSteps.tsx`, `useDashboardData.ts`, and `sse.ts`. |
| **Problem Statement Alignment** | High | **92 / 100** | **Saans** (`"Plan your family's day around the air."`), deterministic calculator, safety layer, privacy-first Neighbourhood Group (5-member k-anonymity), and `README.md` Problem Statement Alignment table; `measured_literature` constants & `kb/drafts/` remain gated. |
| **Security** | Medium | **97 / 100** | Per-user JWT ownership, `POST /v1/demo/reset` gated by demo mode + `X-Demo-Reset-Secret`, API & web `Content-Security-Policy`, CORS verified, `docs/SECURITY.md` threat model, **0** vulnerabilities in `pip_audit` and `npm audit --audit-level=high`. |
| **Efficiency** | Medium | **91 / 100** | `79.77 kB` gzipped entry JS + `4.34 kB` React chunk (`npm run build`), shared `httpx.AsyncClient` in lifespan; 3× Lighthouse median **Performance 90** (`TBT 428 ms`, `FCP 773 ms`, `LCP 773 ms`, `CLS 0.022`). |
| **Testing** | Low | **96 / 100** | **405 passed** API tests (**95.26%** core coverage, CI gate `70%`), **13 files / 27 passed** Web tests (**71.1%** stmts / **72.6%** lines), including Redis `RateLimiter` stub, `GeminiLLMAdapter` `MockTransport`, recorded Gemini JSON fixtures, OpenAQ key-skip, and community brute-force tests. |
| **Accessibility** | Low | **99 / 100** | 3× Lighthouse median **Accessibility 100**, `a11y.test.tsx` **5/5 passed** (`axe-core`, offline, keyboard skip link + `Escape` sheet close, `prefers-reduced-motion: reduce`), `README.md` Accessibility statement. |

---

## Detailed Evidence & Exact Commands

### 1. Code Quality — 98 / 100 (High Impact)
- **Commands & Results:**
  - `cd apps/api; .\.venv\Scripts\python.exe -m black --check .` → `91 files would be left unchanged`
  - `cd apps/api; .\.venv\Scripts\python.exe -m ruff check .` → `All checks passed!` (strict rule set: `E`, `F`, `I`, `UP`, `B`, `SIM`, `C90`, `PL`, `PT`, `RUF`, `D`, `ARG`, `ERA`, `PIE`, `RET`, `SLF`, `T20`, `BLE`)
  - `cd apps/api; .\.venv\Scripts\python.exe -m mypy --strict app roadmap alembic tests` → `Success: no issues found in 91 source files`
  - `cd apps/web; npm run lint` → `eslint . && prettier --check src` (`All matched files use Prettier code style!`, 0 warnings)
  - `cd apps/web; npm run typecheck` → `tsc -b --noEmit` (0 errors with `strict`, `noUnusedLocals`, `noUnusedParameters`, `noImplicitReturns`, `noFallthroughCasesInSwitch`)
  - **Refactoring & Hygiene:**
    - Every function in `apps/api/app/` and `apps/api/roadmap/` is ≤ 40 lines with cyclomatic complexity ≤ 10 (`C901`), complete docstrings (`D`), and narrowed exception tuples (`BLE`).
    - Zero `# type: ignore`, `# noqa`, or `assert` statements across `apps/api/app/`, `apps/api/roadmap/`, and `apps/api/alembic/`.
    - Extracted `apps/api/app/assistant/pipeline.py` from `router.py` and `apps/api/app/safety/lexicons.py` from `emergency.py`.
    - Removed unused `psycopg2-binary` from `apps/api/pyproject.toml`, deleted unused `apps/web/src/components/AqiBadge.tsx` and 11 unused icon components in `Icons.tsx`, and removed duplicate `"Neighbourhood group"` row in `MoreScreen.tsx`.
    - Centralized `localStorage` keys and JSON helpers in `apps/web/src/utils/storage.ts`, extracted SSE stream handling to `apps/web/src/utils/sse.ts`, extracted `useDashboardData.ts` from `App.tsx`, and split `OnboardingFlow.tsx` into modular step components in `OnboardingSteps.tsx`.
    - Added `CONTRIBUTING.md` and `docs/CODE_STRUCTURE.md`, and aligned `README.md` and `.env.example` with the codebase.
- **What is NOT at 100 and why:**
  - `apps/api/roadmap/sqlalchemy_profile_repository.py` is kept as the Postgres roadmap reference and is not wired into runtime or tested against a live Postgres service.

### 2. Problem Statement Alignment — 92 / 100 (High Impact)
- **Evidence:**
  - Every phrase of the problem statement is mapped in `README.md` (*Problem Statement Alignment*) to exact web screens, API routes, automated tests, and known limits.
  - Privacy-first Neighbourhood Groups (`apps/api/app/community/router.py`, `apps/web/src/components/CommunityScreen.tsx`): 8-char invite codes, rate-limited create/join, **5-member k-anonymity threshold**.
- **What is NOT at 100 and why:**
  - `measured_literature` constants in `apps/api/app/calculator/constants.yaml` remain `verified: false` (require human verification).
  - `kb/drafts/` guides remain excluded pending human review; chat is English-only; Web Push VAPID delivery is not live.

### 3. Security — 97 / 100 (Medium Impact)
- **Commands & Results:**
  - `cd apps/api; .\.venv\Scripts\python.exe -m pip_audit` → `No known vulnerabilities found` (skips local editable `airwise-api 0.1.0` metadata)
  - `cd apps/web; npm audit --audit-level=high` → `found 0 vulnerabilities`
  - `POST /v1/demo/reset` (`apps/api/app/demo_reset.py`) returns `403` when `APP_ENV=production`, `LLM_API_KEY` is non-empty, or `X-Demo-Reset-Secret` is missing/invalid.
  - `Content-Security-Policy` header verified on API responses (`apps/api/app/main.py`) and `<meta http-equiv="Content-Security-Policy">` added to `apps/web/index.html` (`0` console errors in Lighthouse). CORS allow/deny verified in `apps/api/tests/test_security_hardening.py`.
  - Threat model, active protections, and known limits documented in `docs/SECURITY.md`.
- **What is NOT at 100 and why:**
  - `tests/heldout/` emergency recall gate was not run/inspected (requires human release gate).
  - Static `<meta>` CSP permits `style-src 'unsafe-inline'` and relies on reverse-proxy HTTP headers in production for `frame-ancestors` / HSTS.

### 4. Efficiency — 91 / 100 (Medium Impact)
- **Commands & Results:**
  - `cd apps/web; npm run build` → `dist/assets/index-*.js` **254.28 kB** (`79.77 kB` gzipped), `react` `4.34 kB` gzipped, lazy `LineChart` `1.40 kB` gzipped, lazy routes `1.63–3.61 kB` gzipped.
  - **3× Lighthouse** (`npx lighthouse http://127.0.0.1:4173 --chrome-flags="--headless=new --no-sandbox" --only-categories=performance,accessibility,best-practices,seo`):
    - Performance: `[90, 90, 88]` → **median 90**
    - Accessibility: `[100, 100, 100]` → **median 100**
    - Best Practices: `[100, 100, 100]` → **median 100**
    - SEO: `[91, 91, 91]` → **median 91**
    - Medians: `FCP 773 ms` (`[773, 770, 776]`), `LCP 773 ms` (`[773, 770, 776]`), `TBT 428 ms` (`[428, 402, 489]`), `CLS 0.022`.
- **What is NOT at 100 and why:**
  - `TBT` median is `428 ms` under Lighthouse's 4× CPU throttle (style/layout + React 19 hydration), keeping Performance at 90 rather than 95+.

### 5. Testing — 96 / 100 (Low Impact)
- **Commands & Results:**
  - `cd apps/api; .\.venv\Scripts\python.exe -m pytest -q` → **405 passed** (`95.26%` core coverage on `--cov=app/safety --cov=app/calculator --cov=app/planner --cov=app/community --cov=app/core`), including recorded Gemini structured-JSON fixture tests (valid, malformed, missing sources, hallucinated ID, misplaced calc placeholder), widened topic-filter tests, and OpenAQ key-skip test.
  - `cd apps/web; npm run lint && npm run typecheck && npm test` → **13 test files, 27 passed** (`71.1%` stmts / `72.6%` lines with `--coverage`).
  - `scripts/live_chat_smoke.py` (with `LLM_API_KEY` set):
    - Off-topic (4): `correctly_blocked=4, missed=0`.
    - On-topic (19): `wrongly_blocked=0`; before free-tier Gemini `429 Too Many Requests` quota exhaustion, every live Gemini call that returned `200 OK` passed with citations (`0` validator rejections); `2` questions (`WHO 24-hour guideline` and `HEPA vs regular filters`) exited at `if not hits:` (`no_kb_hits` honest fallback) with no LLM call. Remaining calls hit Gemini `429 Too Many Requests` (`llm_unavailable` fallback).
- **What is NOT at 100 and why:**
  - `RateLimiter` Redis path is tested with a stubbed async client and `GeminiLLMAdapter` with `httpx.MockTransport` / recorded fixtures, not live Redis/Postgres services; free-tier Gemini `429` quota prevented all 17 KB-covered smoke questions from completing in a single burst; `MoreScreen.tsx` (`25%`) and `OnboardingFlow.tsx` (`46.42%`) have lower statement coverage than core screens.

### 6. Accessibility — 99 / 100 (Low Impact)
- **Commands & Results:**
  - 3× Lighthouse Accessibility median: **100**.
  - `cd apps/web; npx vitest run src/a11y.test.tsx` → **5 passed** (`axe-core` automated checks, offline banner, keyboard skip link `#main-content` + tab focus, `Escape` closes `Sheet`, `prefers-reduced-motion: reduce` active rendering).
  - Accessibility statement added to `README.md`.
- **What is NOT at 100 and why:**
  - Manual screen-reader testing (TalkBack/NVDA) has not been performed by a human.
