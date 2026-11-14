"""SLA warnings and escalation. Never resolves or closes a complaint."""
import asyncio
import logging
from datetime import datetime, timedelta, timezone
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.entities import Complaint, SLARule, SLAEscalation, Employee
from app.services.audit_service import audit_service
from app.services.notification_service import notification_service

logger = logging.getLogger("GramSetu.SLA")
L2_AFTER_HOURS = 24
CLOSED = ("RESOLVED", "CLOSED")


def _aware(dt):
    return dt if dt is None or dt.tzinfo else dt.replace(tzinfo=timezone.utc)


async def run_sla_cycle(db: AsyncSession) -> dict:
    now = datetime.now(timezone.utc)
    rules = {(r.category, r.priority): r for r in (await db.execute(select(SLARule))).scalars().all()}
    open_c = (await db.execute(select(Complaint).where(Complaint.status.notin_(CLOSED), Complaint.sla_deadline.is_not(None)))).scalars().all()
    warned = esc1 = esc2 = 0
    for c in open_c:
        deadline = _aware(c.sla_deadline)
        rule = rules.get((c.category, c.priority))
        warn_h = rule.warning_threshold_hours if rule else max(1, int((c.sla_hours or 48) * 0.25))
        emp_user_id = None
        if c.assigned_employee_id:
            emp = (await db.execute(select(Employee).where(Employee.id == c.assigned_employee_id))).scalars().first()
            emp_user_id = emp.user_id if emp else None

        if now < deadline and (deadline - now) <= timedelta(hours=warn_h) and not c.sla_warning_sent:
            c.sla_warning_sent = True
            warned += 1
            if emp_user_id:
                await notification_service.notify_user(db, emp_user_id, "Deadline approaching",
                                                       f"{c.ticket_id} is due soon.", c.id, "SLA_WARNING")
        if now > deadline and c.escalation_level == 0:
            c.escalation_level, c.is_escalated = 1, True
            c.escalation_reason = "SLA deadline passed - escalated to supervisor"
            db.add(SLAEscalation(complaint_id=c.id, level=1, escalated_to_role="SUPERVISOR", reason=c.escalation_reason))
            await audit_service.log_event(db, c.id, "SYSTEM", "SLA Monitor", "ESCALATED", old_status=c.status,
                                          new_status=c.status, notes=c.escalation_reason)
            await notification_service.notify_role(db, "SUPERVISOR", "Complaint overdue", f"{c.ticket_id} missed its deadline.", c.id, "SLA_OVERDUE")
            if emp_user_id:
                await notification_service.notify_user(db, emp_user_id, "Complaint overdue", f"{c.ticket_id} is overdue.", c.id, "SLA_OVERDUE")
            esc1 += 1
        elif c.escalation_level == 1 and now > deadline + timedelta(hours=L2_AFTER_HOURS):
            c.escalation_level = 2
            c.escalation_reason = "Still unresolved after supervisor escalation - escalated to administrator"
            db.add(SLAEscalation(complaint_id=c.id, level=2, escalated_to_role="PANCHAYAT_ADMIN", reason=c.escalation_reason))
            await audit_service.log_event(db, c.id, "SYSTEM", "SLA Monitor", "ESCALATED", old_status=c.status,
                                          new_status=c.status, notes=c.escalation_reason)
            await notification_service.notify_role(db, "PANCHAYAT_ADMIN", "SLA violation", f"{c.ticket_id} is still unresolved.", c.id, "SLA_VIOLATION")
            esc2 += 1
    await db.commit()
    return {"warned": warned, "escalated_l1": esc1, "escalated_l2": esc2}


async def sla_worker_loop(session_factory, interval: int):
    while True:
        try:
            async with session_factory() as db:
                await run_sla_cycle(db)
        except Exception:
            logger.exception("SLA cycle failed")
        await asyncio.sleep(interval)
