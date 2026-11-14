from datetime import datetime, timedelta, timezone
from typing import Optional

class SLAService:
    @staticmethod
    def calculate_deadline(created_at: datetime, sla_hours: int) -> datetime:
        return created_at + timedelta(hours=sla_hours)

    @staticmethod
    def get_remaining_hours(deadline: Optional[datetime]) -> float:
        if not deadline:
            return 999.0
        now = datetime.now(timezone.utc)
        if deadline.tzinfo is None:
            deadline = deadline.replace(tzinfo=timezone.utc)
        diff = (deadline - now).total_seconds() / 3600.0
        return round(diff, 1)

    @staticmethod
    def is_breached(deadline: Optional[datetime], status: str) -> bool:
        if status in ["RESOLVED", "CLOSED"]:
            return False
        if not deadline:
            return False
        now = datetime.now(timezone.utc)
        if deadline.tzinfo is None:
            deadline = deadline.replace(tzinfo=timezone.utc)
        return now > deadline

sla_service = SLAService()
