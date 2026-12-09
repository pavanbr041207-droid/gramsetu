import asyncio
from datetime import datetime, timedelta, timezone
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from app.core.security import hash_password
from app.models.entities import (
    User, Village, Ward, Department, Employee,
    Complaint, ComplaintEvent, Attachment, RoutingRule, SLARule, GramPanchayat
)
from app.db.bootstrap import ensure_reference_data

async def seed_database(db: AsyncSession):
    await ensure_reference_data(db)
    # Check if already seeded
    existing_users = await db.execute(select(User))
    if existing_users.scalars().first():
        return

    common_password = hash_password("Password@123")

    # 1. Users & Roles
    users = [
        User(username="admin", full_name="Rajesh Kumar (Panchayat Development Officer)", phone="9876500001", role="PANCHAYAT_ADMIN", hashed_password=common_password),
        User(username="sysadmin", full_name="Vikram Rao (System Security & Infra)", phone="9876500002", role="SYSTEM_ADMIN", hashed_password=common_password),
        User(username="supervisor", full_name="Ananya Sharma (Grievance Supervisor)", phone="9876500003", role="SUPERVISOR", hashed_password=common_password),
    ]

    # 10 Employees
    emp_user_data = [
        ("emp_sanitation1", "Manoj Nayak", "9876510001", "SANITATION"),
        ("emp_sanitation2", "Pooja Patil", "9876510002", "SANITATION"),
        ("emp_water1", "Girish Hegde", "9876510003", "WATER"),
        ("emp_water2", "Kavitha Reddy", "9876510004", "WATER"),
        ("emp_roads1", "Basavaraj Bommai", "9876510005", "WORKS"),
        ("emp_roads2", "Ravi Shankar", "9876510006", "WORKS"),
        ("emp_electric1", "Sanjay Joshi", "9876510007", "ELECTRICAL"),
        ("emp_electric2", "Deepa Bhat", "9876510008", "ELECTRICAL"),
        ("emp_waste1", "Naveen Prasad", "9876510009", "WASTE"),
        ("emp_waste2", "Chandrashekhar M", "9876510010", "WASTE"),
        ("emp_office1", "Meena Kulkarni", "9876510011", "OFFICE"),
    ]

    for username, name, phone, _ in emp_user_data:
        users.append(User(
            username=username,
            full_name=name,
            phone=phone,
            role="EMPLOYEE",
            hashed_password=common_password
        ))

    db.add_all(users)
    await db.flush()

    user_map = {u.username: u for u in users}

    # 2. Villages and Wards
    gp = GramPanchayat(code="DEMO-GP", name="Demo Gram Panchayat", district="Mandya", taluk="Demo Taluk", state="Karnataka",
                       available_languages=["kn", "hi", "en"])  # leader name/photo intentionally NOT set: administrator configures them
    db.add(gp)
    await db.flush()
    villages = [
        Village(name="Rampur", code="RAM", taluk="Rampur Taluk", district="Mandya", state="Karnataka", pin_code="571401", center_lat=12.5234, center_lng=76.8976, name_kn="ರಾಂಪುರ", name_hi="रामपुर", gram_panchayat_id=gp.id),
        Village(name="Shivpur", code="SHI", taluk="Shivpur Taluk", district="Mandya", state="Karnataka", pin_code="571402", center_lat=12.5450, center_lng=76.9120, name_kn="ಶಿವಪುರ", name_hi="शिवपुर", gram_panchayat_id=gp.id),
        Village(name="Belur", code="BEL", taluk="Belur Taluk", district="Hassan", state="Karnataka", pin_code="573115", center_lat=13.1623, center_lng=75.8643, name_kn="ಬೇಲೂರು", name_hi="बेलूर", gram_panchayat_id=gp.id),
    ]
    db.add_all(villages)
    await db.flush()

    vil_map = {v.name: v for v in villages}

    wards = [
        Ward(village_id=vil_map["Rampur"].id, ward_number=1, ward_name="Ward 1 - School & Temple Zone"),
        Ward(village_id=vil_map["Rampur"].id, ward_number=2, ward_name="Ward 2 - Central Market & Bus Stand"),
        Ward(village_id=vil_map["Rampur"].id, ward_number=3, ward_name="Ward 3 - South Agricultural Sector"),
        Ward(village_id=vil_map["Shivpur"].id, ward_number=1, ward_name="Ward 1 - Old Colony"),
        Ward(village_id=vil_map["Shivpur"].id, ward_number=2, ward_name="Ward 2 - Panchayat Bhavan Road"),
        Ward(village_id=vil_map["Shivpur"].id, ward_number=3, ward_name="Ward 3 - Hospital Area"),
        Ward(village_id=vil_map["Belur"].id, ward_number=1, ward_name="Ward 1 - Heritage Temple Road"),
        Ward(village_id=vil_map["Belur"].id, ward_number=2, ward_name="Ward 2 - Anganwadi & Lake Bund"),
        Ward(village_id=vil_map["Belur"].id, ward_number=3, ward_name="Ward 3 - Market Street"),
    ]
    db.add_all(wards)
    await db.flush()

    ward_map = {f"{w.village.name}_{w.ward_number}": w for w in wards}

    # 3. Departments
    departments = [
        Department(name="Sanitation & Public Health", code="SANITATION", name_kn="ನೈರ್ಮಲ್ಯ ಮತ್ತು ಸಾರ್ವಜನಿಕ ಆರೋಗ್ಯ", name_hi="स्वच्छता और सार्वजनिक स्वास्थ्य", responsibilities="Drains, sewage, blocked or overflowing gutters, public toilets, mosquitoes, bad smell and sanitation problems", description="Drainage channels, sewage clearing, anti-larval spraying", contact_email="sanitation@gramsetu.gov.in"),
        Department(name="Water Supply", code="WATER", name_kn="ನೀರು ಸರಬರಾಜು", name_hi="जल आपूर्ति", responsibilities="Drinking water supply, taps, pipelines, borewells, pumps, water shortage and leaks", description="Clean drinking water pipeline, pump maintenance, public taps", contact_email="water@gramsetu.gov.in"),
        Department(name="Public Works & Roads", code="WORKS", name_kn="ಸಾರ್ವಜನಿಕ ಕಾಮಗಾರಿ ಮತ್ತು ರಸ್ತೆಗಳು", name_hi="लोक निर्माण और सड़कें", responsibilities="Roads, potholes, culverts, footpaths, Panchayat buildings, anganwadi and waterlogging on roads", description="Pothole repairs, village roads, culverts and panchayat buildings", contact_email="works@gramsetu.gov.in"),
        Department(name="Street Lighting & Electrical", code="ELECTRICAL", name_kn="ಬೀದಿ ದೀಪ ಮತ್ತು ವಿದ್ಯುತ್", name_hi="स्ट्रीट लाइट और बिजली", responsibilities="Street lights, lamp posts, electric poles and wiring in public places", description="Streetlight poles, LED repairs, phase faults in village", contact_email="electrical@gramsetu.gov.in"),
        Department(name="Panchayat Office - Certificates & Services", code="OFFICE", name_kn="ಪಂಚಾಯತ್ ಕಚೇರಿ ಸೇವೆಗಳು", name_hi="पंचायत कार्यालय सेवाएं", responsibilities="Birth, death, caste and income certificates, ration card, pension and other Panchayat services", description="Certificates, ration card, pension and other services", contact_email="office@gramsetu.gov.in"),
        Department(name="Waste Management & Cleanliness", code="WASTE", name_kn="ತ್ಯಾಜ್ಯ ನಿರ್ವಹಣೆ", name_hi="कचरा प्रबंधन", responsibilities="Garbage collection, dustbins, dumping and solid waste disposal", description="Solid waste collection, dustbin clearing, bio-waste pits", contact_email="waste@gramsetu.gov.in"),
    ]
    db.add_all(departments)
    await db.flush()

    dep_map = {d.code: d for d in departments}

    # 4. Employees
    employees = []
    for username, _, _, dep_code in emp_user_data:
        emp = Employee(
            user_id=user_map[username].id,
            department_id=dep_map[dep_code].id,
            village_id=vil_map["Rampur"].id if "1" in username else vil_map["Shivpur"].id,
            designation=f"{dep_code} Field Officer",
            employee_code=f"EMP-{username.upper()}",
            is_available=True
        )
        employees.append(emp)
    db.add_all(employees)
    await db.flush()

    emp_dict = {e.user.username: e for e in employees}

    # 5. Routing Rules
    routing_rules = [
        RoutingRule(category="DRAINAGE_SEWAGE", department_id=dep_map["SANITATION"].id, default_priority="HIGH", default_sla_hours=24, auto_assign=True),
        RoutingRule(category="WATER_SUPPLY", department_id=dep_map["WATER"].id, default_priority="CRITICAL", default_sla_hours=12, auto_assign=True),
        RoutingRule(category="ROADS", department_id=dep_map["WORKS"].id, default_priority="MEDIUM", default_sla_hours=72, auto_assign=True),
        RoutingRule(category="STREET_LIGHTING", department_id=dep_map["ELECTRICAL"].id, default_priority="MEDIUM", default_sla_hours=48, auto_assign=True),
        RoutingRule(category="WASTE_MANAGEMENT", department_id=dep_map["WASTE"].id, default_priority="MEDIUM", default_sla_hours=24, auto_assign=True),
        RoutingRule(category="PUBLIC_HEALTH_SANITATION", department_id=dep_map["SANITATION"].id, default_priority="HIGH", default_sla_hours=24, auto_assign=True),
        RoutingRule(category="PUBLIC_ASSETS", department_id=dep_map["WORKS"].id, default_priority="LOW", default_sla_hours=96, auto_assign=True),
        RoutingRule(category="CERTIFICATES_SERVICES", department_id=dep_map["OFFICE"].id, default_priority="MEDIUM", default_sla_hours=72, auto_assign=True),
        RoutingRule(category="OTHER", department_id=dep_map["SANITATION"].id, default_priority="LOW", default_sla_hours=48, auto_assign=False),
    ]
    db.add_all(routing_rules)

    # 6. SLA Rules
    sla_rules = [
        SLARule(category="WATER_SUPPLY", priority="CRITICAL", max_resolution_hours=12, warning_threshold_hours=4),
        SLARule(category="DRAINAGE_SEWAGE", priority="HIGH", max_resolution_hours=24, warning_threshold_hours=6),
        SLARule(category="STREET_LIGHTING", priority="MEDIUM", max_resolution_hours=48, warning_threshold_hours=12),
        SLARule(category="ROADS", priority="MEDIUM", max_resolution_hours=72, warning_threshold_hours=18),
        SLARule(category="WASTE_MANAGEMENT", priority="MEDIUM", max_resolution_hours=24, warning_threshold_hours=6),
    ]
    db.add_all(sla_rules)
    await db.flush()

    # 7. Seed 22+ Realistic Complaints
    now = datetime.now(timezone.utc)
    seed_complaints_data = [
        # 1. Drainage Blockage (High, In Progress)
        {
            "ticket_id": "GS-2026-1001",
            "citizen_name": "Suresh Gowda",
            "citizen_phone": "9876543210",
            "channel": "WEB_VOICE",
            "category": "DRAINAGE_SEWAGE",
            "clean_desc": "Drainage channel near Government Primary School is blocked with debris, causing dirty water to spill on the road.",
            "orig_transcript": "arre sir our drainage channel near the government primary school is blocked and dirty sewage water is spilling on road please fix it",
            "vil": "Rampur",
            "ward_num": 1,
            "landmark": "Near Government Primary School",
            "lat": 12.5238, "lng": 76.8980,
            "priority": "HIGH",
            "status": "IN_PROGRESS",
            "dep": "SANITATION",
            "emp": "emp_sanitation1",
            "sla_hrs": 24,
            "created_offset_h": 14,
            "notes": "Desilting crew dispatched with suction equipment."
        },
        # 2. Drinking Water Tap Broken (Critical, In Progress)
        {
            "ticket_id": "GS-2026-1002",
            "citizen_name": "Lakshmi Devi",
            "citizen_phone": "9876543211",
            "channel": "WEB_VOICE",
            "category": "WATER_SUPPLY",
            "clean_desc": "Public drinking water standpost at Temple Square is broken and clean water is leaking continuously onto the road.",
            "orig_transcript": "dekho bhaiya the water standpost near maruti temple is totally broken and pure drinking water is getting wasted",
            "vil": "Rampur",
            "ward_num": 1,
            "landmark": "Opposite Maruti Temple",
            "lat": 12.5245, "lng": 76.8972,
            "priority": "CRITICAL",
            "status": "IN_PROGRESS",
            "dep": "WATER",
            "emp": "emp_water1",
            "sla_hrs": 12,
            "created_offset_h": 6,
            "notes": "Valve replaced, testing water line pressure."
        },
        # 3. Streetlights Dark on Weekly Haat Road (Overdue / Escalated)
        {
            "ticket_id": "GS-2026-1003",
            "citizen_name": "Ramesh Kumar",
            "citizen_phone": "9876543212",
            "channel": "IVR_TELEPHONE",
            "category": "STREET_LIGHTING",
            "clean_desc": "Three streetlight poles are completely dark on the Weekly Market road, creating safety hazard at night.",
            "orig_transcript": "hallo sir weekly santhe road streetlights are not working since 3 days it is very dark",
            "vil": "Rampur",
            "ward_num": 2,
            "landmark": "Near Weekly Market Shed",
            "lat": 12.5230, "lng": 76.8965,
            "priority": "HIGH",
            "status": "IN_PROGRESS",
            "dep": "ELECTRICAL",
            "emp": "emp_electric1",
            "sla_hrs": 24,
            "created_offset_h": 36, # Overdue!
            "is_escalated": True,
            "escalation_reason": "SLA breached by 12 hours. Escalated to Supervisor.",
            "notes": "Replacement LED driver ordered from district supplier."
        },
        # 4. Deep Potholes on Bus Route (Assigned)
        {
            "ticket_id": "GS-2026-1004",
            "citizen_name": "Anand Murthy",
            "citizen_phone": "9876543213",
            "channel": "WEB_VOICE",
            "category": "ROADS",
            "clean_desc": "Severe pothole cluster on main bus route causing two-wheeler accidents during evening commute.",
            "orig_transcript": "huge crater on bus route road two people fell down yesterday near milk dairy",
            "vil": "Shivpur",
            "ward_num": 2,
            "landmark": "In front of Village Milk Dairy",
            "lat": 12.5458, "lng": 76.9125,
            "priority": "MEDIUM",
            "status": "ASSIGNED",
            "dep": "WORKS",
            "emp": "emp_roads2",
            "sla_hrs": 72,
            "created_offset_h": 18,
            "notes": "Asphalt gravel patch allocated for weekend repair."
        },
        # 5. Solid Waste Dumped Near Anganwadi (Resolved with Evidence)
        {
            "ticket_id": "GS-2026-1005",
            "citizen_name": "Meena Kumari",
            "citizen_phone": "9876543214",
            "channel": "WEB_VOICE",
            "category": "WASTE_MANAGEMENT",
            "clean_desc": "Garbage pile accumulated outside Anganwadi Center causing foul odor and stray dog menace.",
            "orig_transcript": "large garbage dump right beside anganwadi children are falling sick",
            "vil": "Belur",
            "ward_num": 2,
            "landmark": "Beside Anganwadi Center No 4",
            "lat": 13.1630, "lng": 75.8650,
            "priority": "HIGH",
            "status": "RESOLVED",
            "dep": "WASTE",
            "emp": "emp_waste1",
            "sla_hrs": 24,
            "created_offset_h": 22,
            "resolution_notes": "Garbage fully cleared using tractor-loader. Disinfectant lime powder sprayed across site.",
            "evidence_url": "/api/v1/attachments/files/waste_cleared_proof.jpg"
        },
        # 6. Public Borewell Motor Burnt (Closed)
        {
            "ticket_id": "GS-2026-1006",
            "citizen_name": "Shivanna K",
            "citizen_phone": "9876543215",
            "channel": "IVR_TELEPHONE",
            "category": "WATER_SUPPLY",
            "clean_desc": "Submersible pump in Ward 3 borewell stopped working due to low voltage burn out.",
            "orig_transcript": "borewell motor gave spark and stopped working in ward 3 no water for 50 houses",
            "vil": "Rampur",
            "ward_num": 3,
            "landmark": "Near Community Borewell No 2",
            "lat": 12.5210, "lng": 76.8950,
            "priority": "CRITICAL",
            "status": "CLOSED",
            "dep": "WATER",
            "emp": "emp_water1",
            "sla_hrs": 12,
            "created_offset_h": 48,
            "resolution_notes": "Rewound 5HP motor installed and commissioned. Water flow restored to all 50 households."
        },
        # 7. Mosquito Breeding in Stagnant Pool (Waiting for Citizen)
        {
            "ticket_id": "GS-2026-1007",
            "citizen_name": "Praveen Rao",
            "citizen_phone": "9876543216",
            "channel": "WEB_VOICE",
            "category": "PUBLIC_HEALTH_SANITATION",
            "clean_desc": "Stagnant rainwater pool next to empty plot with heavy mosquito breeding.",
            "orig_transcript": "water is standing since last rain lots of mosquitoes dengue risk near plot 45",
            "vil": "Shivpur",
            "ward_num": 1,
            "landmark": "Behind Community Hall",
            "lat": 12.5440, "lng": 76.9110,
            "priority": "HIGH",
            "status": "WAITING_FOR_CITIZEN",
            "dep": "SANITATION",
            "emp": "emp_sanitation2",
            "sla_hrs": 24,
            "created_offset_h": 10,
            "notes": "Field worker visited. Requested citizen to specify exact plot boundary."
        },
        # 8. Reopened: Street Light Failure in Harijan Colony (Reopened)
        {
            "ticket_id": "GS-2026-1008",
            "citizen_name": "Manjula B",
            "citizen_phone": "9876543217",
            "channel": "WEB_VOICE",
            "category": "STREET_LIGHTING",
            "clean_desc": "Streetlight was marked repaired yesterday but bulb is flickering and went off again at 8 PM.",
            "orig_transcript": "sir you closed ticket but light is flickering and dead again in colony road",
            "vil": "Shivpur",
            "ward_num": 3,
            "landmark": "Harijan Colony Main Road",
            "lat": 12.5430, "lng": 76.9135,
            "priority": "HIGH",
            "status": "REOPENED",
            "dep": "ELECTRICAL",
            "emp": "emp_electric2",
            "sla_hrs": 24,
            "created_offset_h": 26,
            "is_escalated": True,
            "escalation_reason": "Citizen Reopened: Bulb still dead due to loose wiring connection on pole."
        },
        # 9. Damaged Handpump Handle (Submitted)
        {
            "ticket_id": "GS-2026-1009",
            "citizen_name": "Gopal Krishna",
            "citizen_phone": "9876543218",
            "channel": "WEB_VOICE",
            "category": "PUBLIC_ASSETS",
            "clean_desc": "Public handpump handle is cracked and dislodged, preventing villagers from pumping water.",
            "orig_transcript": "handpump handle is broken at bus stand can not pump water please repair",
            "vil": "Belur",
            "ward_num": 1,
            "landmark": "Near Old Bus Stand",
            "lat": 13.1610, "lng": 75.8630,
            "priority": "MEDIUM",
            "status": "SUBMITTED",
            "dep": "WORKS",
            "emp": "emp_roads1",
            "sla_hrs": 72,
            "created_offset_h": 2,
            "notes": "Ticket submitted via citizen web voice portal."
        },
        # 10. Open Drain Posing Danger to Cattle (Acknowledged)
        {
            "ticket_id": "GS-2026-1010",
            "citizen_name": "Somanna Gowda",
            "citizen_phone": "9876543219",
            "channel": "IVR_TELEPHONE",
            "category": "DRAINAGE_SEWAGE",
            "clean_desc": "Concrete slab over drainage collapsed near agricultural channel, risk of cattle falling in.",
            "orig_transcript": "drain cover broke open near field canal cow got stuck this morning",
            "vil": "Rampur",
            "ward_num": 3,
            "landmark": "Near Field Canal Cross",
            "lat": 12.5220, "lng": 76.8940,
            "priority": "HIGH",
            "status": "ACKNOWLEDGED",
            "dep": "SANITATION",
            "emp": "emp_sanitation1",
            "sla_hrs": 24,
            "created_offset_h": 5,
            "notes": "Acknowledged by Sanitation supervisor. Pre-cast slab ordered."
        }
    ]

    # Additional complaints to surpass 20 seed items
    categories_cycle = ["WATER_SUPPLY", "DRAINAGE_SEWAGE", "ROADS", "STREET_LIGHTING", "WASTE_MANAGEMENT", "PUBLIC_HEALTH_SANITATION", "PUBLIC_ASSETS", "OTHER"]
    villages_cycle = ["Rampur", "Shivpur", "Belur"]
    statuses_cycle = ["IN_PROGRESS", "ASSIGNED", "RESOLVED", "SUBMITTED", "CLOSED", "ACKNOWLEDGED"]

    for idx in range(11, 25):
        cat = categories_cycle[idx % len(categories_cycle)]
        vil_n = villages_cycle[idx % len(villages_cycle)]
        st = statuses_cycle[idx % len(statuses_cycle)]
        dep_code = "SANITATION" if "DRAIN" in cat or "HEALTH" in cat else ("WATER" if "WATER" in cat else ("WORKS" if "ROAD" in cat or "ASSET" in cat else ("ELECTRICAL" if "LIGHT" in cat else "WASTE")))
        emp_key = "emp_sanitation1" if dep_code == "SANITATION" else ("emp_water1" if dep_code == "WATER" else ("emp_roads1" if dep_code == "WORKS" else ("emp_electric1" if dep_code == "ELECTRICAL" else "emp_waste1")))
        
        seed_complaints_data.append({
            "ticket_id": f"GS-2026-{1000 + idx}",
            "citizen_name": f"Citizen {idx} ({vil_n})",
            "citizen_phone": f"9876543{idx:03d}",
            "channel": "WEB_VOICE" if idx % 2 == 0 else "IVR_TELEPHONE",
            "category": cat,
            "clean_desc": f"Civic maintenance requirement reported in {vil_n} regarding {cat.replace('_', ' ').lower()}.",
            "orig_transcript": f"there is an issue with {cat.lower()} in {vil_n} near the cross road please look into it",
            "vil": vil_n,
            "ward_num": (idx % 3) + 1,
            "landmark": f"Near Junction {idx} in {vil_n}",
            "lat": vil_map[vil_n].center_lat + (idx * 0.0005),
            "lng": vil_map[vil_n].center_lng + (idx * 0.0005),
            "priority": "HIGH" if idx % 4 == 0 else "MEDIUM",
            "status": st,
            "dep": dep_code,
            "emp": emp_key if st != "SUBMITTED" else None,
            "sla_hrs": 48,
            "created_offset_h": idx * 3,
            "notes": f"Inspection scheduled by field team."
        })

    for item in seed_complaints_data:
        c_time = now - timedelta(hours=item.get("created_offset_h", 10))
        sla_h = item.get("sla_hrs", 48)
        sla_deadline = c_time + timedelta(hours=sla_h)
        status_val = item["status"]
        resolved_t = (c_time + timedelta(hours=sla_h - 4)) if status_val in ["RESOLVED", "CLOSED"] else None
        closed_t = (c_time + timedelta(hours=sla_h - 2)) if status_val == "CLOSED" else None

        v_obj = vil_map[item["vil"]]
        w_obj = ward_map.get(f"{item['vil']}_{item['ward_num']}")
        d_obj = dep_map[item["dep"]]
        e_obj = emp_dict.get(item["emp"]) if item.get("emp") else None

        c = Complaint(
            ticket_id=item["ticket_id"],
            citizen_name=item["citizen_name"],
            citizen_phone=item["citizen_phone"],
            channel=item.get("channel", "WEB_VOICE"),
            category=item["category"],
            clean_description=item["clean_desc"],
            original_transcript=item["orig_transcript"],
            language="en",
            village_id=v_obj.id,
            ward_id=w_obj.id if w_obj else None,
            landmark=item.get("landmark"),
            latitude=item.get("lat"),
            longitude=item.get("lng"),
            priority=item["priority"],
            status=status_val,
            assigned_department_id=d_obj.id,
            assigned_employee_id=e_obj.id if e_obj else None,
            sla_hours=sla_h,
            sla_deadline=sla_deadline,
            is_escalated=item.get("is_escalated", False),
            escalation_reason=item.get("escalation_reason"),
            resolution_notes=item.get("resolution_notes"),
            resolved_at=resolved_t,
            closed_at=closed_t,
            created_at=c_time,
            updated_at=now
        )
        db.add(c)
        await db.flush()

        # Audit events
        db.add(ComplaintEvent(
            complaint_id=c.id,
            actor_role="CITIZEN",
            actor_name=item["citizen_name"],
            event_type="CREATED",
            new_status="SUBMITTED",
            notes="Complaint submitted via " + c.channel,
            created_at=c_time
        ))

        if status_val != "SUBMITTED":
            db.add(ComplaintEvent(
                complaint_id=c.id,
                actor_role="SYSTEM",
                actor_name="Automated Routing Engine",
                event_type="ASSIGNED",
                old_status="SUBMITTED",
                new_status="ASSIGNED",
                notes=f"Routed to {d_obj.name}" + (f", assigned to {e_obj.user.full_name}" if e_obj else ""),
                created_at=c_time + timedelta(minutes=5)
            ))

        if status_val in ["IN_PROGRESS", "WAITING_FOR_CITIZEN", "RESOLVED", "CLOSED", "REOPENED"]:
            db.add(ComplaintEvent(
                complaint_id=c.id,
                actor_role="EMPLOYEE",
                actor_name=e_obj.user.full_name if e_obj else "Field Officer",
                event_type="STATUS_CHANGE",
                old_status="ASSIGNED",
                new_status="IN_PROGRESS",
                notes=item.get("notes", "Work initiated on-site"),
                created_at=c_time + timedelta(hours=2)
            ))

        if status_val in ["RESOLVED", "CLOSED"]:
            db.add(ComplaintEvent(
                complaint_id=c.id,
                actor_role="EMPLOYEE",
                actor_name=e_obj.user.full_name if e_obj else "Field Officer",
                event_type="RESOLUTION_SUBMITTED",
                old_status="IN_PROGRESS",
                new_status="RESOLVED",
                notes=item.get("resolution_notes", "Issue resolved on-site"),
                created_at=resolved_t or (c_time + timedelta(hours=6))
            ))

        if status_val == "CLOSED":
            db.add(ComplaintEvent(
                complaint_id=c.id,
                actor_role="SUPERVISOR",
                actor_name="Ananya Sharma (Supervisor)",
                event_type="STATUS_CHANGE",
                old_status="RESOLVED",
                new_status="CLOSED",
                notes="Citizen telephonic feedback satisfied. Ticket closed.",
                created_at=closed_t or (c_time + timedelta(hours=8))
            ))

        if status_val == "REOPENED":
            db.add(ComplaintEvent(
                complaint_id=c.id,
                actor_role="CITIZEN",
                actor_name=item["citizen_name"],
                event_type="REOPENED",
                old_status="CLOSED",
                new_status="REOPENED",
                notes=item.get("escalation_reason", "Problem recurred."),
                created_at=c_time + timedelta(hours=24)
            ))

    await db.commit()
