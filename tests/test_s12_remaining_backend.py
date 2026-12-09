"""KI-12 SMS/WhatsApp, KI-13 provider download auth, KI-14 Redis rate limit, KI-15 cookie login, KI-16 duplicates by meaning, hierarchy."""
import pytest
from sqlalchemy import select

from app.core import rate_limiter
from app.core.config import settings
from app.core.database import AsyncSessionLocal
from app.models.entities import Complaint, ComplaintDuplicateLink, Notification
from app.providers import messaging
from app.services.duplicate_service import concept_similarity, ngram_similarity, _similarity
from conftest import login
from helpers import register

C = "/api/v1/complaints"


class FakeMessaging(messaging.MessagingProvider):
    name = "fake"
    available = True

    def __init__(self, ok=True):
        self.ok, self.sent = ok, []

    async def send(self, phone, message, channel="sms", template_code=None):
        self.sent.append((phone, channel, template_code))
        return messaging.SendResult(self.ok, self.name, None if self.ok else "HTTP 500")


async def notifications():
    async with AsyncSessionLocal() as db:
        return (await db.execute(select(Notification))).scalars().all()


@pytest.fixture(autouse=True)
def _reset_settings():
    old = (settings.NOTIFY_CHANNELS, settings.SMS_PROVIDER, settings.AUTH_COOKIE_ENABLED, settings.DUPLICATE_THRESHOLD)
    yield
    settings.NOTIFY_CHANNELS, settings.SMS_PROVIDER, settings.AUTH_COOKIE_ENABLED, settings.DUPLICATE_THRESHOLD = old
    messaging.set_messaging(None)
    rate_limiter.set_redis_client(None)
    rate_limiter.reset_all_limiters()


# ============================================================ KI-12
async def _resolve_one(client):
    t, cid = await register(client)
    owner_name = None
    admin = await login(client, "admin")
    return t, cid, admin


async def test_status_change_sends_message_and_records_sent(client):
    fake = FakeMessaging()
    messaging.set_messaging(fake)
    t, cid = await register(client)
    admin = await login(client, "admin")
    r = await client.patch(f"{C}/{cid}/status", headers=admin, json={"new_status": "IN_PROGRESS"})
    assert r.status_code == 200, r.text
    rows = [n for n in await notifications() if n.template_code == "STATUS_CHANGE"]
    assert rows and all(n.status == "SENT" for n in rows)
    assert fake.sent and fake.sent[-1][1] == "sms"


async def test_failed_send_is_recorded_failed_never_breaks_workflow_and_can_be_retried(client):
    messaging.set_messaging(FakeMessaging(ok=False))
    t, cid = await register(client)
    admin = await login(client, "admin")
    assert (await client.patch(f"{C}/{cid}/status", headers=admin, json={"new_status": "IN_PROGRESS"})).status_code == 200   # workflow unaffected
    failed = [n for n in await notifications() if n.status == "FAILED"]
    assert failed
    listed = (await client.get("/api/v1/admin/notifications?status=FAILED", headers=admin)).json()
    assert listed and "******" in listed[0]["to"]                                  # numbers are masked
    messaging.set_messaging(FakeMessaging(ok=True))
    res = (await client.post("/api/v1/admin/notifications/retry-failed", headers=admin)).json()
    assert res["sent"] == len(failed) and res["still_failed"] == 0
    assert not [n for n in await notifications() if n.status == "FAILED"]


async def test_whatsapp_channel_sends_a_second_message_when_enabled(client):
    fake = FakeMessaging()
    messaging.set_messaging(fake)
    settings.NOTIFY_CHANNELS = "sms,whatsapp"
    t, cid = await register(client)
    admin = await login(client, "admin")
    await client.patch(f"{C}/{cid}/status", headers=admin, json={"new_status": "IN_PROGRESS"})
    channels = {c for _, c, tc in fake.sent if tc == "STATUS_CHANGE"}
    assert channels == {"sms", "whatsapp"}


