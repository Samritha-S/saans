# AirWise

GenAI assistant helping families navigate severe winter smog and urban air pollution.

## Structure

- `apps/web` — React + Vite + TypeScript PWA
- `apps/api` — FastAPI modular monolith backend
- `packages/shared` — Shared TypeScript types
- `prompts` — Versioned LLM prompt assets
- `kb` — Curated, approved knowledge base documents
- `infra` — Docker Compose and infrastructure configs

## Quickstart

```bash
cp .env.example .env
make up
make migrate
```

## Privacy & DPDP Act 2023 Design Decisions (Pending Legal Review)

- **Children's Data (under 13):** Households containing members in the `0-5` or `6-12` age bands default to **on-device storage** for member records. Server-side persistence of member data for under-13 children is skipped unless `child_data_confirmed=true` (explicit parental/guardian confirmation) is provided.
- **Anonymous-First:** Users can browse AQI and maintain a local/anonymous session using a client-held device secret that mints short-lived (60-minute) JWTs.
- **Coarse Location & Encrypted Sensitivity:** Locations are coarsened to ~1.1 km grid cells by default, and health-sensitivity flags are encrypted at the application level with `key_id` rotation and fail-closed key validation.

## Safety Evaluation Note

- `apps/api/tests/safety/emergency_tuning.txt` is a **tuning set for developer debugging only** — numbers on the tuning set are **NOT** a recall measurement. Release-gate recall is measured only on an independent held-out set (see `docs/safety.md` and `scripts/eval_heldout.py`).


