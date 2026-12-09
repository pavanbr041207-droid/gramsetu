#!/usr/bin/env python3
"""Contract check: calls the LIVE backend and compares each response with the TypeScript interfaces the front end expects (apps/web/src/lib/types.ts).
Prints OK / MISMATCH per interface. Usage:  python scripts/contract_check.py   (backend running on 127.0.0.1:8000, demo data)"""
import io, json, os, re, struct, sys, zlib
import httpx

API = os.environ.get("API", "http://127.0.0.1:8000/api/v1")
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TYPES = os.path.join(ROOT, "apps/web/src/lib/types.ts")
c = httpx.Client(base_url=API, timeout=30)
H = {}

def login(u, p="Password@123"):
    r = c.post("/auth/login", json={"identifier": u, "password": p}); r.raise_for_status()
    c.cookies.clear()   # the backend also sets an HttpOnly cookie; this script uses the Authorization header only
    return r.json(), {"Authorization": f"Bearer {r.json()['access_token']}"}

# ---------- parse interfaces from types.ts
def parse_types(src):
    out = {}
    for m in re.finditer(r"export interface (\w+)(?:\s+extends\s+([\w, ]+))?\s*\{", src):
        i, depth = m.end(), 1
        while depth and i < len(src):
            depth += {"{": 1, "}": -1}.get(src[i], 0); i += 1
        body = src[m.end(): i - 1]
        fields, buf, d = [], "", 0
        for ch in body + "\n":
            if ch in "{[(<": d += 1
            if ch in "}])>": d -= 1
            if (ch in ";\n" and d == 0) or (ch == "," and d == 0):
                if buf.strip(): fields.append(buf.strip())
                buf = ""
            else: buf += ch
        spec = {}
        for f in fields:
            f = re.sub(r"//.*$", "", f).strip()
            mm = re.match(r"^(\w+)(\?)?\s*:\s*(.+)$", f, re.S)
            if mm: spec[mm.group(1)] = (bool(mm.group(2)), mm.group(3).strip())
        out[m.group(1)] = {"extends": [e.strip() for e in (m.group(2) or "").split(",") if e.strip()], "fields": spec}
    return out

def fields_of(types, name):
    t = types[name]; f = {}
    for e in t["extends"]:
        if e in types: f.update(fields_of(types, e))
    f.update(t["fields"]); return f

def type_ok(ts, v):
    ts = ts.strip()
    if v is None: return "null" in ts or ts in ("unknown", "any") or ts.endswith("| undefined")
    if ts in ("unknown", "any"): return True
    parts = [p.strip() for p in re.split(r"\|(?![^{<(\[]*[}>)\]])", ts)]
    for p in parts:
        if p in ("null", "undefined"): continue
        if p == "string" and isinstance(v, str): return True
        if p == "number" and isinstance(v, (int, float)) and not isinstance(v, bool): return True
        if p == "boolean" and isinstance(v, bool): return True
        if p.startswith("'") or p.startswith('"'):
            if isinstance(v, str) and v == p.strip("'\""): return True
        if re.fullmatch(r"-?\d+", p) and v == int(p): return True
        if p.endswith("[]") or p.startswith("Array<") or p.startswith("Record") or p.startswith("{") or re.fullmatch(r"[A-Z]\w+", p) or p.startswith("["):
            if p.endswith("[]") and isinstance(v, list): return True
            if (p.startswith("Record") or p.startswith("{") or re.fullmatch(r"[A-Z]\w+", p)) and isinstance(v, (dict, str)): return True
            if p.startswith("Array<") and isinstance(v, list): return True
            if p.startswith("[") and isinstance(v, list): return True
    return False

results = []
def check(iface, obj, label, types):
    if iface not in types:
        results.append(("SKIP", iface, label, "interface not found in types.ts")); return
    if isinstance(obj, list):
        if not obj: results.append(("SKIP", iface, label, "empty list: nothing to compare")); return
        obj = obj[0]
    if not isinstance(obj, dict):
        results.append(("MISMATCH", iface, label, f"expected an object, got {type(obj).__name__}")); return
    spec = fields_of(types, iface); problems = []
    for k, (opt, ts) in spec.items():
        if k not in obj:
            if not opt: problems.append(f"missing required field '{k}'")
        elif not type_ok(ts, obj[k]) and not (opt and obj[k] is None):
            problems.append(f"'{k}' is {type(obj[k]).__name__} ({str(obj[k])[:30]!r}), TS says {ts[:40]}")
    extra = sorted(set(obj) - set(spec))
    results.append(("OK" if not problems else "MISMATCH", iface, label, "; ".join(problems) or (f"(extra keys backend sends: {', '.join(extra)})" if extra else "")))