async def test_no_provider_still_honest(client):
    t, cid = await register(client)
    admin = await login(client, "admin")
    await client.patch(f"{C}/{cid}/status", headers=admin, json={"new_status": "IN_PROGRESS"})
    assert all(n.status == "NOT_SENT_NO_PROVIDER" for n in await notifications() if n.template_code == "STATUS_CHANGE")
    d = (await client.get("/api/v1/admin/diagnostics", headers=admin)).json()
    assert d["messaging_provider"] == "none" and d["messaging_ready"] is False


def test_e164_and_provider_availability():
    assert messaging.to_e164("9876543210") == "+919876543210" and messaging.to_e164("+14155550100") == "+14155550100"
    assert messaging.TwilioMessaging().available is False    # no credentials in the test environment


async def test_twilio_provider_reports_missing_credentials_honestly():
    r = await messaging.TwilioMessaging().send("9876543210", "hi")
    assert r.ok is False and "missing" in r.error


# ============================================================ KI-13
async def test_recording_download_uses_basic_auth_and_twilio_wav_suffix(client, monkeypatch):
    import httpx
    from app.providers import ai
    from conftest import FakeSTT, WEBM
    seen = {}

    class FakeResp:
        status_code, content = 200, WEBM

    class FakeClient:
        def __init__(self, *a, **k): pass
        async def __aenter__(self): return self
        async def __aexit__(self, *a): return False
        async def get(self, url, auth=None):
            seen["url"], seen["auth"] = url, auth
            return FakeResp()

    from app.api.v1.endpoints import telephony
    monkeypatch.setattr(telephony.httpx, "AsyncClient", FakeClient)
    monkeypatch.setattr(telephony, "_is_public_host", lambda h: True)
    ai.set_stt_chain([FakeSTT("Drainage is blocked in Belur near the temple", detected="en")])
    settings.TELEPHONY_RECORDING_HOSTS, settings.TELEPHONY_PROVIDER_USER, settings.TELEPHONY_PROVIDER_PASSWORD = "api.twilio.com", "ACxxx", "tok"
    try:
        r = await client.post("/api/v1/telephony/recording", json={"call_sid": "CA1", "duration_seconds": 5,
                              "recording_url": "https://api.twilio.com/2010-04-01/Accounts/ACxxx/Recordings/RE123"})
    finally:
        settings.TELEPHONY_RECORDING_HOSTS = settings.TELEPHONY_PROVIDER_USER = settings.TELEPHONY_PROVIDER_PASSWORD = ""
    assert r.status_code == 200, r.text
    assert seen["url"].endswith("/Recordings/RE123.wav") and seen["auth"] == ("ACxxx", "tok")
    assert "Drainage" in r.json()["turn_result"]["transcript"]


# ============================================================ KI-14
class FakeRedis:
    def __init__(self): self.d, self.ttl = {}, {}
    async def incr(self, k): self.d[k] = self.d.get(k, 0) + 1; return self.d[k]
    async def expire(self, k, s): self.ttl[k] = s


class BrokenRedis:
    async def incr(self, k): raise ConnectionError("down")
    async def expire(self, k, s): raise ConnectionError("down")


async def test_redis_counter_enforces_limit_and_sets_expiry(client):
    settings.RATE_LIMIT_ENABLED = True
    fake = FakeRedis()
    rate_limiter.set_redis_client(fake)
    try:
        codes = [(await client.post("/api/v1/auth/login", json={"identifier": "nobody", "password": "x"})).status_code for _ in range(12)]
    finally:
        settings.RATE_LIMIT_ENABLED = False
    assert codes[:10] == [401] * 10 and codes[10:] == [429, 429]
    assert fake.d and all(k.startswith("gs:rl:auth:") for k in fake.d) and fake.ttl


