from datetime import datetime, timedelta, timezone
from fastapi import APIRouter, Depends, HTTPException, Response, status
from app.core.errors import CodedHTTPException
from sqlalchemy import select, or_
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.database import get_db
from app.core.rate_limiter import rate_limit_auth
from app.core.security import (verify_password, hash_password, create_access_token, get_current_user_payload,
                               validate_password_strength)
from app.models.entities import User, Employee
from app.schemas.schemas import LoginRequest, TokenResponse, UserOut, ChangePasswordRequest

router = APIRouter(prefix="/auth", tags=["Authentication"])
OFFICIAL_ROLES = ("EMPLOYEE", "SUPERVISOR", "PANCHAYAT_ADMIN", "SYSTEM_ADMIN", "TALUK_OFFICER")
_DUMMY_HASH = hash_password("timing-equalizer-Password1")
BAD_LOGIN = "Incorrect username/mobile or password"


def _aware(dt):
    return dt.replace(tzinfo=timezone.utc) if dt and dt.tzinfo is None else dt


@router.post("/login", response_model=TokenResponse, dependencies=[Depends(rate_limit_auth)])
async def login(req: LoginRequest, response: Response, db: AsyncSession = Depends(get_db)):
    """Officials only (employee, supervisor, administrators). Citizens do not log in.
    Identifier = username OR 10-digit mobile number."""
    ident = req.identifier.strip()
    digits = "".join(c for c in ident if c.isdigit())
    phone = digits[-10:] if len(digits) >= 10 and digits == "".join(ident.replace("+", "").split()) else None
    cond = User.username == ident if not phone else or_(User.phone == phone, User.username == ident)
    users = (await db.execute(select(User).where(cond, User.role.in_(OFFICIAL_ROLES)))).scalars().all()
    user = users[0] if len(users) == 1 else None   # a mobile shared by two accounts is refused, not guessed

    now = datetime.now(timezone.utc)
    if user and user.locked_until and _aware(user.locked_until) > now:
        wait = max(1, int((_aware(user.locked_until) - now).total_seconds()))
        raise CodedHTTPException(status.HTTP_429_TOO_MANY_REQUESTS, f"Account temporarily locked. Try again in {settings.LOCKOUT_MINUTES} minutes.",
                                 "LOGIN_LOCKED", {"retry_after_seconds": wait}, {"Retry-After": str(wait)})

    ok = verify_password(req.password, user.hashed_password if user else _DUMMY_HASH)  # constant-ish time
    if not user or not ok or not user.is_active:
        if user and user.is_active:
            user.failed_attempts = (user.failed_attempts or 0) + 1
            if user.failed_attempts >= settings.MAX_FAILED_LOGINS:
                user.locked_until, user.failed_attempts = now + timedelta(minutes=settings.LOCKOUT_MINUTES), 0
            await db.commit()
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail=BAD_LOGIN)

    user.failed_attempts, user.locked_until = 0, None
    await db.commit()

    department_id = village_id = None
    if user.role == "EMPLOYEE":
        emp = (await db.execute(select(Employee).where(Employee.user_id == user.id))).scalars().first()
        if emp:
            department_id, village_id = emp.department_id, emp.village_id

    token = create_access_token({"sub": user.id, "user_id": user.id, "username": user.username, "role": user.role,
                                 "full_name": user.full_name, "department_id": department_id, "taluk": user.taluk, "tv": user.token_version or 0})
    if settings.AUTH_COOKIE_ENABLED:   # KI-15: also sign the browser in with an HttpOnly cookie (the token in the body still works for the Authorization header)
        response.set_cookie(settings.AUTH_COOKIE_NAME, token, max_age=settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60, httponly=True,
                            samesite="lax", secure=settings.is_production, path="/")
    return TokenResponse(access_token=token, role=user.role, user_id=user.id, full_name=user.full_name,
                         username=user.username, department_id=department_id, village_id=village_id, taluk=user.taluk,
                         must_change_password=bool(user.must_change_password))


@router.get("/me", response_model=UserOut)
async def get_me(payload: dict = Depends(get_current_user_payload), db: AsyncSession = Depends(get_db)):
    user = (await db.execute(select(User).where(User.id == payload.get("user_id")))).scalars().first()
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    return user


@router.post("/logout", status_code=204)
async def logout(response: Response, payload: dict = Depends(get_current_user_payload), db: AsyncSession = Depends(get_db)):
    """Server-side revocation: bumps token_version so every issued token for this user stops working."""
    user = (await db.execute(select(User).where(User.id == payload.get("user_id")))).scalars().first()
    user.token_version = (user.token_version or 0) + 1
    await db.commit()
    response.delete_cookie(settings.AUTH_COOKIE_NAME, path="/")


@router.post("/change-password", status_code=204, dependencies=[Depends(rate_limit_auth)])
async def change_password(req: ChangePasswordRequest, payload: dict = Depends(get_current_user_payload),
                          db: AsyncSession = Depends(get_db)):
    user = (await db.execute(select(User).where(User.id == payload.get("user_id")))).scalars().first()
    if not verify_password(req.current_password, user.hashed_password):
        raise HTTPException(status_code=400, detail="Current password is incorrect")
    problem = validate_password_strength(req.new_password)
    if problem:
        raise CodedHTTPException(422, problem, "PASSWORD_WEAK", {"min_length": settings.MIN_PASSWORD_LENGTH, "needs_upper": True, "needs_lower": True, "needs_digit": True})
    if verify_password(req.new_password, user.hashed_password):
        raise CodedHTTPException(422, "New password must be different", "PASSWORD_SAME_AS_OLD")
    user.hashed_password, user.must_change_password = hash_password(req.new_password), False
    user.token_version = (user.token_version or 0) + 1
    await db.commit()
