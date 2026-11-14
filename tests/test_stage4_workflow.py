from datetime import datetime, timedelta, timezone
from sqlalchemy import select
from conftest import login
from helpers import register
from app.core.database import AsyncSessionLocal
from app.models.entities import (Complaint, Employee, User, InAppNotification, Notification, SLAEscalation, AssignmentHistory, ComplaintEvent, ComplaintDuplicateLink)
from app.services.escalation_service import run_sla_cycle

C = "/api/v1/complaints"
PNG = b"\x89PNG\r\n\x1a\n" + b"1" * 50


async def assigned_user(complaint_id):
    async with AsyncSessionLocal() as db:
        c = (await db.execute(select(Complaint).where(Complaint.id == complaint_id))).scalars().first()
        e = (await db.execute(select(Employee).where(Employee.id == c.assigned_employee_id))).scalars().first()
        return (await db.execute(select(User).where(User.id == e.user_id))).scalars().first().username


async def test_routing_rule_sends_drainage_to_sanitation_and_assigns_least_loaded(client):
    t, cid = await register(client)
    admin = await login(client, "admin")
    c = (await client.get(f"{C}/{cid}", headers=admin)).json()
    assert c["department_name"] and "Sanitation" in c["department_name"] and c["employee_name"] and c["status"] == "ASSIGNED"
    assert c["sla_deadline"]


async def test_routing_is_configurable_not_hardcoded(client):
    admin = await login(client, "admin")
    deps = (await client.get("/api/v1/admin/departments", headers=admin)).json()
    works = next(d for d in deps if "Works" in d["name"] or "Road" in d["name"] or "WORKS" == d.get("code"))
    rules = (await client.get("/api/v1/admin/routing-rules", headers=admin)).json()
    drain = next(r for r in rules if r["category"] == "DRAINAGE_SEWAGE")
    assert (await client.patch(f"/api/v1/admin/routing-rules/{drain['id']}", headers=admin, json={"department_id": works["id"]})).status_code == 200
    _, cid = await register(client)
    assert (await client.get(f"{C}/{cid}", headers=admin)).json()["assigned_department_id"] == works["id"]


async def test_no_routing_rule_goes_to_manual_review_not_guessed(client):
    admin = await login(client, "admin")
    rules = (await client.get("/api/v1/admin/routing-rules", headers=admin)).json()
    drain = next(r for r in rules if r["category"] == "DRAINAGE_SEWAGE")
    await client.patch(f"/api/v1/admin/routing-rules/{drain['id']}", headers=admin, json={"is_active": False})
    _, cid = await register(client)
    c = (await client.get(f"{C}/{cid}", headers=admin)).json()
    assert c["status"] == "PENDING_VERIFICATION" and c["needs_review"] and c["assigned_employee_id"] is None


async def test_lifecycle_audit_resolution_evidence_and_closure(client):
    t, cid = await register(client)
    owner = await login(client, await assigned_user(cid))
    sup = await login(client, "supervisor")
    st = lambda **b: client.patch(f"{C}/{cid}/status", headers=owner, json=b)
    assert (await st(new_status="IN_PROGRESS", notes="Reached site")).status_code == 200
    assert (await st(new_status="RESOLVED")).status_code == 422                         # description mandatory
    assert (await st(new_status="RESOLVED", resolution_notes="Cleared", notes="x")).status_code == 422   # too short
    assert (await st(new_status="RESOLVED", resolution_notes="Blocked drain cleaned", evidence_urls=["http://evil/x.jpg"])).status_code == 422
    up = await client.post("/api/v1/attachments/evidence", headers=owner, files={"file": ("e.png", PNG, "image/png")})
    assert up.status_code == 200
    r = await st(new_status="RESOLVED", resolution_notes="Blocked drain cleaned and flow restored", evidence_urls=[up.json()["file_url"]])
    assert r.status_code == 200 and r.json()["resolved_at"]
    assert any(a["attachment_type"] == "RESOLUTION_EVIDENCE" for a in r.json()["attachments"])
    assert (await st(new_status="CLOSED")).status_code == 403                           # employee cannot close
    assert (await client.patch(f"{C}/{cid}/status", headers=sup, json={"new_status": "CLOSED", "notes": "Verified on site"})).status_code == 200
    full = (await client.get(f"{C}/{cid}", headers=sup)).json()
    changes = [e for e in full["events"] if e["event_type"] == "STATUS_CHANGE"]
    assert [(e["old_status"], e["new_status"]) for e in changes] == [("ASSIGNED", "IN_PROGRESS"), ("IN_PROGRESS", "RESOLVED"), ("RESOLVED", "CLOSED")]
    assert all(e["actor_name"] and e["created_at"] and e["notes"] for e in changes)
    # file endpoint is authenticated
    name = up.json()["file_url"].split("/")[-1]
    assert (await client.get(f"/api/v1/attachments/files/{name}")).status_code == 401
    assert (await client.get(f"/api/v1/attachments/files/{name}", headers=owner)).status_code == 200


