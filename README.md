# PlateWise

Healthy-diet tracker: log food (search, online databases, barcode, photo), see charts, get a 0-100 health score with a plain-language verdict, an AI coach and a plan for tomorrow.

| Layer | Tech |
|---|---|
| Frontend | React 18 + Vite (Node.js builds it), hand-made SVG charts, mobile-first |
| Backend | Python FastAPI, SQLAlchemy 2, JWT auth (bcrypt). Scoring engine: `backend/app/scoring.py` |
| Database | Neon Postgres (SQLite fallback for local dev) |
| Food data | 124 built-in foods + live **USDA FoodData Central** and **Open Food Facts** (search + barcode) |
| AI | Claude (Anthropic API): coach and meal-photo logging. Optional |
| Hosting | Render (backend web service + static frontend) |

## Screenshots

| | |
|---|---|
| ![Welcome page with Try the demo](docs/linkedin/1-welcome-and-demo.png) | ![Today dashboard](docs/linkedin/2-today-dashboard.png) |
| ![Health score and verdict](docs/linkedin/3-health-score-and-verdict.png) | ![Describe your meal](docs/linkedin/5-describe-your-meal.png) |
| ![Coach chat: Indian dinner ideas](docs/linkedin/4-coach-indian-dinner.png) | <img src="docs/linkedin/6-phone-dark-theme.png" alt="Phone, dark theme" width="220"> |

## Features
- **Themes:** 5 colour themes (Fresh, Ocean, Indigo, Berry, Sunset) × light / dark / auto, in Profile > Appearance or the header toggle.
- **Describe or speak your meal:** "2 idli, sambar and a cup of chai" → foods + portions. Free offline matcher; AI only for leftovers.
- **Coach chat:** ask about your own day. AI when a key is set, rule-based answers otherwise.
- **Activity, weight and streaks:** MET-based activity (adds half the burn to your budget), weight trend with goal date, 9 badges.
- **Precise portions:** type any portion in 0.25 steps; every food shows its data source.
- See [docs/HEALTHIFY-COMPARISON.md](docs/HEALTHIFY-COMPARISON.md) for how this compares with Healthify and what is still missing.
- **Today:** calorie ring, macros, water glasses, quick-add chips (favourites + most-eaten), copy yesterday, saved meals, per-meal logging.
- **Add food:** search built-in foods, search online (USDA / Open Food Facts), scan a barcode, photograph a meal, or make a custom food.
- **Health check:** score, verdict, "Eat next", nutrient/food-group/processing charts, hydration.
- **Coach:** AI review of your actual meals + plan for tomorrow (falls back to the rule-based coach without an API key).
- **Trends:** 7-day calories, score trend, recurring issues, averages.
- **Health focus:** diabetes, blood pressure or heart-health modes adjust sugar, sodium and saturated-fat limits (general guidance, not medical advice).

```
platewise/
  backend/   FastAPI app, tests, requirements
  frontend/  React app
  render.yaml
```

## Run locally

Backend (SQLite unless `DATABASE_URL` is set; copy `.env.example` values into your environment if you want AI):
```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\pip install -r requirements-dev.txt
.\.venv\Scripts\python -m pytest -q
.\.venv\Scripts\uvicorn app.main:app --reload --port 8000
```
API docs: http://localhost:8000/docs

Frontend (second terminal; if your API runs on another port set `$env:API_PROXY="http://localhost:8010"` first):
```powershell
cd frontend
npm install
npm run dev
```
Open http://localhost:5173, create an account, then use "Load sample week".

To try the AI features locally: `$env:ANTHROPIC_API_KEY="sk-ant-..."` before starting uvicorn.

## Deploy: Neon + Render

1. **Neon:** create a project, open **Connect**, copy the connection string (ends with `?sslmode=require`). Tables and starter foods are created automatically on first start.
2. **GitHub:** push this folder to a repo (`render.yaml` must be at the repo root).
3. **Render:** **New > Blueprint**, select the repo. It creates the API and the website.
4. Environment variables:
   - `platewise-api`: `DATABASE_URL` (Neon string), `CORS_ORIGINS` (frontend URL, no trailing slash). `JWT_SECRET` is generated. Optional: `ANTHROPIC_API_KEY` (AI coach + photo logging), `USDA_API_KEY` (free key; default `DEMO_KEY` is shared and rate limited), `AI_DAILY_LIMIT` (per-user cap, default 20), `ANTHROPIC_MODEL` (default `claude-opus-5-5`; `claude-sonnet-5-5` is cheaper).
   - `platewise-web`: `VITE_API_URL` (API URL). Vite bakes it in at build time, so redeploy the frontend after changing it.

## Operations
- **Review and checklist:** [docs/SYSTEM-REVIEW.md](docs/SYSTEM-REVIEW.md) (architecture, security/database findings, open risks, pre-deploy checklist).
- **Backups and restore:** [backend/scripts/backup_restore.md](backend/scripts/backup_restore.md) (daily encrypted dump workflow + Neon restore).
- **CI:** `.github/workflows/ci.yml` runs the tests on real Postgres plus dependency vulnerability scans.
- **Production env vars (API):** `ENV=production` (set in render.yaml), `DATABASE_URL`, `JWT_SECRET` (>= 32 chars), `CORS_ORIGINS` (https). The API refuses to start if these are wrong. Optional: `SENTRY_DSN`, `ANTHROPIC_API_KEY`, `USDA_API_KEY`, `AI_DAILY_LIMIT`, `LOG_LEVEL`, `DB_POOL_SIZE`.
- **Monitoring endpoints:** `/health` (liveness), `/health/ready` (database). Every response has an `X-Request-ID`; errors shown to users include it as "ref ...".
- **Schema changes:** edit `app/models.py`, then `alembic revision --autogenerate -m "what changed"` (a test fails if you forget). Migrations apply on start-up.

## Notes
- **Costs:** the AI features are the only part that costs money per use (Anthropic API). Each user is capped by `AI_DAILY_LIMIT`. Without a key, nothing is billed and the app degrades gracefully.
- **Free tiers:** Render's free service sleeps when idle (30-60 s first request) and Neon suspends idle compute; the API reconnects automatically.
- **Photo and AI estimates can be wrong.** The UI asks users to review before saving.
- **Barcode scanning** in the browser uses the `BarcodeDetector` API (Chrome/Edge/Android). Other browsers can type the code.
- Not medical advice. Targets use Mifflin-St Jeor and general dietary guidelines.
