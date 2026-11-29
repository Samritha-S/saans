# Saans

> **Plan your family's day around the air.**

GenAI assistant helping families and communities navigate severe winter smog and urban air pollution.

**About Saans:** Saans (Hindi for breath) helps families plan their day around the air — combining local air quality, low-emission routines, indoor air hacks, and privacy-first neighbourhood totals.

## Structure

- `apps/web` — React + Vite + TypeScript PWA
- `apps/api` — FastAPI modular monolith backend
- `packages/shared` — Shared TypeScript types
- `prompts` — Versioned LLM prompt assets
- `kb` — Curated, approved knowledge base documents
- `infra` — Docker Compose and infrastructure configs
- `docs` — Architecture (`docs/ARCHITECTURE.md`), folder layout (`docs/CODE_STRUCTURE.md`), security (`docs/SECURITY.md`), and scorecard (`docs/SCORECARD.md`)
- `CONTRIBUTING.md` — How to run, test, and lint the backend and web app

## Quickstart (Fresh Clone)

1. Clone the repository and enter it: `git clone <repo-url> && cd ABC-placeholder`
2. Copy `.env.example` to `.env` (and optionally `apps/api/.env`; leave `LLM_API_KEY` blank for demo mode or set a Google Gemini key for live chat).
3. Create the Python venv and install API dependencies:
   `cd apps/api && python -m venv .venv && .\.venv\Scripts\python.exe -m pip install -e ".[dev]"`
4. Install Web dependencies: `cd ..\..\apps\web && npm install`
5. Return to repo root and start API + Web together: `cd ..\.. && .\scripts\dev.ps1`
6. Open `http://localhost:5173` in your browser (API docs at `http://localhost:8000/docs`).
7. Run API tests: `cd apps/api && .\.venv\Scripts\python.exe -m pytest -v`
8. Run Web tests & production build: `cd apps/web && npm test && npm run build`

## Privacy & DPDP Act 2023 Design Decisions (Pending Legal Review)

- **Children's Data (under 13):** Households containing members in the `0-5` or `6-12` age bands default to **on-device storage** for member records. Server-side persistence of member data for under-13 children is skipped unless `child_data_confirmed=true` (explicit parental/guardian confirmation) is provided.
- **Anonymous-First:** Users can browse AQI and maintain a local/anonymous session using a client-held device secret that mints short-lived (60-minute) JWTs.
- **Coarse Location & Encrypted Sensitivity:** Locations are coarsened to ~1.1 km grid cells by default, and health-sensitivity flags are encrypted at the application level with `key_id` rotation and fail-closed key validation.
- **Prototype Storage:** Profiles, consents, plans, alerts, and neighbourhood groups run in memory by default (`InMemoryProfileRepository`). `SqlAlchemyProfileRepository` (`apps/api/roadmap/sqlalchemy_profile_repository.py`) is kept in the roadmap folder as the Postgres adapter.

## Safety Evaluation Note

- `apps/api/tests/safety/emergency_tuning.txt` is a **tuning set for developer debugging only** — numbers on the tuning set are **NOT** a recall measurement. Release-gate recall is measured only on an independent held-out set (see `docs/safety.md` and `scripts/eval_heldout.py`).



## Problem Statement Alignment

| Problem Statement Phrase | Web Screen(s) | API Route(s) | Automated Test(s) | Known Limits |
|---|---|---|---|---|
| **Low-emission daily routines** | `Today` & `Plan` (`TodayScreen.tsx`, `PlanScreen.tsx`) | `GET /v1/plan/today`, `POST /v1/plan/actions/{action_id}` | `apps/api/tests/test_plan_endpoints.py`, `apps/api/tests/test_assistant_and_planner.py` | Rule-based routine templates; no live calendar integration |
| **Indoor air quality hacks** | `Indoor` (`IndoorScreen.tsx`) & `Ask` (`ChatScreen.tsx`) | `POST /v1/chat`, `GET /v1/impact/purifier` | `apps/api/tests/test_kb_retrieval.py`, `apps/api/tests/test_calculator.py` | Filter/CADR math uses documented indoor-box assumptions |
| **Sustainable alternatives** | `Plan` & `More -> Community` (`PlanScreen.tsx`, `CommunityScreen.tsx`) | `GET /v1/plan/today`, `POST /v1/community/groups/{code}/challenge` | `apps/api/tests/test_plan_endpoints.py`, `apps/api/tests/test_community.py` | Alternatives are curated per city/lifestyle rather than priced dynamically |
| **Tailored to location and lifestyle** | `Setup` (`OnboardingFlow.tsx`), `Settings` (`SettingsScreen.tsx`) | `PUT /v1/profile`, `GET /v1/air/current`, `GET /v1/air/forecast` | `apps/api/tests/test_profile_and_privacy.py`, `apps/api/tests/test_air_endpoints.py` | City lookup covers curated Indian cities + coarse ~1.1 km cells |
| **Clearly explaining direct impact** | `Impact` (`ImpactScreen.tsx`) & `Ask` citations | `GET /v1/impact/daily`, `GET /v1/summary/weekly` | `apps/api/tests/test_calculator.py`, `apps/api/tests/test_chat_endpoint.py` | Calculator numbers use deterministic equations; `measured_literature` constants are unverified placeholders |
| **Families and communities** | `Setup` household members, `More -> Community` (`CommunityScreen.tsx`) | `PUT /v1/profile`, `POST /v1/community/groups`, `POST /v1/community/groups/join` | `apps/api/tests/test_community.py`, `apps/web/src/components/CommunityScreen.test.tsx` | Aggregates suppressed below 5 members; groups are aggregate-only in memory |

## Accessibility

Saans targets **WCAG 2.1 AA** across all screens (`Today`, `Plan`, `Ask`, `Impact`, `Indoor`, `Community`, `Settings`, `Setup`):

- **Keyboard & Screen Readers:** Includes a `Skip to main content` link targeting `#main-content`, visible `:focus-visible` outlines, `aria-current="page"` navigation state, and `Escape`-to-close modal sheets (`Sheet.tsx`).
- **Low-Vision & Simple Mode:** Supports Normal / Large / Extra-Large text scaling, High Contrast mode, Simple mode, and `@media (prefers-reduced-motion: reduce)` (`--motion-fast: 0ms`, `--motion-base: 0ms`).
- **Emergency Access:** Keeps the `112` emergency notice and prototype disclaimer visible across screens.
- **Verification:** Covered by `axe-core` + keyboard + reduced-motion tests in `apps/web/src/a11y.test.tsx` and Lighthouse Accessibility audits (`100`).
