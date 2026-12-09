import asyncio
import logging
import os
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware

from app.api.v1.api_router import api_router
from app.core.config import settings
from app.core.database import engine, Base, AsyncSessionLocal
from app.db.bootstrap import ensure_reference_data
from app.db.seed_data import seed_database
from app.services.escalation_service import sla_worker_loop

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Schema: production and development use Alembic (alembic upgrade head). Tests create tables directly.
    if settings.ENV.lower() == "test":
        async with engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)
    else:
        from app.db.migrate import upgrade_database
        await upgrade_database()
    async with AsyncSessionLocal() as session:
        await ensure_reference_data(session)
        if settings.SEED_DEMO_DATA and not settings.is_production:
            await seed_database(session)
    worker = None
    if settings.SLA_WORKER_ENABLED and settings.ENV.lower() != "test":
        worker = asyncio.create_task(sla_worker_loop(AsyncSessionLocal, settings.SLA_WORKER_INTERVAL_SECONDS))
    yield
    if worker:
        worker.cancel()
    await engine.dispose()


app = FastAPI(
    title="GramSetu - Gram Panchayat voice-first grievance system",
    version=settings.VERSION,
    docs_url=None if settings.is_production else "/docs",
    redoc_url=None if settings.is_production else "/redoc",
    openapi_url=None if settings.is_production else "/openapi.json",
    lifespan=lifespan,
)

from app.core.errors import register_error_handlers  # noqa: E402
register_error_handlers(app)   # CR#3: every error body also carries a stable `code` and `params`

app.add_middleware(
    CORSMiddleware, allow_origins=settings.cors_origins,
    allow_credentials=bool(settings.AUTH_COOKIE_ENABLED and "*" not in settings.cors_origins),   # cookies are only ever sent to the listed origins
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE"], allow_headers=["Authorization", "Content-Type", "X-Requested-With"],
)


@app.middleware("http")
async def security_headers(request: Request, call_next):
    resp = await call_next(request)
    resp.headers.setdefault("X-Content-Type-Options", "nosniff")
    resp.headers.setdefault("X-Frame-Options", "DENY")
    resp.headers.setdefault("Referrer-Policy", "no-referrer")
    if settings.is_production:
        resp.headers.setdefault("Strict-Transport-Security", "max-age=31536000; includeSubDomains")
    return resp


app.include_router(api_router, prefix=settings.API_V1_STR)
os.makedirs(os.path.abspath(settings.LOCAL_STORAGE_DIR), exist_ok=True)


@app.get("/")
async def root():
    return {"portal": "GramSetu", "status": "online", "api_v1": settings.API_V1_STR}
