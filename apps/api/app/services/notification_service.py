import logging
from datetime import datetime, timezone
from typing import Optional
from sqlalchemy.ext.asyncio import AsyncSession
from app.models.entities import Notification, InAppNotification

logger = logging.getLogger("GramSetu.Notification")


def _mask(phone: str) -> str:
    return phone[:2] + "******" + phone[-2:] if phone and len(phone) >= 6 else "***"


class NotificationService:
    @staticmethod
    async def send_sms_alert(db: AsyncSession, phone: str, message: str, template_code: str = "TICKET_UPDATE") -> Notification:
        """Queues a citizen SMS. No SMS gateway is integrated yet, so the record is honestly marked
        NOT_SENT_NO_PROVIDER. Plug a real gateway (with DLT-approved templates) in here."""
        logger.info("[SMS QUEUED - no provider] to=%s template=%s", _mask(phone), template_code)  # no message body / full number in logs
        notif = Notification(recipient_phone=phone, channel="SMS", template_code=template_code, message=message,
                             status="NOT_SENT_NO_PROVIDER", sent_at=datetime.now(timezone.utc))
        db.add(notif)
        await db.flush()
        return notif

    @staticmethod
    async def notify_user(db: AsyncSession, user_id: str, title: str, message: str,
                          complaint_id: Optional[str] = None, kind: Optional[str] = None):
        db.add(InAppNotification(user_id=user_id, title=title, message=message, complaint_id=complaint_id, kind=kind))
        await db.flush()

    @staticmethod
    async def notify_role(db: AsyncSession, role: str, title: str, message: str,
                          complaint_id: Optional[str] = None, kind: Optional[str] = None):
        db.add(InAppNotification(role=role, title=title, message=message, complaint_id=complaint_id, kind=kind))
        await db.flush()


notification_service = NotificationService()