async def test_invalid_transition_rejected(client):
    _, cid = await register(client)
    owner = await login(client, await assigned_user(cid))
    assert (await client.patch(f"{C}/{cid}/status", headers=owner, json={"new_status": "CLOSED"})).status_code == 403
    r = await client.patch(f"{C}/{cid}/status", headers=owner, json={"new_status": "RESOLVED", "resolution_notes": "long enough text here"})
    assert r.status_code == 400                                                          # ASSIGNED -> RESOLVED not allowed


async def test_waiting_for_citizen_requires_question(client):
    _, cid = await register(client)
    owner = await login(client, await assigned_user(cid))
    assert (await client.patch(f"{C}/{cid}/status", headers=owner, json={"new_status": "WAITING_FOR_CITIZEN"})).status_code == 422
    assert (await client.patch(f"{C}/{cid}/status", headers=owner, json={"new_status": "WAITING_FOR_CITIZEN", "notes": "Which plot?"})).status_code == 200


async def test_employee_only_sees_and_touches_own_complaints(client):
    _, mine = await register(client)
    _, other = await register(client, text="Street light not working in Belur near the bus stand")
    owner_mine = await assigned_user(mine)
    owner_other = await assigned_user(other)
    assert owner_mine != owner_other
    h = await login(client, owner_mine)
    ids = [c["id"] for c in (await client.get(C, headers=h)).json()]
    assert mine in ids and other not in ids
    assert (await client.get(f"{C}/{other}", headers=h)).status_code == 403
    assert (await client.patch(f"{C}/{other}/status", headers=h, json={"new_status": "IN_PROGRESS"})).status_code == 403
    assert (await client.post(f"/api/v1/employee/tickets/{other}/work-note", headers=h, json={"notes": "sneaky"})).status_code == 403
    tickets = (await client.get("/api/v1/employee/tickets", headers=h)).json()
    assert other not in [t["id"] for t in tickets]


async def test_supervisor_reassignment_history_and_department_check(client):
    _, cid = await register(client)
    sup = await login(client, "supervisor")
    admin = await login(client, "admin")
    emps = (await client.get("/api/v1/admin/employees", headers=admin)).json()
    c = (await client.get(f"{C}/{cid}", headers=sup)).json()
    same = [e for e in emps if e["department_id"] == c["assigned_department_id"] and e["id"] != c["assigned_employee_id"]]
    diff = next(e for e in emps if e["department_id"] != c["assigned_department_id"])
    assert (await client.post(f"{C}/{cid}/assign", headers=sup, json={"employee_id": diff["id"]})).status_code == 422
    if same:
        assert (await client.post(f"{C}/{cid}/assign", headers=sup, json={"employee_id": same[0]["id"], "notes": "workload"})).status_code == 200
        hist = (await client.get(f"{C}/{cid}/assignment-history", headers=sup)).json()
        assert len(hist["assignments"]) == 2 and hist["assignments"][-1]["reason"] == "workload"
        new_owner = await login(client, "emp_water1")  # any employee cannot reassign
    emp = await login(client, await assigned_user(cid))
    assert (await client.post(f"{C}/{cid}/assign", headers=emp, json={"employee_id": diff["id"]})).status_code == 403


async def test_assignment_creates_in_app_notification_and_sms_is_honest(client):
    _, cid = await register(client)
    user = await assigned_user(cid)
    h = await login(client, user)
    notes = (await client.get("/api/v1/employee/notifications", headers=h)).json()
    assert any(n["kind"] == "ASSIGNED" for n in notes)
    async with AsyncSessionLocal() as db:
        sms = (await db.execute(select(Notification))).scalars().all()
    assert sms and all(n.status == "NOT_SENT_NO_PROVIDER" for n in sms)                  # never claims SENT without a gateway


async def test_sla_warning_escalation_levels_and_never_auto_resolves(client):
    _, cid = await register(client)

    async def get(db):
        return (await db.execute(select(Complaint).where(Complaint.id == cid))).scalars().first()

    async def esc_levels(db):
        return [e.level for e in (await db.execute(select(SLAEscalation).where(SLAEscalation.complaint_id == cid).order_by(SLAEscalation.level))).scalars().all()]

    async with AsyncSessionLocal() as db:
        c = await get(db)
        c.sla_deadline = datetime.now(timezone.utc) + timedelta(hours=1)
        await db.commit()
        await run_sla_cycle(db)
        assert (await get(db)).sla_warning_sent is True and await esc_levels(db) == []
        c = await get(db)
        c.sla_deadline = datetime.now(timezone.utc) - timedelta(hours=2)
        await db.commit()
        await run_sla_cycle(db)
        await run_sla_cycle(db)                                                            # not repeated
        c = await get(db)
        assert c.escalation_level == 1 and c.is_escalated and c.status == "ASSIGNED" and await esc_levels(db) == [1]
        c.sla_deadline = datetime.now(timezone.utc) - timedelta(hours=30)
        await db.commit()
        await run_sla_cycle(db)
        c = await get(db)
        assert c.escalation_level == 2 and c.status not in ("RESOLVED", "CLOSED") and await esc_levels(db) == [1, 2]
        roles = {n.role for n in (await db.execute(select(InAppNotification).where(InAppNotification.complaint_id == cid))).scalars().all() if n.role}
        assert {"SUPERVISOR", "PANCHAYAT_ADMIN"} <= roles


