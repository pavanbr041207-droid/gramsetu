import time
from collections import defaultdict
from typing import Callable, Optional
from fastapi import Request, HTTPException, status
from app.core.config import settings

# In-memory, per-process. Behind several workers/containers use Redis (see docs/DEPLOYMENT.md).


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
            raise HTTPException(status_code=status.HTTP_429_TOO_MANY_REQUESTS, detail="Too many requests. Please wait a moment.")
        self.records[key].append(now)

    def reset(self):
        self.records.clear()


def client_ip(request: Request) -> str:
    fwd = request.headers.get("x-forwarded-for")
    if fwd and settings.is_production:  # trust the proxy header only behind our own nginx
        return fwd.split(",")[0].strip()
    return request.client.host if request.client else "unknown"


_ALL = []


def limiter_dependency(limit: int, window: int, scope: str, path_param: Optional[str] = None) -> Callable:
    lim = InMemoryRateLimiter(limit, window)
    _ALL.append(lim)

    async def dep(request: Request):
        key = f"{scope}:{client_ip(request)}"
        if path_param:
            key += f":{request.path_params.get(path_param, '')}"
        lim.check(key)
    return dep


def reset_all_limiters():
    for l in _ALL:
        l.reset()


rate_limit_auth = limiter_dependency(10, 60, "auth")
rate_limit_complaints = limiter_dependency(20, 60, "complaints")
rate_limit_audio = limiter_dependency(12, 60, "audio")
rate_limit_conversation = limiter_dependency(60, 60, "conversation")
rate_limit_track = limiter_dependency(8, 300, "track", path_param="ticket")
