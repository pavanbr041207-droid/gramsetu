FROM python:3.12-slim

WORKDIR /app
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PYTHONPATH=/app PORT=8000

# curl: health checks. libpq5: Postgres. ffmpeg: Sarvam speech-to-text accepts 30 s per request, so recordings are converted and split.
RUN apt-get update && apt-get install -y --no-install-recommends curl libpq5 ffmpeg && rm -rf /var/lib/apt/lists/*
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .
RUN useradd --create-home --uid 10001 gramsetu && mkdir -p /data/private_audio /data/media && chown -R gramsetu /app /data
USER gramsetu
EXPOSE 8000

# Migrations run automatically at startup (app.db.migrate). One worker: the rate limiter is per process.
# The port comes from $PORT (Render sets it; default 8000 for docker compose).
CMD ["sh", "-c", "uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8000} --workers 1 --proxy-headers --forwarded-allow-ips '*'"]
