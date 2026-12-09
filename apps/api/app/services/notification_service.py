import logging
from datetime import datetime, timezone
from typing import Optional
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from app.core.config import settings
from app.models.entities import Notification, InAppNotification
from app.providers.messaging import get_messaging

logger = logging.getLogger("GramSetu.Notification")


def _mask(phone: str) -> str:
    return phone[:2] + "******" + phone[-2:] if phone and len(phone) >= 6 else "***"


class NotificationService:
    @staticmethod
    async def _deliver(notif: Notification, phone: str, message: str, channel: str, template_code: str):
        """Send one message and record the true outcome: SENT, FAILED, or NOT_SENT_NO_PROVIDER."""
        provider = get_messaging()
        if not provider.available:
            notif.status = "NOT_SENT_NO_PROVIDER"
            logger.info("[%s NOT SENT - no provider] to=%s template=%s", channel.upper(), _mask(phone), template_code)
            return
        res = await provider.send(phone, message, channel, template_code)
        notif.status = "SENT" if res.ok else "FAILED"
        if res.ok:
            logger.info("[%s SENT via %s] to=%s template=%s", channel.upper(), res.provider, _mask(phone), template_code)
        else:
            logger.warning("[%s FAILED via %s] to=%s template=%s reason=%s", channel.upper(), res.provider, _mask(phone), template_code, res.error)   # never the message body or full number

    @staticmethod
    async def send_sms_alert(db: AsyncSession, phone: Optional[str], message: str, template_code: str = "TICKET_UPDATE") -> Optional[Notification]:
        """Sends a citizen message on every channel in NOTIFY_CHANNELS (sms, whatsapp). A failed send never breaks the
        complaint workflow: the record says FAILED and an administrator can retry it. Returns the first record."""
        if not phone:   # the citizen gave no number: nothing to send
            return None
        first = None
        for channel in (settings.notify_channels or ["sms"]):
            notif = Notification(recipient_phone=phone, channel=channel.upper(), template_code=template_code, message=message,
                                 status="QUEUED", sent_at=datetime.now(timezone.utc))
            db.add(notif)
            await NotificationService._deliver(notif, phone, message, channel, template_code)
            first = first or notif
        await db.flush()
        return first

    @staticmethod
    async def retry_failed(db: AsyncSession, limit: int = 50) -> dict:
        rows = (await db.execute(select(Notification).where(Notification.status == "FAILED").order_by(Notification.sent_at).limit(limit))).scalars().all()
        ok = 0
        for n in rows:
            await NotificationService._deliver(n, n.recipient_phone, n.message, (n.channel or "SMS").lower(), n.template_code or "RETRY")
            n.sent_at = datetime.now(timezone.utc)
            ok += 1 if n.status == "SENT" else 0
        await db.commit()
        return {"tried": len(rows), "sent": ok, "still_failed": len(rows) - ok}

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
