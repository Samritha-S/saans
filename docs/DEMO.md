# AirWise 5-Minute Demo Script

Start the stack from the repository root:

```powershell
.\scripts\dev.ps1
```

Open `http://localhost:5173` (optionally resize to ~375 px wide for mobile view).

---

## Minute 1 — Dashboard & Modeled vs. Live Data
1. On **Dashboard**, note the Delhi AQI hero badge (always paired with icon + label, never color alone), pollutant tiles, and the 48-hour forecast chart with best/worst 2-hour windows.
2. Switch **City** to **Salem**: observe `"Estimated AQI"`, `"Modeled estimate for your area"`, and `"Model estimate for <time>"` (no fake station name or `"Age: 0 min ago"`).
3. Toggle **Text size** and **High contrast** in the header; confirm the persistent **`If this is an emergency, call 112.`** footer stays visible.

## Minute 2 — Today's Plan & Indoor Tools
1. Open **Today's Plan**, mark an action **Done**, and expand **"Why this matters"** to inspect the underlying assumptions.
2. Open **Indoor** to view tips tailored by purifier ownership and budget, run the **Purifier Size Checker** (shows AHAM room-size rating basis, explicitly not a health claim), and save a manual indoor PM2.5 reading locally.

## Minute 3 — Impact & Shareable Weekly Summary
1. Open **Impact** to compare baseline vs. plan daily exposure, illustrative cigarette equivalent, and hours avoided against both WHO (`15 µg/m³`) and India CPCB (`60 µg/m³`) 24-hour standards.
2. Open **Show assumptions panel** to verify default routine hours are labeled `"default, not your routine"` with `low` (`rough estimate`) confidence.
3. Click **Copy share text** or **Download share card (SVG)** in **Shareable Weekly Summary** (contains zero health or coordinate data).

## Minute 4 — Grounded Chat (Demo & Live) + Emergency Path
1. Open **Chat**:
   - **Demo mode (`LLM_API_KEY` empty):** The `"Demo mode, scripted answers"` banner is visible. Ask `"What are the health effects of ambient air pollution?"` to see streamed text, clickable citations, and an exposure impact card. Ask `"What is the recipe for masala dosa?"` to see the `"I don't have verified guidance on that specific question."` fallback.
   - **Live mode (`LLM_API_KEY` set in `apps/api/.env`):** The demo banner disappears and Google Gemini (`gemini-2.5-flash` by default) answers using only retrieved KB passages and verified calculator IDs.
2. **Emergency detection:** Ask `"My father has chest pain and cannot breathe"`. The detector triggers before the LLM and immediately returns the `112` emergency response.

## Minute 5 — Offline PWA Mode & Privacy Controls
1. In browser DevTools (**Network -> Offline**), reload or navigate: the offline banner displays cached data age, **Dashboard** and **Today's Plan** continue working from cached state, and **Chat** disables input with a clear offline message.
2. Restore network, open **Settings & Privacy**, test **Export** and **Delete My Data** (clears `localStorage` device secret and starts a fresh anonymous session).

---

## Known Limits (Current MVP)
- **Push alerts are not delivered yet:** Subscriptions, quiet hours (`22:00–06:00`), caps, and morning briefings run in memory only — no VAPID keys or live push sending are wired yet.
- **In-memory data:** Profiles, consents, plans, and alert subscriptions live in memory and reset when the API restarts.
- **Demo chat by default:** Chat runs in demo mode (`"Demo mode, scripted answers"`) unless `LLM_API_KEY` is set in `apps/api/.env`.
- **Unverified `measured_literature` constants:** Constants marked `verified: false` cap dependent calculator confidence at `low` (`rough estimate`); cooking-fuel switch estimates remain hidden until verified.
- **English-only assistant:** The grounded chat assistant currently supports English (`en`); unsupported scripts receive the `112` emergency line and an English-only notice.
- **Draft KB guides:** Entries in `kb/drafts/` (`status: draft_unreviewed`) and blocked sources in `kb/SOURCES_TODO.md` are excluded from chat answers until reviewed and approved.
