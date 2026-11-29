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
- **Prototype Storage:** Profiles, consents, plans, alerts, and neighbourhood groups run in memory by default (`InMemoryProfileRepository`). `SqlAlchemyProfileRepository` (`apps/api/app/profile/repository.py`) is retained as the Postgres roadmap adapter.

## Safety Evaluation Note

- `apps/api/tests/safety/emergency_tuning.txt` is a **tuning set for developer debugging only** — numbers on the tuning set are **NOT** a recall measurement. Release-gate recall is measured only on an independent held-out set (see `docs/safety.md` and `scripts/eval_heldout.py`).


