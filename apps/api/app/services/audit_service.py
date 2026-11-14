from typing import Optional
from sqlalchemy.ext.asyncio import AsyncSession
from app.models.entities import ComplaintEvent

class AuditService:
    @staticmethod
    async def log_event(
        db: AsyncSession,
        complaint_id: str,
        actor_role: str,
        actor_name: str,
        event_type: str,
        actor_id: Optional[str] = None,
        old_status: Optional[str] = None,
        new_status: Optional[str] = None,
        notes: Optional[str] = None
    ) -> ComplaintEvent:
        event = ComplaintEvent(
            complaint_id=complaint_id,
            actor_id=actor_id,
            actor_role=actor_role,
            actor_name=actor_name,
            event_type=event_type,
            old_status=old_status,
            new_status=new_status,
            notes=notes
        )
        db.add(event)
        await db.flush()
        return event

audit_service = AuditService()