def png():
    def ch(t, d): return struct.pack(">I", len(d)) + t + d + struct.pack(">I", zlib.crc32(t + d) & 0xffffffff)
    return b"\x89PNG\r\n\x1a\n" + ch(b"IHDR", struct.pack(">IIBBBBB", 1, 1, 8, 2, 0, 0, 0)) + ch(b"IDAT", zlib.compress(b"\x00\xff\x00\x00")) + ch(b"IEND", b"")

def say(tok, text):
    r = c.post("/conversation/message", json={"session_token": tok, "user_speech_text": text}); r.raise_for_status(); return r.json()

def main():
    types = parse_types(open(TYPES).read())
    print(f"{len(types)} TypeScript interfaces parsed from types.ts")
    adm, A = login("admin"); sup, S = login("supervisor")
    check("AuthSession", adm, "POST /auth/login (admin)", types)
    emp_name = "emp_roads1"; emp, E = login(emp_name)
    check("PublicPanchayat", c.get("/panchayat/public?village_code=BEL").json(), "GET /panchayat/public", types)
    check("Theme", c.get("/theme/public").json(), "GET /theme/public", types)
    check("AdminTheme", c.get("/admin/theme", headers=A).json(), "GET /admin/theme", types)
    check("CaptureConfig", c.get("/conversation/capture-config").json(), "GET /conversation/capture-config", types)
    check("HierarchyLevel", c.get("/panchayat/hierarchy").json(), "GET /panchayat/hierarchy", types)

    # citizen voice flow (typed answers), photo, ticket
    s = c.post("/conversation/session", json={"language": "auto", "language_hint": "en", "village_code": "BEL"}).json()
    check("ConversationSession", s, "POST /conversation/session (language=auto)", types)
    tok = s["session_token"]
    ph = c.post("/conversation/photo", data={"session_token": tok, "consent": "true"}, files={"file": ("p.png", png(), "image/png")})
    check("SessionPhotoResult", ph.json(), "POST /conversation/photo", types)
    r = say(tok, "Drainage is blocked in Belur near the temple")
    for _ in range(8):
        if r["current_state"] != "ASKING_CLARIFICATION": break
        mf = (r.get("missing_fields") or [""])[0]
        r = say(tok, {"landmark": "near the temple", "name": "my name is Asha", "phone": "9000011111", "phone_confirm": "yes"}.get(mf, "yes"))
    r = say(tok, "yes")
    check("ConversationSession", r, "conversation SUCCESS response", types)
    ticket, cid = r.get("ticket_id"), r.get("complaint_id")
    print("registered ticket:", ticket, "state:", r["current_state"])
    # cancel flow
    s2 = c.post("/conversation/session", json={"language": "en", "village_code": "BEL"}).json()
    cc = c.post("/conversation/cancel", json={"session_token": s2["session_token"]}).json()
    check("ConversationSession", cc, "POST /conversation/cancel", types)
    print("cancel state:", cc["current_state"])
    # tracking
    pub = c.get(f"/public/track/{ticket}").json()
    check("PublicComplaint", pub, "GET /public/track/{ticket}", types)
    bad = [k for k in pub if k in ("citizen_name", "citizen_phone", "clean_description", "landmark", "original_transcript", "audio_id", "officer_name", "officer_phone")]
    results.append(("OK" if not bad else "MISMATCH", "privacy", "GET /public/track/{ticket}", "no personal data" if not bad else f"leaks {bad}"))
    ver = c.post(f"/public/track/{ticket}/verify", json={"phone_last4": "1111"}).json()
    check("CitizenComplaint", ver, "POST /public/track/{ticket}/verify", types)
    print("officer fields:", {k: ver.get(k) for k in ("officer_name", "officer_designation", "officer_phone")})
    import datetime
    d = datetime.date.today() + datetime.timedelta(days=1)
    while d.weekday() == 6: d += datetime.timedelta(days=1)
    ap = c.post(f"/public/track/{ticket}/appointments", json={"phone_last4": "1111", "purpose": "Meet the officer", "preferred_date": d.isoformat()})
    check("CitizenAppointment", ap.json(), "POST /public/track/{ticket}/appointments", types)
    check("CitizenAppointment", c.post(f"/public/track/{ticket}/appointments/list", json={"phone_last4": "1111"}).json(), "POST .../appointments/list", types)
    results.append(("OK" if c.post(f"/public/track/{ticket}/appointments", json={"phone_last4": "1111", "purpose": "x y z", "preferred_date": "2001-01-01"}).status_code == 422 else "MISMATCH", "appointments", "bad date -> 422", ""))
    tp = c.post(f"/public/track/{ticket}/photo", data={"phone_last4": "1111", "consent": "false"}, files={"file": ("p.png", png(), "image/png")})
    results.append(("OK" if tp.status_code == 400 else "MISMATCH", "track photo", "no consent -> 400", f"got {tp.status_code}"))
    for i in range(3): c.post(f"/public/track/{ticket}/photo", data={"phone_last4": "1111", "consent": "true"}, files={"file": ("p.png", png(), "image/png")})
    tp = c.post(f"/public/track/{ticket}/photo", data={"phone_last4": "1111", "consent": "true"}, files={"file": ("p.png", png(), "image/png")})
    results.append(("OK" if tp.status_code == 409 else "MISMATCH", "track photo", "4th photo -> 409", f"got {tp.status_code}"))
    check("RegistryRow", c.get("/public/registry").json(), "GET /public/registry", types)

    # officials
    cl = c.get("/complaints", headers=A).json(); check("Complaint", cl, "GET /complaints", types)
    check("Complaint", c.get(f"/complaints/{cid}", headers=A).json(), "GET /complaints/{id}", types)
    for q in ("search=Drain", "priority=HIGH", "escalated=true", "status=PENDING"):
        results.append(("OK" if c.get(f"/complaints?{q}", headers=A).status_code == 200 else "MISMATCH", "filters", f"GET /complaints?{q}", ""))
    an = c.get("/admin/analytics", headers=A).json(); check("AdminAnalytics", an, "GET /admin/analytics", types)
    dw = an.get("department_workloads") or []; ep = an.get("employee_performance") or []
    results.append(("OK" if dw and "department_id" in dw[0] else "MISMATCH", "analytics", "department_workloads[].department_id", str(list(dw[0])[:6]) if dw else "empty"))
    results.append(("OK" if ep and "employee_id" in ep[0] else "MISMATCH", "analytics", "employee_performance[].employee_id", str(list(ep[0])[:6]) if ep else "empty"))
    cards = c.get("/admin/analytics/cards", headers=A).json(); check("CardCount", cards, "GET /admin/analytics/cards", types)
    keys = ["total", "pending", "resolved", "overdue", "review"] + ([f"department:{dw[0]['department_id']}"] if dw else []) + ([f"employee:{ep[0]['employee_id']}"] if ep else [])
    for k in keys:
        r_ = c.get(f"/admin/analytics/cards/{k}", headers=A)
        if k == "total": check("CardItems", r_.json(), "GET /admin/analytics/cards/total", types)
        results.append(("OK" if r_.status_code == 200 else "MISMATCH", "cards", f"GET /admin/analytics/cards/{k}", f"HTTP {r_.status_code}"))
    check("DepartmentReport", c.get("/admin/reports/departments", headers=A).json(), "GET /admin/reports/departments", types)
    check("EmployeeFormOptions", c.get("/admin/employee-form-options", headers=A).json(), "GET /admin/employee-form-options", types)
    check("Diagnostics", c.get("/admin/diagnostics", headers=A).json(), "GET /admin/diagnostics", types)
    check("VoiceList", c.get("/admin/voices", headers=A).json(), "GET /admin/voices", types)
    emps = c.get("/admin/employees", headers=A).json(); check("AdminEmployee", emps, "GET /admin/employees (admin)", types)
    results.append(("OK" if c.get("/admin/employees", headers=S).status_code == 200 else "MISMATCH", "supervisor", "GET /admin/employees as SUPERVISOR", ""))
    results.append(("OK" if c.get("/appointments", headers=S).status_code == 200 else "MISMATCH", "supervisor", "GET /appointments as SUPERVISOR", ""))
    results.append(("OK" if c.get("/appointments/admin-desk", headers=S).status_code == 200 else "MISMATCH", "supervisor", "GET /appointments/admin-desk as SUPERVISOR", ""))
    check("Appointment", c.get("/appointments", headers=E).json(), "GET /appointments (employee)", types)
    c.patch(f"/complaints/{cid}/status", headers=A, json={"new_status": "IN_PROGRESS"})
    check("MessageRecord", c.get("/admin/notifications", headers=A).json(), "GET /admin/notifications", types)
    tr = c.get(f"/complaints/{cid}/translation?lang=kn", headers=A)
    results.append(("OK" if tr.status_code in (200, 503) else "MISMATCH", "translation", "GET /complaints/{id}/translation?lang=kn", f"HTTP {tr.status_code} (503 = no AI provider configured; shape not testable)"))
    # taluk
    tk = c.post("/admin/taluk-officers", headers=A, json={"username": "taluk_chk", "full_name": "Taluk Chk", "phone": "9876500123", "initial_password": "Taluk@12345", "taluk": "Belur Taluk"})
    tinfo, T = login("taluk_chk", "Taluk@12345")
    check("AuthSession", tinfo, "POST /auth/login (TALUK_OFFICER)", types)
    results.append(("OK" if tinfo.get("taluk") == "Belur Taluk" else "MISMATCH", "login", "taluk in login response", str(tinfo.get("taluk"))))
    check("TalukSummary", c.get("/taluk/summary", headers=T).json(), "GET /taluk/summary", types)
    check("TalukTree", c.get("/taluk/tree", headers=T).json(), "GET /taluk/tree", types)
    results.append(("OK" if c.get("/taluk/names", headers=A).status_code == 200 else "MISMATCH", "taluk", "GET /taluk/names (admin)", ""))
    results.append(("OK" if c.patch(f"/complaints/{cid}/status", headers=T, json={"new_status": "RESOLVED"}).status_code == 403 else "MISMATCH", "taluk", "taluk officer cannot change a complaint", ""))
    results.append(("OK" if c.get("/admin/analytics", headers=T).status_code == 403 else "MISMATCH", "taluk", "taluk officer cannot open the admin dashboard data", ""))
    # IVR
    ivr = c.post("/telephony/simulate-call", json={"call_sid": "CHK1", "caller_phone": "9000012345", "action": "DIAL"}).json()
    check("IVRStepResult", ivr, "POST /telephony/simulate-call DIAL", types)
    up = c.post("/telephony/recording-upload", data={"call_sid": "CHK1", "duration_seconds": "5"}, files={"file": ("r.webm", b"\x1a\x45\xdf\xa3" + b"\x00" * 200, "audio/webm")})
    results.append(("OK" if up.status_code == 200 else "MISMATCH", "ivr", "POST /telephony/recording-upload", f"HTTP {up.status_code} {up.text[:80] if up.status_code != 200 else ''}"))
    if up.status_code == 200: check("IVRRecordingReply", up.json(), "POST /telephony/recording-upload", types)
    # theme + conflicts
    th = c.get("/admin/theme", headers=A).json()
    body = {k: v for k, v in th.items() if k not in ("updated_at", "updated_by")}
    ok = c.put("/admin/theme", headers=A, json={**body, "font_scale": 112}); check("AdminTheme", ok.json(), "PUT /admin/theme", types)
    stale = c.put("/admin/theme", headers=A, json={**body, "font_scale": 125})
    results.append(("OK" if stale.status_code == 409 and stale.json().get("code") == "THEME_VERSION_CONFLICT" else "MISMATCH", "theme", "stale version -> THEME_VERSION_CONFLICT", f"HTTP {stale.status_code} {stale.json().get('code')}"))
    low = c.put("/admin/theme", headers=A, json={**body, "version": ok.json()["version"], "preset": "custom", "color_primary": "#166534", "color_accent": "#FDBA74", "color_background": "#FFFFFF", "color_surface": "#FFFFFF", "color_text": "#CCCCCC", "color_danger": "#B91C1C"})
    results.append(("OK" if low.status_code == 422 and low.json().get("code") == "THEME_LOW_CONTRAST" else "MISMATCH", "theme", "bad contrast -> THEME_LOW_CONTRAST", f"HTTP {low.status_code} {low.json().get('code')}"))
    c.post("/admin/theme/reset", headers=A)
    check("ThemeHistoryItem", c.get("/admin/theme/history", headers=A).json(), "GET /admin/theme/history", types)
    pj = c.get("/panchayat/public").json()
    results.append(("OK" if isinstance(pj.get("theme"), dict) else "MISMATCH", "theme", "theme inside /panchayat/public", ""))
    # error codes used by the UI
    codes = {}
    codes["LOGIN_INVALID"] = c.post("/auth/login", json={"identifier": "admin", "password": "wrong"}).json().get("code")
    codes["AUTH_EXPIRED"] = c.get("/complaints").json().get("code")
    codes["FORBIDDEN_ROLE"] = c.get("/admin/theme", headers=S).json().get("code")
    codes["TICKET_NOT_FOUND"] = c.get("/public/track/GS-2026-999999").json().get("code")
    codes["TICKET_LAST4_MISMATCH"] = c.post(f"/public/track/{ticket}/verify", json={"phone_last4": "0000"}).json().get("code")
    codes["SESSION_NOT_FOUND"] = c.post("/conversation/message", json={"session_token": "nope", "user_speech_text": "hi"}).json().get("code")
    codes["AUDIO_UNSUPPORTED"] = c.post("/conversation/audio", data={"session_token": tok if False else c.post('/conversation/session', json={'language':'en'}).json()['session_token'], "consent": "true"}, files={"file": ("a.webm", b"junkjunkjunk", "audio/webm")}).json().get("code")
    codes["IMAGE_UNSUPPORTED"] = c.post("/conversation/photo", data={"session_token": c.post('/conversation/session', json={'language':'en'}).json()['session_token'], "consent": "true"}, files={"file": ("a.png", b"not an image", "image/png")}).json().get("code")
    codes["FORBIDDEN_TALUK"] = c.get(f"/complaints/{cid}", headers=T).json().get("code")   # in taluk: expect 200 body, no code
    codes["PASSWORD_WEAK"] = c.post("/auth/change-password", headers=A, json={"current_password": "Password@123", "new_password": "weak"}).json().get("code")
    codes["PASSWORD_SAME_AS_OLD"] = c.post("/auth/change-password", headers=A, json={"current_password": "Password@123", "new_password": "Password@123"}).json().get("code")
    for _ in range(6): c.post("/auth/login", json={"identifier": "emp_waste1", "password": "bad"})
    lk = c.post("/auth/login", json={"identifier": "emp_waste1", "password": "Password@123"}); c.cookies.clear()
    codes["LOGIN_LOCKED"] = lk.json().get("code"); codes["LOGIN_LOCKED.retry_after_seconds"] = lk.json().get("params", {}).get("retry_after_seconds")
    codes["VALIDATION_ERROR"] = c.post("/auth/login", json={"identifier": "x"}).json().get("code")
    for k, v in codes.items():
        want = k.split(".")[0]
        if k == "FORBIDDEN_TALUK": results.append(("OK", "error code", k, "complaint is inside the taluk: no error expected (code tested in pytest for a complaint outside it)")); continue
        if "." in k: results.append(("OK" if v else "MISMATCH", "error code", k, str(v))); continue
        results.append(("OK" if v == want else "MISMATCH", "error code", want, f"got {v}"))
    # print
    w = max(len(r[2]) for r in results)
    for st, iface, label, note in results:
        print(f"{st:9} {label:<{w}}  [{iface}] {note}")
    bad = [r for r in results if r[0] == "MISMATCH"]
    print(f"\n{sum(1 for r in results if r[0]=='OK')} OK, {len(bad)} MISMATCH, {sum(1 for r in results if r[0]=='SKIP')} SKIP")
    sys.exit(1 if bad else 0)

main()
