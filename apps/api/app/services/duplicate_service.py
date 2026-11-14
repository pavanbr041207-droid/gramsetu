"""Suggests (never applies) duplicate links. A human decides."""
from datetime import datetime, timedelta, timezone
from sqlalchemy import select, and_, or_
from sqlalchemy.ext.asyncio import AsyncSession
from app.models.entities import Complaint, ComplaintDuplicateLink
from app.services.understanding import tokens, token_matches

WINDOW_DAYS = 14
THRESHOLD = 0.45


def _similarity(a: Complaint, b: Complaint) -> float:
    ta = set(tokens(a.clean_description)); tb = set(tokens(b.clean_description))
    jac = len(ta & tb) / len(ta | tb) if ta and tb else 0.0
    lm = 0.0
    if a.landmark and b.landmark:
        la, lb = tokens(a.landmark), tokens(b.landmark)
        if la and lb:
            lm = sum(1 for x in la if any(token_matches(x, y) for y in lb)) / max(len(la), len(lb))
    ward = 1.0 if (a.ward_id and a.ward_id == b.ward_id) else 0.0
    return round(0.5 * jac + 0.35 * lm + 0.15 * ward, 3)


async def suggest_duplicates(db: AsyncSession, complaint: Complaint) -> int:
    since = datetime.now(timezone.utc) - timedelta(days=WINDOW_DAYS)
    rows = (await db.execute(select(Complaint).where(
        Complaint.id != complaint.id, Complaint.village_id == complaint.village_id,
        Complaint.category == complaint.category, Complaint.status.notin_(["CLOSED"]),
        Complaint.created_at >= since))).scalars().all()
    n = 0
    for other in rows:
        score = _similarity(complaint, other)
        if score < THRESHOLD:
            continue
        exists = (await db.execute(select(ComplaintDuplicateLink).where(or_(
            and_(ComplaintDuplicateLink.complaint_id == complaint.id, ComplaintDuplicateLink.candidate_id == other.id),
            and_(ComplaintDuplicateLink.complaint_id == other.id, ComplaintDuplicateLink.candidate_id == complaint.id))))).scalars().first()
        if not exists:
            db.add(ComplaintDuplicateLink(complaint_id=complaint.id, candidate_id=other.id, score=score))
            n += 1
    await db.flush()
    return n
