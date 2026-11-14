from typing import Tuple, Optional
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func
from app.models.entities import RoutingRule, Department, Employee, Complaint

OPEN_STATUSES = ["SUBMITTED", "REGISTERED", "ACKNOWLEDGED", "ASSIGNED", "IN_PROGRESS", "WAITING_FOR_CITIZEN", "REOPENED"]


class RoutingService:
    @staticmethod
    async def pick_employee(db: AsyncSession, department_id: str, village_id: Optional[str]) -> Optional[str]:
        """Department + village based, least-loaded available employee."""
        load = (select(Complaint.assigned_employee_id.label("eid"), func.count().label("n"))
                .where(Complaint.status.in_(OPEN_STATUSES)).group_by(Complaint.assigned_employee_id).subquery())
        base = (select(Employee, func.coalesce(load.c.n, 0).label("load"))
                .outerjoin(load, load.c.eid == Employee.id)
                .where(Employee.department_id == department_id, Employee.is_available == True))
        if village_id:
            rows = (await db.execute(base.where(Employee.village_id == village_id).order_by("load"))).all()
            if rows:
                return rows[0][0].id
        rows = (await db.execute(base.order_by("load"))).all()
        return rows[0][0].id if rows else None

    @staticmethod
    async def route_complaint(db: AsyncSession, category: str, village_id: Optional[str] = None
                              ) -> Tuple[Optional[str], Optional[str], int, str]:
        """(department_id, employee_id, sla_hours, priority) from administrator-configured rules.
        No rule -> no department (goes to manual review) rather than guessing a department."""
        rule = (await db.execute(select(RoutingRule).where(RoutingRule.category == category,
                                                           RoutingRule.is_active == True))).scalars().first()
        if not rule:
            return None, None, 48, "MEDIUM"
        employee_id = None
        if rule.auto_assign:
            employee_id = await RoutingService.pick_employee(db, rule.department_id, village_id)
        return rule.department_id, employee_id, rule.default_sla_hours, rule.default_priority


routing_service = RoutingService()