async def test_duplicates_suggested_never_auto_merged_and_linking_keeps_both(client):
    t1, c1 = await register(client, text="Drainage is blocked near the temple in Belur", landmark="temple", phone="9000011111")
    t2, c2 = await register(client, text="Drainage blocked near the temple in Belur", landmark="temple", phone="9000022222", name="Ravi")
    assert t1 != t2
    admin = await login(client, "admin")
    dups = (await client.get(f"{C}/duplicates", headers=admin)).json()
    assert len(dups) == 1 and {dups[0]["a"]["ticket_id"], dups[0]["b"]["ticket_id"]} == {t1, t2}
    assert (await client.get(f"{C}/{c1}", headers=admin)).status_code == 200 and (await client.get(f"{C}/{c2}", headers=admin)).status_code == 200
    assert (await client.post(f"{C}/duplicates/{dups[0]['id']}/link", headers=admin)).status_code == 200
    assert (await client.get(f"{C}/duplicates", headers=admin)).json() == []
    full = (await client.get(f"{C}/{c1}", headers=admin)).json()
    assert any(e["event_type"] == "LINKED_DUPLICATE" for e in full["events"]) and full["audio"] is None
    emp = await login(client, "emp_water1")
    assert (await client.get(f"{C}/duplicates", headers=emp)).status_code == 403


async def test_unrelated_complaints_not_flagged_duplicate(client):
    await register(client, text="Drainage is blocked near the temple in Belur", landmark="temple")
    await register(client, text="Street light not working in Belur near the bus stand", landmark="bus stand")
    admin = await login(client, "admin")
    assert (await client.get(f"{C}/duplicates", headers=admin)).json() == []


async def test_citizen_tracking_feedback_and_reopen_rules(client):
    t, cid = await register(client)
    owner = await login(client, await assigned_user(cid))
    sup = await login(client, "supervisor")
    await client.patch(f"{C}/{cid}/status", headers=owner, json={"new_status": "IN_PROGRESS"})
    await client.patch(f"{C}/{cid}/status", headers=owner, json={"new_status": "RESOLVED", "resolution_notes": "Drain cleaned thoroughly"})
    P = f"/api/v1/public/track/{t}"
    assert (await client.post(f"{P}/reopen", json={"phone_last4": "0000", "reason": "still blocked"})).status_code == 403      # wrong proof
    assert (await client.post(f"{P}/feedback", json={"phone_last4": "1111", "rating": 4, "text": "ok"})).status_code == 200
    assert (await client.post(f"{P}/feedback", json={"phone_last4": "1111", "rating": 5})).status_code == 409                   # once
    view = (await client.post(f"{P}/verify", json={"phone_last4": "1111"})).json()
    assert view["can_reopen"] and view["resolution_notes"] and view["feedback_rating"] == 4
    r = await client.post(f"{P}/reopen", json={"phone_last4": "1111", "reason": "Water is again overflowing"})
    assert r.status_code == 200 and r.json()["status"] == "REOPENED"
    full = (await client.get(f"{C}/{cid}", headers=sup)).json()
    assert full["status"] == "REOPENED" and full["escalation_level"] == 0
    # reopen window
    async with AsyncSessionLocal() as db:
        c = (await db.execute(select(Complaint).where(Complaint.id == cid))).scalars().first()
        c.status, c.resolved_at = "RESOLVED", datetime.now(timezone.utc) - timedelta(days=30)
        c.closed_at = None
        await db.commit()
    assert (await client.post(f"{P}/reopen", json={"phone_last4": "1111", "reason": "too late now"})).status_code == 400
    # open complaint cannot be reopened
    t2, _ = await register(client)
    assert (await client.post(f"/api/v1/public/track/{t2}/reopen", json={"phone_last4": "1111", "reason": "not resolved"})).status_code == 400


async def test_admin_dashboard_metrics_cover_required_sections(client):
    await register(client)
    admin = await login(client, "admin")
    a = (await client.get("/api/v1/admin/analytics", headers=admin)).json()
    for key in ["total_complaints", "pending", "resolved", "overdue_sla", "village_distribution", "category_distribution", "department_workloads",
                "employee_performance", "sla_compliance_percent", "manual_review_pending", "audio_failures", "trend_14d"]:
        assert key in a
    assert a["total_complaints"] >= 25 and len(a["trend_14d"]) == 14 and a["recent_complaints"][0]["village_name"]
