"""KI-12: sends a citizen message (SMS or WhatsApp) through a replaceable gateway.

Nothing is faked: a provider returns ok=True only when the gateway accepted the message (HTTP 2xx).
Messages carry no personal data beyond the ticket number and the status (the caller builds the text).
"""
import logging
from dataclasses import dataclass
from typing import Optional

import httpx

from app.core.config import settings

logger = logging.getLogger("GramSetu.Messaging")


@dataclass
class SendResult:
    ok: bool
    provider: str
    error: Optional[str] = None


def to_e164(phone: str) -> str:
    """9876543210 -> +919876543210 (the default country code from settings)."""
    digits = "".join(c for c in (phone or "") if c.isdigit() or c == "+")
    if digits.startswith("+"):
        return digits
    return f"{settings.SMS_DEFAULT_COUNTRY_CODE}{digits[-10:]}" if len(digits) >= 10 else digits


class MessagingProvider:
    name = "none"
    available = False

    async def send(self, phone: str, message: str, channel: str = "sms", template_code: Optional[str] = None) -> SendResult:  # pragma: no cover
        return SendResult(False, self.name, "No messaging provider configured")


class NullMessaging(MessagingProvider):
    name = "none"
    available = False


class TwilioMessaging(MessagingProvider):
    """Twilio Programmable Messaging (SMS and WhatsApp). For SMS to Indian numbers Twilio requires DLT registration of the sender and template."""
    name = "twilio"

    @property
    def available(self):
        return bool(settings.TWILIO_ACCOUNT_SID and settings.TWILIO_AUTH_TOKEN)

    async def send(self, phone, message, channel="sms", template_code=None):
        if not self.available:
            return SendResult(False, self.name, "TWILIO_ACCOUNT_SID / TWILIO_AUTH_TOKEN missing")
        to = to_e164(phone)
        if channel == "whatsapp":
            sender, to = settings.TWILIO_WHATSAPP_FROM, f"whatsapp:{to}"
        else:
            sender = settings.TWILIO_SMS_FROM
        if not sender:
            return SendResult(False, self.name, "sender number not configured for " + channel)
        try:
            async with httpx.AsyncClient(timeout=settings.SMS_TIMEOUT_SECONDS) as client:
                r = await client.post(f"https://api.twilio.com/2010-04-01/Accounts/{settings.TWILIO_ACCOUNT_SID}/Messages.json",
                                      auth=(settings.TWILIO_ACCOUNT_SID, settings.TWILIO_AUTH_TOKEN),
                                      data={"From": sender, "To": to, "Body": message[:1500]})
            if r.status_code in (200, 201):
                return SendResult(True, self.name)
            try:
                detail = str(r.json().get("message"))[:150]
            except Exception:
                detail = ""
            return SendResult(False, self.name, f"HTTP {r.status_code} {detail}".strip())
        except Exception as e:
            return SendResult(False, self.name, type(e).__name__)


class WebhookMessaging(MessagingProvider):
    """Any gateway behind a small adapter you control: we POST JSON {to, message, template_code, channel} with a bearer token."""
    name = "webhook"

    @property
    def available(self):
        return bool(settings.MESSAGING_WEBHOOK_URL)

    async def send(self, phone, message, channel="sms", template_code=None):
        if not self.available:
            return SendResult(False, self.name, "MESSAGING_WEBHOOK_URL missing")
        headers = {"Authorization": f"Bearer {settings.MESSAGING_WEBHOOK_TOKEN}"} if settings.MESSAGING_WEBHOOK_TOKEN else {}
        try:
            async with httpx.AsyncClient(timeout=settings.SMS_TIMEOUT_SECONDS) as client:
                r = await client.post(settings.MESSAGING_WEBHOOK_URL, headers=headers,
                                      json={"to": to_e164(phone), "message": message[:1500], "template_code": template_code, "channel": channel})
            return SendResult(200 <= r.status_code < 300, self.name, None if 200 <= r.status_code < 300 else f"HTTP {r.status_code}")
        except Exception as e:
            return SendResult(False, self.name, type(e).__name__)


_override: Optional[MessagingProvider] = None


def get_messaging() -> MessagingProvider:
    if _override is not None:
        return _override
    return {"twilio": TwilioMessaging, "webhook": WebhookMessaging}.get((settings.SMS_PROVIDER or "none").lower(), NullMessaging)()


def set_messaging(p: Optional[MessagingProvider]):
    global _override
    _override = p
