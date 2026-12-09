# Deployment

## 1. Prepare
```bash
cp .env.example .env
# set: POSTGRES_PASSWORD, SECRET_KEY (>=32 random chars), BACKEND_CORS_ORIGINS, STT_*/LLM_* keys
mkdir -p infra/certs      # fullchain.pem + privkey.pem (e.g. from Let's Encrypt)
```
## 2. Start
```bash
cd infra && docker compose up -d --build
docker compose exec api python -m app.cli create-admin      # first Panchayat administrator
```
Migrations run automatically at API startup (`alembic upgrade head`). A database created by the original build (no `alembic_version`) is stamped as the baseline first, so existing complaints are kept. This was verified against the original project's `gramsetu.db` (41 complaints, 15 users preserved).

## 3. Configure the Panchayat
Sign in at `/official/login` → Settings: Panchayat name (EN/ಕನ್ನಡ/हिंदी), district, taluk, leader name/designation, approved photograph, contacts, villages (+Kannada/Hindi names and wards), categories, routing rules; then add departments/employees (employees get a temporary password and must change it).
Village-specific QR/links: `https://your-site/?v=<village code>` pre-selects the village, so the citizen is never asked for it.

## 4. Providers
| Need | Setting |
|---|---|
| Speech recognition | `STT_PROVIDER=sarvam` (+`SARVAM_API_KEY`), `STT_FALLBACK_PROVIDER=openai`. ffmpeg is required for recordings over 30 s (included in the Docker image) |
| Understanding | `LLM_PROVIDER=anthropic` (+`ANTHROPIC_API_KEY`), `openai`, `sarvam` (reuses the Sarvam key) or `ollama` (+`OLLAMA_MODEL`) |
| Server voice | `TTS_PROVIDER=sarvam` |
Providers are plug-ins in `apps/api/app/providers/ai.py`; adding one is a class with `transcribe()` / `complete_json()`.

## 5. Operations
* Backups: nightly `pg_dump` **and** snapshot of the `audio_data` volume (recordings are evidence). Test restores.
* Retention: schedule `docker compose exec api python -m app.cli purge-audio` daily.
* SLA escalation runs inside the API every 5 minutes (`SLA_WORKER_*`); `python -m app.cli run-sla` runs it once.
* Health: `GET /api/v1/health` (DB, configured providers), `GET /api/v1/ready`.
* Monitoring: ship container logs to your stack; alert on `audio_failures` in the admin overview and on 5xx.
* Scale-out: keep one API worker unless you replace the in-memory rate limiter with Redis.
