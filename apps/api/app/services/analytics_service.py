from datetime import datetime, timedelta, timezone
from typing import Dict
from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.models.entities import (Complaint, Department, Village, Employee, AudioRecording, ComplaintDuplicateLink)
from app.schemas.schemas import (AdminAnalyticsOut, DepartmentWorkload, VillageHotspot, EmployeePerformance, TrendPoint)
from app.services.sla_service import sla_service

PENDING = ["SUBMITTED", "PENDING_VERIFICATION", "REGISTERED", "ACKNOWLEDGED", "ASSIGNED"]


class AnalyticsService:
    @staticmethod
    async def get_dashboard_metrics(db: AsyncSession) -> AdminAnalyticsOut:
        from app.services.complaint_service import to_out, _eager
        complaints = (await db.execute(select(Complaint).options(*_eager()))).scalars().all()
        total = len(complaints)
        breached = lambda c: sla_service.is_breached(c.sla_deadline, c.status)

        cat_counts: Dict[str, int] = {}
        village_counts: Dict[str, int] = {}
        for c in complaints:
            cat_counts[c.category] = cat_counts.get(c.category, 0) + 1
            if c.village:
                village_counts[c.village.name] = village_counts.get(c.village.name, 0) + 1

        deps = (await db.execute(select(Department).where(Department.is_active == True))).scalars().all()
        workloads = []
        for d in deps:
            dc = [c for c in complaints if c.assigned_department_id == d.id]
            workloads.append(DepartmentWorkload(
                department_id=d.id, department_name=d.name, total_assigned=len(dc),
                in_progress=sum(1 for c in dc if c.status == "IN_PROGRESS"),
                resolved=sum(1 for c in dc if c.status in ("RESOLVED", "CLOSED")),
                sla_breaches=sum(1 for c in dc if breached(c))))

        hotspots = []
        for v in (await db.execute(select(Village))).scalars().all():
            vc = [c for c in complaints if c.village_id == v.id]
            cats: Dict[str, int] = {}
            for c in vc:
                cats[c.category] = cats.get(c.category, 0) + 1
            hotspots.append(VillageHotspot(
                village_id=v.id, village_name=v.name, total_complaints=len(vc),
                open_complaints=sum(1 for c in vc if c.status not in ("RESOLVED", "CLOSED")), lat=v.center_lat,
                lng=v.center_lng, top_category=max(cats.items(), key=lambda x: x[1])[0] if cats else "None"))

        emps = (await db.execute(select(Employee).options(selectinload(Employee.user), selectinload(Employee.department)))).scalars().all()
        perf = []
        for e in emps:
            ec = [c for c in complaints if c.assigned_employee_id == e.id]
            perf.append(EmployeePerformance(
                employee_id=e.id, employee_name=e.user.full_name if e.user else e.employee_code,
                department_name=e.department.name if e.department else None,
                open_assigned=sum(1 for c in ec if c.status not in ("RESOLVED", "CLOSED")),
                resolved=sum(1 for c in ec if c.status in ("RESOLVED", "CLOSED")),
                overdue=sum(1 for c in ec if breached(c))))

        finished = [c for c in complaints if c.status in ("RESOLVED", "CLOSED") and c.resolved_at and c.sla_deadline]
        def _a(d): return d if d.tzinfo else d.replace(tzinfo=timezone.utc)
        compliance = round(100 * sum(1 for c in finished if _a(c.resolved_at) <= _a(c.sla_deadline)) / len(finished), 1) if finished else None

        today = datetime.now(timezone.utc).date()
        by_day = {(today - timedelta(days=i)).isoformat(): 0 for i in range(13, -1, -1)}
        for c in complaints:
            k = _a(c.created_at).date().isoformat()
            if k in by_day:
                by_day[k] += 1

        audio_failures = (await db.execute(select(func.count()).select_from(AudioRecording).where(
            AudioRecording.transcription_status.in_(["FAILED", "EMPTY"]), AudioRecording.deleted_at.is_(None)))).scalar() or 0
        dups = (await db.execute(select(func.count()).select_from(ComplaintDuplicateLink).where(ComplaintDuplicateLink.status == "SUGGESTED"))).scalar() or 0
        ratings = [c.feedback_rating for c in complaints if c.feedback_rating]

        recent = sorted(complaints, key=lambda c: c.created_at, reverse=True)[:10]
        return AdminAnalyticsOut(
            total_complaints=total, pending=sum(1 for c in complaints if c.status in PENDING),
            in_progress=sum(1 for c in complaints if c.status == "IN_PROGRESS"),
            resolved=sum(1 for c in complaints if c.status == "RESOLVED"),
            closed=sum(1 for c in complaints if c.status == "CLOSED"),
            overdue_sla=sum(1 for c in complaints if breached(c)),
            category_distribution=cat_counts, village_distribution=village_counts, department_workloads=workloads,
            village_hotspots=hotspots, recent_complaints=[await to_out(db, c, include_audio=False) for c in recent],
            manual_review_pending=sum(1 for c in complaints if c.needs_review and c.status not in ("RESOLVED", "CLOSED")),
            audio_failures=audio_failures, sla_compliance_percent=compliance, employee_performance=perf,
            trend_14d=[TrendPoint(date=k, count=v) for k, v in by_day.items()],
            average_feedback=round(sum(ratings) / len(ratings), 2) if ratings else None, suggested_duplicates=dups)


analytics_service = AnalyticsService()
