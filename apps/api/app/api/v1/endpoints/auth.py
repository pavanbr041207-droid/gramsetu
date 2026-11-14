from datetime import datetime, timedelta, timezone
from fastapi import APIRouter, Depends, HTTPException, status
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
OFFICIAL_ROLES = ("EMPLOYEE", "SUPERVISOR", "PANCHAYAT_ADMIN", "SYSTEM_ADMIN")
_DUMMY_HASH = hash_password("timing-equalizer-Password1")
BAD_LOGIN = "Incorrect username/mobile or password"


def _aware(dt):
    return dt.replace(tzinfo=timezone.utc) if dt and dt.tzinfo is None else dt


@router.post("/login", response_model=TokenResponse, dependencies=[Depends(rate_limit_auth)])
async def login(req: LoginRequest, db: AsyncSession = Depends(get_db)):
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
        raise HTTPException(status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                            detail=f"Account temporarily locked. Try again in {settings.LOCKOUT_MINUTES} minutes.")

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
                                 "full_name": user.full_name, "department_id": department_id, "tv": user.token_version or 0})
    return TokenResponse(access_token=token, role=user.role, user_id=user.id, full_name=user.full_name,
                         username=user.username, department_id=department_id, village_id=village_id,
                         must_change_password=bool(user.must_change_password))


@router.get("/me", response_model=UserOut)
async def get_me(payload: dict = Depends(get_current_user_payload), db: AsyncSession = Depends(get_db)):
    user = (await db.execute(select(User).where(User.id == payload.get("user_id")))).scalars().first()
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    return user


@router.post("/logout", status_code=204)
async def logout(payload: dict = Depends(get_current_user_payload), db: AsyncSession = Depends(get_db)):
    """Server-side revocation: bumps token_version so every issued token for this user stops working."""
    user = (await db.execute(select(User).where(User.id == payload.get("user_id")))).scalars().first()
    user.token_version = (user.token_version or 0) + 1
    await db.commit()


@router.post("/change-password", status_code=204, dependencies=[Depends(rate_limit_auth)])
async def change_password(req: ChangePasswordRequest, payload: dict = Depends(get_current_user_payload),
                          db: AsyncSession = Depends(get_db)):
    user = (await db.execute(select(User).where(User.id == payload.get("user_id")))).scalars().first()
    if not verify_password(req.current_password, user.hashed_password):
        raise HTTPException(status_code=400, detail="Current password is incorrect")
    problem = validate_password_strength(req.new_password)
    if problem:
        raise HTTPException(status_code=422, detail=problem)
    if verify_password(req.new_password, user.hashed_password):
        raise HTTPException(status_code=422, detail="New password must be different")
    user.hashed_password, user.must_change_password = hash_password(req.new_password), False
    user.token_version = (user.token_version or 0) + 1
    await db.commit()
