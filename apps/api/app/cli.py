"""Operations CLI:  python -m app.cli create-admin | purge-audio | run-sla"""
import asyncio
import getpass
import os
import sys

from sqlalchemy import select

from app.core.config import settings
from app.core.database import AsyncSessionLocal
from app.core.security import hash_password, validate_password_strength
from app.models.entities import User


async def create_admin():
    username = os.getenv("ADMIN_USERNAME") or input("Admin username: ").strip()
    phone = os.getenv("ADMIN_PHONE") or input("Mobile (10 digits): ").strip()
    full_name = os.getenv("ADMIN_NAME") or input("Full name: ").strip()
    pwd = os.getenv("ADMIN_PASSWORD") or getpass.getpass("Password: ")
    problem = validate_password_strength(pwd)
    if problem:
        sys.exit(problem)
    async with AsyncSessionLocal() as db:
        if (await db.execute(select(User).where(User.username == username))).scalars().first():
            sys.exit("Username already exists")
        db.add(User(username=username, full_name=full_name, phone=phone, role="PANCHAYAT_ADMIN",
                    hashed_password=hash_password(pwd), must_change_password=True))
        await db.commit()
    print("Administrator created. Password change is required at first login.")


async def purge_audio():
    from app.services.audio_service import audio_service
    async with AsyncSessionLocal() as db:
        print("Deleted recordings:", await audio_service.purge_expired(db))


async def run_sla():
    from app.services.escalation_service import run_sla_cycle
    async with AsyncSessionLocal() as db:
        print(await run_sla_cycle(db))


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else ""
    fn = {"create-admin": create_admin, "purge-audio": purge_audio, "run-sla": run_sla}.get(cmd)
    if not fn:
        sys.exit("usage: python -m app.cli [create-admin|purge-audio|run-sla]")
    asyncio.run(fn())
