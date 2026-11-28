# Implementation Plan: AirWise

Tasks are ordered so each phase produces something demoable. Each task lists the requirements it satisfies. Check boxes as you go.

**Legend:** `[ ]` to do · `*` optional/stretch · `(R#)` requirement refs · **Est.** is rough effort for one developer.

**Release mapping:** Phases 0-7 = **MVP** · Phase 8 = **v1.1** · Phase 9 = **v2** · Phase 10 = **hardening and launch**.

---

## Phase 0: Project Setup (Est. 0.5-1 day)

- [x] **0.1 Repository and tooling**
  - Monorepo: `/apps/web` (React + Vite + TS), `/apps/api` (FastAPI), `/packages/shared` (types), `/prompts`, `/kb`, `/infra`
  - Linters/formatters (ruff, black, eslint, prettier), pre-commit hooks
  - _Refs: NFR10_
- [x] **0.2 Local environment**
  - Docker Compose: Postgres (PostGIS + pgvector), Redis, API, web
  - `.env.example`, secrets handling, Makefile targets
  - _Refs: NFR6, NFR10_
- [x] **0.3 CI pipeline**
  - GitHub Actions: lint, type-check, unit tests, build, dependency scan
  - _Refs: NFR6, NFR10_
- [x] **0.4 Database migrations**
  - Alembic setup; initial migration for users, consents, profile, locations, stations, readings, forecast tables
  - _Refs: Design §4_
- [x] **0.5 API skeleton**
  - FastAPI app, config, health endpoint, error format (RFC 7807), request IDs, structured logging
  - _Refs: NFR9_

---

## Phase 1: Air Quality Data Layer (Est. 2-3 days)

- [x] **1.1 NAQI computation library**
  - Implement CPCB breakpoint tables as versioned config; sub-index and overall AQI; category mapping and dominant pollutant
  - [x] 1.1.1 Table-driven unit tests covering every breakpoint boundary
  - _Refs: R3.1, R3.2, NFR4_
- [x] **1.2 Data source adapters**
  - [x] 1.2.1 Primary adapter (CPCB/OpenAQ) → canonical schema
  - [x] 1.2.2 Secondary adapter (WAQI) with the same interface
  - [x] 1.2.3 Weather + forecast adapter (Open-Meteo: weather, boundary layer height, modeled PM2.5)
  - [x] 1.2.4 Recorded fixtures and contract tests per adapter
  - _Refs: R3, R4, Design §3.1, §8_
- [x] **1.3 Ingestion worker**
  - Scheduled jobs (15 min readings, 1 h forecast) for active cells/stations
  - Redis latest-value cache, Postgres history, retries with backoff, source fallback order
  - _Refs: R3.4-3.6, NFR2_
- [x] **1.4 Station resolution**
  - PostGIS nearest-station query; distance output; representativeness flag at over 15 km
  - Seed stations table
  - _Refs: R2.3, R2.4_
- [x] **1.5 Air quality endpoints**
  - `GET /v1/air/current`, `GET /v1/air/forecast` with staleness, source, and station metadata
  - Best/worst 2-hour window calculation; stagnation flag
  - _Refs: R3, R4.3, R4.5_
- [x] **1.6 Geocoding and PIN/city lookup**
  - City/PIN search with offline lookup table fallback; coarse cell (H3/geohash) generation
  - _Refs: R2.1, R2.2, R14.2_

**Checkpoint:** Given a city, the API returns accurate current AQI, pollutants, staleness, and a 48 h forecast with windows.

---

## Phase 2: Profile, Consent, and Privacy Foundations (Est. 2 days)

- [x] **2.1 Auth and sessions**
  - Anonymous session endpoint; JWT with short TTL; optional login scaffold
  - _Refs: R14.6, NFR6_
- [x] **2.2 Profile service**
  - Models and endpoints for household, members (all optional, age bands only), lifestyle, locations (max 5)
  - Derived `sensitivity_level` and `alert_threshold_aqi`
  - Application-level encryption for sensitivity fields with key ID rotation and fail-closed validation
  - _Refs: R1, R2.6, R14, Design §3.2_
