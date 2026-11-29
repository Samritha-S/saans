# Contributing to Saans

Saans is a privacy-first GenAI assistant that helps families and communities plan their day around winter smog and urban air pollution.

## Prerequisites

- **Python:** 3.12+ (with `venv`)
- **Node.js:** 20+ and `npm`

## Setup & Running Locally

1. Copy `.env.example` to `.env` (and optionally `apps/api/.env`; leave `LLM_API_KEY` blank for Demo mode or set a Google Gemini API key for live chat):
   ```powershell
   Copy-Item .env.example .env
   ```
2. Install FastAPI backend dependencies:
   ```powershell
   cd apps/api
   python -m venv .venv
   .\.venv\Scripts\python.exe -m pip install -e ".[dev]"
   ```
3. Install Web PWA dependencies:
   ```powershell
   cd ..\..\apps\web
   npm install
   ```
4. Start both API (`http://localhost:8000`) and Web (`http://localhost:5173`) from the repository root:
   ```powershell
   cd ..\..
   .\scripts\dev.ps1
   ```

## Testing

- **Backend (pytest):**
  ```powershell
  cd apps/api
  .\.venv\Scripts\python.exe -m pytest -v
  ```
- **Frontend (Vitest):**
  ```powershell
  cd apps/web
  npm test
  ```

## Linting, Formatting & Typechecking

Every change must pass all checks with zero warnings before committing:

- **Backend (`black`, `ruff`, `mypy --strict`):**
  ```powershell
  cd apps/api
  .\.venv\Scripts\python.exe -m black --check .
  .\.venv\Scripts\python.exe -m ruff check .
  .\.venv\Scripts\python.exe -m mypy --strict app
  ```
- **Frontend (`eslint`, `prettier`, `tsc`, `vite build`):**
  ```powershell
  cd apps/web
  npm run lint
  npm run typecheck
  npm run build
  ```

## Design & Safety Rules

- **LLM explains, deterministic code calculates:** All user-facing numbers come from `apps/api/app/calculator/formulas.py` and `constants.yaml`. Never invent or hardcode unverified health claims.
- **Safety & Privacy:** Never log or print `LLM_API_KEY`, bearer tokens, exact GPS coordinates, or health sensitivity flags. Do not modify `tests/heldout/` or mark unverified `measured_literature` constants as `verified: true` without human clinical/domain verification.
- **Visual & Copy Guardrails:** Respect the paper-and-ink design system in `apps/web/src/styles/tokens.css` (no purple, no pills, no gradients, no box shadows, max `4px` border radius, and never use the word `"unsafe"` in user-facing copy).
