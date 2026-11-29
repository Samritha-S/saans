# Saans Code Structure

One-page guide to the repository layout and responsibilities of each folder.

```text
ABC-placeholder/
├── api/                        # Vercel ASGI serverless entrypoint (api/index.py)
├── apps/
│   ├── api/                    # FastAPI modular monolith backend (Python 3.12)
│   │   ├── alembic/            # Database schema migrations (PostGIS + pgvector)
│   │   ├── app/
│   │   │   ├── air_quality/    # OpenAQ, WAQI, Open-Meteo adapters, CPCB NAQI & rolling averages
│   │   │   ├── alerts/         # Threshold & morning briefing scheduler (3/day cap, quiet hours)
│   │   │   ├── assistant/      # SSE chat router & pipeline (`pipeline.py`), Gemini/Fake LLM adapters, prompt loader & tools
│   │   │   ├── auth/           # Anonymous device-secret sessions & short-lived HS256 JWTs
│   │   │   ├── calculator/     # Deterministic exposure, indoor PM2.5, purifier ACH & weekly score
│   │   │   ├── community/      # Privacy-first neighbourhood groups (5-member k-anonymity)
│   │   │   ├── core/           # Settings, structured JSON logging, RFC 7807 errors, rate limiter, HTTP pool
│   │   │   ├── db/             # SQLAlchemy 2.0 async ORM models & session factory
│   │   │   ├── kb/             # Approved knowledge-base ingestion & hybrid RRF retriever
│   │   │   ├── planner/        # YAML rule engine (`rules.yaml`) & daily plan repository
│   │   │   ├── profile/        # DPDP consent enforcement, Fernet key rotation & LLM context builder
│   │   │   ├── safety/         # 6-layer emergency detector, regex lexicons (`lexicons.py`), input guard, output validator & guardrails
│   │   │   ├── demo_reset.py   # Gated POST /v1/demo/reset endpoint for reseeding Delhi demo data
│   │   │   └── main.py         # FastAPI app factory, lifespan, middleware & security headers
│   │   ├── roadmap/            # Postgres SqlAlchemyProfileRepository adapter (roadmap reference)
│   │   └── tests/              # Pytest unit, integration, safety tuning & red-team test suites
│   └── web/                    # React 19 + Vite + TypeScript + Tailwind v4 PWA
│       ├── public/             # PWA manifest, service worker (`sw.js`) & icons
│       └── src/
│           ├── api/            # Typed API client (`client.ts`) with automatic anonymous JWT refresh
│           ├── components/     # Primary screens (`Today`, `Plan`, `Chat`, `Impact`, `More`, `Settings`, `Community`, `Indoor`, `OnboardingFlow` + `OnboardingSteps`)
│           │   └── ui/         # Reusable primitives (`Hero`, `AirDayRibbon`, `StackedRibbons`, `LineChart`, `Sheet`, `Expander`, `SourceRef`, `GlanceRow`, `EmergencyInterrupt`)
│           ├── data/           # Offline fallback fixtures for Delhi, Lucknow & Salem
│           ├── i18n/           # English UI copy catalog (`en.json`)
│           ├── styles/         # Design tokens (`tokens.css`) & self-hosted fonts (`fonts.css`)
│           ├── types/          # Frontend domain interfaces (`saans.ts`)
│           └── utils/          # IST formatters, copy sanitizer, SSE stream parser (`sse.ts`), `storage.ts` & `useDashboardData.ts`
├── docs/                       # Architecture, security, UI specs, demo walkthrough & scorecard
├── infra/                      # Docker Compose & PostgreSQL (PostGIS + pgvector) initialization
├── kb/
│   ├── approved/               # Curated, hash-verified WHO & US EPA JSON knowledge base documents
│   └── drafts/                 # Unreviewed markdown drafts (excluded from runtime indexing)
├── packages/
│   └── shared/                 # Shared TypeScript types (`@saans/shared`)
├── prompts/
│   └── v1/                     # Versioned system prompts (`system_chat.txt`, `system_plan.txt`, `triage.txt`)
└── scripts/                    # Local dev runner (`dev.ps1`), demo reset (`demo_reset.ps1`) & smoke evaluators
```
