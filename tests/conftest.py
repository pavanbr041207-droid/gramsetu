import os
import sys
import tempfile
import shutil

_TMP = tempfile.mkdtemp(prefix="gramsetu_test_")
os.environ.update({
    "ENV": "test", "DATABASE_URL": f"sqlite+aiosqlite:///{_TMP}/test.db", "SECRET_KEY": "test-secret-key-test-secret-key-1234567890",
    "PRIVATE_AUDIO_DIR": f"{_TMP}/audio", "LOCAL_STORAGE_DIR": f"{_TMP}/media", "BCRYPT_ROUNDS": "4",
    "RATE_LIMIT_ENABLED": "false", "SEED_DEMO_DATA": "true", "SLA_WORKER_ENABLED": "false",
    "STT_PROVIDER": "none", "LLM_PROVIDER": "none", "TELEPHONY_WEBHOOK_SECRET": "",
    "DETECT_LANGUAGE_FOR_ALL_SESSIONS": "false",   # older tests use a fixed language; the S-13 tests switch this on themselves
})
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "apps", "api")))

import pytest
from httpx import AsyncClient, ASGITransport

from app.main import app
from app.core.database import engine, Base, AsyncSessionLocal
from app.db.seed_data import seed_database
from app.core.rate_limiter import reset_all_limiters
from app.providers import ai


def pytest_sessionfinish(session, exitstatus):
    shutil.rmtree(_TMP, ignore_errors=True)


@pytest.fixture(autouse=True)
async def init_test_db():
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)
        await conn.run_sync(Base.metadata.create_all)
    async with AsyncSessionLocal() as session:
        await seed_database(session)
    reset_all_limiters()
    ai.set_stt_chain(None)
    ai.set_llm(None)
    yield
    ai.set_stt_chain(None)
    ai.set_llm(None)


@pytest.fixture
async def client():
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://testserver") as ac:
        yield ac


async def login(client, ident="admin", password="Password@123"):
    r = await client.post("/api/v1/auth/login", json={"identifier": ident, "password": password})
    assert r.status_code == 200, r.text
    client.cookies.clear()   # KI-15: login also sets a session cookie; these tests drive the API with the Authorization header only
    return {"Authorization": f"Bearer {r.json()['access_token']}"}


# ---------- fake providers (tests only; production never uses these)
class FakeSTT(ai.STTProvider):
    name = "fake"

    def __init__(self, text="", ok=True, error=None, detected="__same__", prob=0.9):
        self.text, self.ok, self.error, self.calls = text, ok, error, 0
        self.detected, self.prob, self.last_language, self.last_hints = detected, prob, None, None

    async def transcribe(self, audio, mime_type, language, hints=None):
        self.calls += 1
        self.last_language, self.last_hints = language, hints
        lang = (language if language != "auto" else None) if self.detected == "__same__" else self.detected
        return ai.STTResult(ok=self.ok, text=self.text, language=lang, confidence=self.prob, language_probability=self.prob, provider=self.name, error=self.error)


class FakeLLM(ai.LLMProvider):
    name = "fake"
    available = True

    def __init__(self, payload=None, raw=None):
        self.payload, self.raw, self.calls, self.last_user, self.last_system = payload or {}, raw, 0, None, None

    async def complete_json(self, system, user):
        self.calls += 1
        self.last_user, self.last_system = user, system
        import json
        return self.raw if self.raw is not None else json.dumps(self.payload)


# minimal valid WebM header so magic-byte validation passes
WEBM = b"\x1a\x45\xdf\xa3" + b"\x00" * 200
