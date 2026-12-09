from datetime import datetime, timedelta, timezone
from typing import Optional, List, Any
import bcrypt
import jwt
from fastapi import HTTPException, status, Depends, Request
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from app.core.config import settings

security_bearer = HTTPBearer(auto_error=False)

async def _get_db_dep():
    from app.core.database import AsyncSessionLocal
    async with AsyncSessionLocal() as session:
        yield session

def hash_password(password: str) -> str:
    pwd_bytes = password.encode("utf-8")
    salt = bcrypt.gensalt(rounds=settings.BCRYPT_ROUNDS)
    return bcrypt.hashpw(pwd_bytes, salt).decode("utf-8")

def verify_password(plain_password: str, hashed_password: str) -> bool:
    try:
        return bcrypt.checkpw(plain_password.encode("utf-8"), hashed_password.encode("utf-8"))
    except Exception:
        return False

def validate_password_strength(password: str) -> Optional[str]:
    """Return an error message, or None when the password is acceptable."""
    if len(password) < settings.MIN_PASSWORD_LENGTH:
        return f"Password must be at least {settings.MIN_PASSWORD_LENGTH} characters"
    if not any(c.islower() for c in password) or not any(c.isupper() for c in password):
        return "Password needs upper and lower case letters"
    if not any(c.isdigit() for c in password):
        return "Password needs at least one digit"
    return None

def create_access_token(data: dict, expires_delta: Optional[timedelta] = None) -> str:
    to_encode = data.copy()
    if expires_delta:
        expire = datetime.now(timezone.utc) + expires_delta
    else:
        expire = datetime.now(timezone.utc) + timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES)
    to_encode.update({"exp": expire})
    encoded_jwt = jwt.encode(to_encode, settings.SECRET_KEY, algorithm=settings.ALGORITHM)
    return encoded_jwt

def decode_access_token(token: str) -> Optional[dict]:
    try:
        payload = jwt.decode(token, settings.SECRET_KEY, algorithms=[settings.ALGORITHM])
        return payload
    except Exception:
        return None

CSRF_HEADER = "x-requested-with"
CSRF_VALUE = "gramsetu"
SAFE_METHODS = ("GET", "HEAD", "OPTIONS")


async def get_current_user_payload(
    request: Request,
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(security_bearer),
    db=Depends(_get_db_dep),
) -> dict:
    token = credentials.credentials if credentials else None
    if not token and settings.AUTH_COOKIE_ENABLED:
        # KI-15: the HttpOnly sign-in cookie. JavaScript cannot read it, so a script injected into the page cannot steal the session.
        token = request.cookies.get(settings.AUTH_COOKIE_NAME)
        if token and request.method not in SAFE_METHODS and request.headers.get(CSRF_HEADER, "").lower() != CSRF_VALUE:
            # cookie-authenticated changes must carry a header that a foreign website cannot add (CSRF defence, on top of SameSite)
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Missing X-Requested-With: GramSetu header")
    if not token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication credentials not provided",
            headers={"WWW-Authenticate": "Bearer"},
        )
    payload = decode_access_token(token)
    if not payload:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired access token",
            headers={"WWW-Authenticate": "Bearer"},
        )
    # Server-side revocation: disabled user, logout or password change invalidates old tokens
    from sqlalchemy import select
    from app.models.entities import User
    res = await db.execute(select(User).where(User.id == payload.get("user_id")))
    user = res.scalars().first()
    if not user or not user.is_active or int(payload.get("tv", 0)) != int(user.token_version or 0):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Session expired. Please sign in again.",
            headers={"WWW-Authenticate": "Bearer"},
        )
    return payload

class RoleChecker:
    def __init__(self, allowed_roles: List[str]):
        self.allowed_roles = allowed_roles

    def __call__(self, payload: dict = Depends(get_current_user_payload)) -> dict:
        role = payload.get("role")
        if not role or role not in self.allowed_roles:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Access forbidden: requires one of {self.allowed_roles}",
            )
        return payload