async def test_redis_outage_falls_back_to_memory_and_keeps_serving(client):
    settings.RATE_LIMIT_ENABLED = True
    rate_limiter.set_redis_client(BrokenRedis())
    try:
        codes = [(await client.post("/api/v1/auth/login", json={"identifier": "nobody", "password": "x"})).status_code for _ in range(11)]
    finally:
        settings.RATE_LIMIT_ENABLED = False
    assert codes[:10] == [401] * 10 and codes[10] == 429            # memory limiter still protects, requests are not failed by the outage


# ============================================================ KI-15
async def test_login_sets_httponly_cookie_and_cookie_auth_needs_csrf_header_for_changes(client):
    r = await client.post("/api/v1/auth/login", json={"identifier": "admin", "password": "Password@123"})
    sc = r.headers["set-cookie"].lower()
    assert "gs_session=" in sc and "httponly" in sc and "samesite=lax" in sc
    # the cookie jar of the client now signs requests (no Authorization header)
    assert (await client.get("/api/v1/auth/me")).status_code == 200
    assert (await client.get(C)).status_code == 200
    bad = await client.post("/api/v1/auth/change-password", json={"current_password": "x", "new_password": "Whatever@1234"})
    assert bad.status_code == 403 and "X-Requested-With" in bad.text                      # CSRF defence for cookie sessions
    ok = await client.post("/api/v1/auth/change-password", headers={"X-Requested-With": "GramSetu"}, json={"current_password": "x", "new_password": "Whatever@1234"})
    assert ok.status_code == 400                                                       # got past CSRF: wrong current password
    out = await client.post("/api/v1/auth/logout", headers={"X-Requested-With": "GramSetu"})
    assert out.status_code == 204
    client.cookies.clear()
    assert (await client.get("/api/v1/auth/me")).status_code == 401


async def test_bearer_header_still_works_without_cookie_and_cookie_can_be_turned_off(client):
    h = await login(client, "admin")
    client.cookies.clear()
    assert (await client.get("/api/v1/auth/me", headers=h)).status_code == 200
    assert (await client.post("/api/v1/auth/change-password", headers=h, json={"current_password": "x", "new_password": "Whatever@1234"})).status_code == 400   # Bearer needs no CSRF header
    settings.AUTH_COOKIE_ENABLED = False
    r = await client.post("/api/v1/auth/login", json={"identifier": "admin", "password": "Password@123"})
    assert "set-cookie" not in r.headers
    client.cookies.clear()
    assert (await client.get("/api/v1/auth/me")).status_code == 401


async def test_cors_allows_credentials_only_for_listed_origin(client):
    r = await client.options("/api/v1/auth/login", headers={"Origin": "http://localhost:3000", "Access-Control-Request-Method": "POST",
                                                           "Access-Control-Request-Headers": "x-requested-with,content-type"})
    assert r.headers.get("access-control-allow-origin") == "http://localhost:3000" and r.headers.get("access-control-allow-credentials") == "true"
    bad = await client.options("/api/v1/auth/login", headers={"Origin": "http://evil.example", "Access-Control-Request-Method": "POST"})
    assert "access-control-allow-origin" not in bad.headers


# ============================================================ KI-16
def test_concepts_match_across_wording_and_unrelated_do_not():
    assert concept_similarity("The drain is clogged near the temple", "Gutter blocked near temple") >= 0.5
    assert concept_similarity("Street lamp not working", "Streetlight is broken") >= 0.3
    assert concept_similarity("Garbage dumped near school", "Street lamp not working") < 0.2
    assert ngram_similarity("ಒಳಚರಂಡಿ ಮುಚ್ಚಿಹೋಗಿದೆ", "ಒಳಚರಂಡಿ ಮುಚ್ಚಿದೆ") > 0.4        # Kannada spelling/suffix variants