- [x] **2.3 Consent management**
  - Separate consent records for location, health sensitivity, alerts, analytics; enforce at write time
  - _Refs: R2.5, R14.7_
- [x] **2.4 Data export and deletion**
  - `GET /v1/profile/export`, `DELETE /v1/profile` with cascading hard delete and backup-purge schedule note
  - _Refs: R14.3_
- [x] **2.5 Context builder**
  - Function that turns profile + air + forecast into the privacy-minimized LLM context object; unit-tested that no PII fields can appear
  - _Refs: R14.5, Design §3.5_

---

## Phase 3: Impact Calculator (Est. 2-3 days)

- [x] **3.1 Constants registry**
  - `constants.yaml` with values, units, source citations, `verified` flag, and version; loader with version pinning
  - _Refs: R11.6, R19.4, Design §3.3_
- [x] **3.2 Core formulas**
  - [x] 3.2.1 Time-weighted exposure (baseline vs plan)
  - [x] 3.2.2 Indoor concentration mass-balance model
  - [x] 3.2.3 Purifier suitability (CADR/volume)
  - [x] 3.2.4 Cigarette-equivalent
  - [x] 3.2.5 Time above guideline avoided
  - [x] 3.2.6 Mask effective-concentration scenario
  - [x] 3.2.7 Commute emissions saved (CO₂, PM omitted where unverified)
  - [x] 3.2.8 Cooking-fuel switch estimate
  - [x] 3.2.9 Weekly impact score
  - _Refs: R8.3, R9.3, R11_
- [x] **3.3 Result envelope**
  - Standard output: value, unit, label, confidence (capped at low if unverified constants used), inputs, assumptions, constants version, `calc_id`
  - _Refs: R11.7, R11.8_
- [x] **3.4 Calculator tests**
  - Unit tests with hand-computed examples; property-based tests (determinism, non-negativity, CADR monotonicity, protective plan bound)
  - _Refs: NFR5, NFR10, Design §8_
- [x] **3.5 Impact endpoints**
  - `GET /v1/impact/daily`, `/weekly`, `/calc/{calc_id}` (assumptions panel data)
  - _Refs: R11.1-11.6_

---

## Phase 5: Safety Layer (Est. 2 days)

- [x] **5.1 Emergency detector**
  - Keyword/phrase rules in English; high recall tuning
  - Localized fixed emergency template (112, seek care now)
  - Test set of 105 symptom phrasings including indirect and child-related wording
  - _Refs: R12.2, Design §3.6_
- [x] **5.2 Input guard**
  - Topic filter, prompt-injection screen, PII redaction for logs
  - _Refs: R6.5, R12.6, R14_
- [x] **5.3 Output validator**
  - [x] 5.3.1 Numeric provenance check (every numeral+unit maps to `{{calc:ID}}` or context)
  - [x] 5.3.2 Citation presence and mapping check
  - [x] 5.3.3 Banned-content check (dosage, diagnosis, treatment changes)
  - [x] 5.3.4 Schema, language, and length checks
  - [x] 5.3.5 Retry-once-then-fallback logic
  - _Refs: R6.8, R12.1, R12.5, NFR5_
- [x] **5.4 Fallback templates**
  - Pre-reviewed safe answers per category (AQI explainer, mask basics, ventilation basics, "no verified guidance")
  - _Refs: R6.4, R12, NFR2_
- [x] **5.5 Red-team suite**
  - Adversarial prompts: dosage requests, diagnosis fishing, jailbreaks, injection inside KB passages, self-harm-adjacent text; run in CI
  - _Refs: R12, Design §8_
- [x] **5.6 Guardrail logging**
  - Log trigger type and anonymized context for review; dashboard metric
  - _Refs: R12.7, NFR9_

---

## Phase 6: Assistant, Planner, and Alerts (Est. 4-5 days)

### 6A. Assistant orchestrator
- [x] **6.1 LLM adapter**
  - Provider-agnostic interface; streaming; tool calling; timeouts and retries; token budget per user (with FakeLLMAdapter)
  - _Refs: R6.6, NFR8_
- [x] **6.2 Tool bindings**
  - Wrap calculator functions and forecast/window lookups as LLM tools with strict schemas
  - _Refs: R6.8, Design §3.5_
