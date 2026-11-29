# Saans Architecture

Saans is built around one core rule: **the LLM explains, and deterministic code calculates**.

```mermaid
flowchart LR
    U["User (Web PWA)"] --> S["Safety Layers (1-6 + Input Guard)"]
    S -->|Emergency| E["Fixed 112 Template (No LLM)"]
    S -->|Allowed| R["Hybrid Retrieval (kb/approved only)"]
    S -->|Allowed| C["Impact Calculator (constants.yaml)"]
    R --> L["LLM Adapter (Gemini or Fake Demo)"]
    C --> L
    L --> V["Output Validator (Numbers, Citations, Banned Claims)"]
    V --> U
```

## 1. "LLM Explains, Code Calculates"
- Every number shown to the user — exposure (`µg·h/m³`), cigarette equivalence, hours above WHO (`15 µg/m³`) and India (`60 µg/m³`) standards, purifier ACH vs. AHAM basis, and weekly score — is computed by deterministic Python functions in `apps/api/app/calculator/formulas.py` using versioned constants in `constants.yaml`.
- The LLM never invents numbers. It inserts `{{calc:ID}}` placeholders, which the backend replaces with verified `CalcResult` values, confidence levels, and assumptions.
- When `measured_literature` constants are `verified: false`, dependent results are capped at `low` (`rough estimate`), and unverified cooking-fuel estimates stay hidden.

## 2. The Safety Layers
1. **Layers 1–4 (Deterministic Emergency Detector):** Normalizes text, runs fuzzy symptom matching, checks English and Romanized Hindi/Tamil distress lexicons, and catches emergencies before any LLM call.
2. **Layer 5 (LLM Second-Opinion Triage):** When a live LLM key is configured, ambiguous health/distress messages get a second-opinion emergency check (`triage.txt`).
3. **Layer 6 (Conservative Default):** Missing keys, unsupported scripts, timeouts, or provider errors never silently allow; they prepend `"If this is an emergency, call 112."`.
4. **Input Guard & Untrusted KB Framing:** Filters off-topic/self-harm prompts, redacts PII from logs, and wraps retrieved KB chunks as untrusted data (`untrusted="true"`) so instructions inside documents are ignored.
5. **Output Validator & Guardrail Logger:** Rejects unprovenanced numbers, uncited health claims, dosage advice, or diagnosis phrasing, falling back to pre-reviewed templates and tracking the live rejection rate.

## 3. Known Limits
- **In-memory storage:** Profiles, consents, plans, alert subscriptions, and neighbourhood community groups run in memory by default and reset when the API restarts (`SqlAlchemyProfileRepository` is retained as the Postgres roadmap adapter; use `.\scripts\demo_reset.ps1` to reseed the standard Delhi household).
- **Per-user ownership & k-anonymity:** `/v1/profile/*`, `/v1/plan/*`, `/v1/alerts/*`, and `/v1/community/*` enforce per-user JWT ownership; neighbourhood groups require at least 5 members before aggregate counts are shown.
- **Shared HTTP pooling:** Outbound adapters (`OpenAQAdapter`, `WaqiAdapter`, `OpenMeteoAdapter`, `GeminiLLMAdapter`) share a bounded `httpx.AsyncClient` managed in FastAPI lifespan (`apps/api/app/core/http_client.py`).
- **No live push delivery yet:** Alert subscriptions, thresholds (`100` elevated / `200` general), `22:00–06:00` quiet hours, and `3/day` caps run in memory without VAPID sending.
- **Demo mode by default:** Chat shows `"Demo mode: scripted answers."` unless `LLM_API_KEY` is set in `apps/api/.env`.
- **Unverified constants & draft KB:** `measured_literature` constants remain `verified: false`, `kb/drafts/` guides are excluded until reviewed, and the chat assistant supports English only.
- **Code structure:** See [CODE_STRUCTURE.md](./CODE_STRUCTURE.md) for the folder-by-folder map of the repository.
