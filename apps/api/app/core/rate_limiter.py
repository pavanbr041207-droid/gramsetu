import time
import logging
from collections import defaultdict
from typing import Callable, Optional
from fastapi import Request, HTTPException, status
from starlette.exceptions import HTTPException as StarletteHTTPException
from app.core.errors import CodedHTTPException
from app.core.config import settings

logger = logging.getLogger("GramSetu.RateLimit")

# KI-14: per-process memory by default. With REDIS_URL set, counters live in Redis so several server processes
# (or containers) share ONE limit. If Redis is unreachable the limiter falls back to memory and keeps serving:
# a cache outage must never lock citizens out.

TOO_MANY = "Too many requests. Please wait a moment."


def too_many(wait: int):
    wait = max(1, int(wait))
    return CodedHTTPException(status.HTTP_429_TOO_MANY_REQUESTS, TOO_MANY, "RATE_LIMITED", {"retry_after_seconds": wait}, {"Retry-After": str(wait)})


class InMemoryRateLimiter:
    def __init__(self, requests_limit: int, window_seconds: int):
        self.limit, self.window = requests_limit, window_seconds
        self.records = defaultdict(list)

    def check(self, key: str):
        if not settings.RATE_LIMIT_ENABLED:
            return
        now = time.time()
        self.records[key] = [t for t in self.records[key] if now - t < self.window]
        if len(self.records[key]) >= self.limit:
            raise too_many(self.records[key][0] + self.window - now)
        self.records[key].append(now)

    def reset(self):
        self.records.clear()


_redis = None            # shared async client (created lazily)
_redis_override = None   # tests inject a fake here
_redis_down_until = 0.0  # after a failure, use memory for a short while


def set_redis_client(client):
    """Tests / special setups: use this object as the Redis client (needs incr, expire, ttl)."""
    global _redis_override, _redis_down_until
    _redis_override, _redis_down_until = client, 0.0


async def _get_redis():
    global _redis
    if _redis_override is not None:
        return _redis_override
    if not settings.REDIS_URL:
        return None
    if time.time() < _redis_down_until:
        return None
    if _redis is None:
        try:
            import redis.asyncio as aioredis
            _redis = aioredis.from_url(settings.REDIS_URL, socket_connect_timeout=1, socket_timeout=1, decode_responses=True)
        except Exception as e:
            logger.warning("Redis rate limiting unavailable (%s); using memory", type(e).__name__)
            return None
    return _redis


class Limiter:
    """Fixed window counter: INCR a key per (scope, client, window slot). Same limits as the memory version."""

    def __init__(self, limit: int, window: int, scope: str):
        self.limit, self.window, self.scope = limit, window, scope
        self.memory = InMemoryRateLimiter(limit, window)

    async def check(self, key: str):
        global _redis_down_until
        if not settings.RATE_LIMIT_ENABLED:
            return
        client = await _get_redis()
        if client is not None:
            try:
                slot = int(time.time() // self.window)
                rkey = f"gs:rl:{key}:{slot}"
                n = await client.incr(rkey)
                if n == 1:
                    await client.expire(rkey, self.window + 1)
                if n > self.limit:
                    raise too_many(self.window - (time.time() % self.window))
                return
            except StarletteHTTPException:   # the 429 itself (also CodedHTTPException): not a Redis failure
                raise
            except Exception as e:   # Redis down: degrade to memory instead of failing requests
                _redis_down_until = time.time() + 30
                logger.warning("Redis rate limit failed (%s); using memory for 30 s", type(e).__name__)
        self.memory.check(key)

    def reset(self):
        self.memory.reset()


def client_ip(request: Request) -> str:
    fwd = request.headers.get("x-forwarded-for")
    if fwd and settings.is_production:  # trust the proxy header only behind our own nginx
        return fwd.split(",")[0].strip()
    return request.client.host if request.client else "unknown"


_ALL = []


def limiter_dependency(limit: int, window: int, scope: str, path_param: Optional[str] = None) -> Callable:
    lim = Limiter(limit, window, scope)
    _ALL.append(lim)

    async def dep(request: Request):
        key = f"{scope}:{client_ip(request)}"
        if path_param:
            key += f":{request.path_params.get(path_param, '')}"
        await lim.check(key)
    return dep


def reset_all_limiters():
    for l in _ALL:
        l.reset()


rate_limit_auth = limiter_dependency(10, 60, "auth")
rate_limit_complaints = limiter_dependency(20, 60, "complaints")
rate_limit_audio = limiter_dependency(12, 60, "audio")
rate_limit_conversation = limiter_dependency(60, 60, "conversation")
rate_limit_track = limiter_dependency(8, 300, "track", path_param="ticket")