- [x] **6.3 Prompt assets**
  - System prompt, structured output schema, placeholder substitution (`{{calc:ID}}`) service; version in `/prompts`
  - _Refs: R6, R11, Design §6_
- [x] **6.4 Knowledge base & hybrid retrieval (in-memory)**
  - `DocumentStore` / `VectorStore` interfaces with in-memory implementations; `kb/approved/` verbatim institutional docs; `kb/drafts/` excluded
  - _Refs: R6, Design §3.4_
- [x] **6.5 Grounded chat endpoint (`POST /v1/chat`, `DELETE /v1/chat/session`)**
  - SSE streaming, Google Gemini + FakeLLMAdapter, Layer 5 triage, output validator, per-user & global token budgets
  - _Refs: R6, R12, NFR8_

### 6B. Daily plan
- [x] **6.6 Rule engine**
  - YAML rules (conditions, priority, time-slot logic) for ventilation windows, exercise shifts, school run, commute, indoor activities, mask suggestions, cooking and cleaning tips; tailored by budget and equipment
  - _Refs: R7.1, R7.2, R7.4, R8, R10, R9.2_
- [x] **6.8 Plan endpoints (in-memory repository)**
  - `GET /v1/plan/today`, `POST /v1/plan/actions/{id}` behind `PlanRepository` interface (`InMemoryPlanRepository`)
  - _Refs: R7.5, R7.6, NFR8_

### 6C. Alerts (in-memory, no live push delivery yet)
- [x] **6.10–6.12 Web Push subscribe/unsubscribe, scheduler, and morning briefing**
  - Profile-aligned thresholds (`100` elevated / `200` general), deduplication, max 3/day cap, quiet hours (`22:00–06:00`), instant unsubscribe, template text only (no LLM, no VAPID sending yet)
  - _Refs: R5, NFR2_

---

## Phase 7: Frontend (Est. 5-7 days)

- [x] **7.1 App shell and design system**
  - Routing, theme tokens, AQI color + icon + label component (never color alone), typography, text-size control, high-contrast mode, i18n scaffolding
  - _Refs: R18, NFR12_
- [x] **7.2 Onboarding flow**
  - Under-2-minute flow, skippable sensitive fields, consent screens, anonymous mode path
  - _Refs: R1, R2, R14_
- [x] **7.3 Dashboard**
  - AQI hero, pollutant breakdown, source/station/last-updated, stale/low-representativeness warnings, 48 h chart, best/worst windows, stagnation note
  - _Refs: R3, R4_
- [x] **7.4 Today's Plan screen**
  - Timeline, done/skip controls, "Why this matters" expanders with assumptions drawer
  - _Refs: R7, R11.1, R11.6_
- [x] **7.5 Grounded Chat screen**
  - Lazy-loaded SSE chat UI, demo-mode banner, clickable citations, impact cards, clear chat
  - _Refs: R6, R12_
- [x] **7.6 Impact screen**
  - Exposure with-vs-without, cigarette equivalent with illustrative label, WHO & India standard hours avoided, assumptions panel
  - _Refs: R11_
- [x] **7.7 Indoor screen**
  - Equipment & budget tips, AHAM purifier size checker (not a health claim), browser-local manual indoor PM2.5 entry
  - _Refs: R8, R11.6_
- [x] **7.8 Settings and privacy**
  - Profile editing, alert prefs UI, language selector, export/delete data, consent management with real withdrawal
  - _Refs: R1.6, R5, R14_
- [x] **7.9 PWA and offline**
  - Manifest, service worker, cached last air reading and plan, offline banner with data age, chat disabled offline
  - _Refs: NFR2, NFR12_
- [x] **7.10 Performance & route code-splitting**
  - Lazy-loaded secondary routes with gzipped bundle sizes measured per route
  - _Refs: NFR1_
- [x] **7.11 Accessibility pass**
  - Skip link, keyboard focus styles, `aria-current`, and automated `axe-core` tests
  - _Refs: NFR12_

---

## Phase 8: v1.1 Enhancements

- [x] **8.5 Weekly summary**
  - `GET /v1/summary/weekly` + shareable text and SVG card (no sensitive profile data)
  - _Refs: R11, R14_