async def test_different_wording_same_problem_is_suggested_and_different_problem_is_not(client):
    _, a = await register(client, text="Drainage is blocked in Belur near the temple", landmark="temple")
    _, b = await register(client, text="The gutter is clogged and overflowing near Belur temple", phone="9000022222", landmark="temple")
    _, c = await register(client, text="Drainage overflowing in Belur near the market far away", phone="9000033333", landmark="market")
    admin = await login(client, "admin")
    links = (await client.get(f"{C}/duplicates", headers=admin)).json()
    pairs = {frozenset((l["a"]["id"], l["b"]["id"])) for l in links}
    assert frozenset((a, b)) in pairs                                                     # same problem, different words -> suggested
    assert frozenset((a, c)) not in pairs and frozenset((b, c)) not in pairs              # different landmark -> not suggested
    async with AsyncSessionLocal() as db:
        assert all(l.status == "SUGGESTED" for l in (await db.execute(select(ComplaintDuplicateLink))).scalars().all())   # never auto-linked


async def test_english_summary_lets_a_kannada_complaint_match_an_english_one():
    class C:   # minimal stand-ins; _similarity only reads these fields
        def __init__(self, text, lang, en, lm, ward="w1"):
            self.clean_description, self.language, self.summary_translation_en, self.landmark, self.ward_id = text, lang, en, lm, ward
    kn = C("ಒಳಚರಂಡಿ ಮುಚ್ಚಿಹೋಗಿದೆ", "kn", "Drain is blocked near the temple", "temple")
    en = C("The drainage is clogged near the temple", "en", None, "temple")
    other = C("Garbage dumped near the school", "en", None, "school")
    assert _similarity(kn, en) >= settings.DUPLICATE_THRESHOLD
    assert _similarity(kn, other) < settings.DUPLICATE_THRESHOLD


async def test_llm_judge_answers_are_trusted_only_when_clear():
    from conftest import FakeLLM
    from app.providers import ai
    from app.services import duplicate_service as ds

    class C:
        def __init__(self, text): self.clean_description, self.landmark = text, "bus stand"
    a, b = C("Water leaking from the main pipe"), C("Tap supply broken and pavement wet")
    ai.set_llm(FakeLLM({"same_problem": True}))
    assert await ds._llm_says_same(a, b) is True
    ai.set_llm(FakeLLM({"same_problem": False}))
    assert await ds._llm_says_same(a, b) is False
    ai.set_llm(FakeLLM(raw="not json"))
    assert await ds._llm_says_same(a, b) is False          # an unusable answer never creates a link
    ai.set_llm(None)
    assert await ds._llm_says_same(a, b) is False          # no model: nothing decided
    assert settings.DUPLICATE_LLM_JUDGE is False            # off by default (costs one AI call per borderline pair)


# ============================================================ hierarchy + taluk extras
async def test_public_hierarchy_chain_and_taluk_tree(client):
    chain = (await client.get("/api/v1/panchayat/hierarchy")).json()
    assert [l["level"] for l in chain] == ["STATE", "DISTRICT", "TALUK", "GRAM_PANCHAYAT", "GRAM_SETU"]
    assert chain[0]["name"] == "Karnataka" and chain[-1]["name"] == "GramSetu"
    await register(client)
    admin = await login(client, "admin")
    r = await client.post("/api/v1/admin/taluk-officers", headers=admin, json={"username": "taluk_t1", "full_name": "T One", "phone": "9876599903",
                          "initial_password": "Taluk@12345", "taluk": "Demo Taluk"})
    assert r.status_code == 200
    t = await login(client, "taluk_t1", "Taluk@12345")
    tree = (await client.get("/api/v1/taluk/tree", headers=t)).json()
    assert tree["taluk"] == "Demo Taluk" and tree["panchayats"][0]["villages"] and tree["panchayats"][0]["total"] >= 1
    s = (await client.get("/api/v1/taluk/summary", headers=t)).json()
    assert s["by_department"] and all({"total", "resolved"} <= set(v) for v in s["by_department"].values())
