# Setup (reproducible local run)

Prerequisites: Python **3.12** (not 3.13/3.14), Node 20+, ffmpeg, Git. Optional: Ollama (local model). macOS commands shown; Windows equivalents in brackets.

```bash
# 1. backend
cd apps/api
python3.12 -m venv venv312                 # [py -3.12 -m venv venv312]
source venv312/bin/activate                # [venv312\Scripts\activate]
pip install -r requirements-dev.txt
cp ../../.env.example .env                 # the backend reads apps/api/.env
#   set SEED_DEMO_DATA=true for demo data; add SARVAM_API_KEY etc. (never commit .env)
python -m uvicorn app.main:app --reload --port 8000     # applies Alembic migrations automatically

# 2. frontend (second terminal)
cd apps/web
npm ci
echo "NEXT_PUBLIC_DEMO_LOGIN=1" > .env.local            # demo login buttons (development only)
npm run dev                                            # http://localhost:3000 (use localhost for the microphone)

# 3. checks
curl -s http://127.0.0.1:8000/api/v1/health            # provider/key/ffmpeg readiness (no secrets shown)
cd ../.. && pytest                                     # 158 tests
cd apps/web && npx tsc --noEmit && npx eslint src && npx next build
```

Demo logins (only with `SEED_DEMO_DATA=true`, never in production): `admin`, `supervisor`, `emp_sanitation1`, `emp_water1`, ... password `Password@123`.

Real providers: `STT_PROVIDER=sarvam`, `SARVAM_API_KEY=...`, `LLM_PROVIDER=sarvam`, `TTS_PROVIDER=sarvam` (see `.env.example`). Set keys without echoing them, for example: `read -s "K?Key: " && echo "SARVAM_API_KEY=$K" >> apps/api/.env; unset K`.

Applying a patch zip: stop the backend, back up `apps/api/gramsetu.db`, unzip over the project, restart (migrations run on start).

Accuracy measurement: `TESTING.md` ("Measuring speech accuracy on your own recordings").
Production: `DEPLOYMENT.md`.
