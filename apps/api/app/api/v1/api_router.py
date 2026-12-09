from fastapi import APIRouter
from app.api.v1.endpoints import (auth, complaints, conversation, employee, admin, telephony, attachments, health, panchayat, public, audio, appointments, taluk, theme)

api_router = APIRouter()
for r in (health, auth, panchayat, public, conversation, audio, complaints, employee, admin, telephony, attachments, appointments, taluk, theme):
    api_router.include_router(r.router)
