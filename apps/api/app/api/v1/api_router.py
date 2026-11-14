from fastapi import APIRouter
from app.api.v1.endpoints import (auth, complaints, conversation, employee, admin, telephony, attachments, health, panchayat, public, audio)

api_router = APIRouter()
for r in (health, auth, panchayat, public, conversation, audio, complaints, employee, admin, telephony, attachments):
    api_router.include_router(r.router)
