from conftest import login


async def test_public_homepage_shows_configured_identity_not_invented(client):
    r = await client.get("/api/v1/panchayat/public")
    assert r.status_code == 200
    d = r.json()
    assert d["configured"] and d["name"] == "Demo Gram Panchayat"
    assert d["leader_name"] is None and d["has_leader_photo"] is False   # nothing invented
    assert set(d["languages"]) == {"kn", "hi", "en"}
    assert {v["name"] for v in d["villages"]} >= {"Rampur", "Shivpur", "Belur"}
    assert "OTHER" in {c["code"] for c in d["categories"]}


async def test_admin_configures_leader_and_photo_served_publicly(client):
    h = await login(client, "admin")
    gp = (await client.get("/api/v1/panchayat/public")).json()
    r = await client.put(f"/api/v1/admin/panchayats/{gp['id']}", headers=h,
                         json={"leader_name": "Test Leader", "leader_designation": "Adhyaksha"})
    assert r.status_code == 200
    png = b"\x89PNG\r\n\x1a\n" + b"0" * 64
    r = await client.post(f"/api/v1/admin/panchayats/{gp['id']}/leader-photo", headers=h, files={"file": ("p.png", png, "image/png")})
    assert r.status_code == 200
    d = (await client.get("/api/v1/panchayat/public")).json()
    assert d["leader_name"] == "Test Leader" and d["has_leader_photo"] is True
    assert (await client.get(f"/api/v1/panchayat/{gp['id']}/leader-photo")).status_code == 200


async def test_leader_photo_rejects_non_image(client):
    h = await login(client, "admin")
    gp = (await client.get("/api/v1/panchayat/public")).json()
    r = await client.post(f"/api/v1/admin/panchayats/{gp['id']}/leader-photo", headers=h, files={"file": ("p.png", b"<script>", "image/png")})
    assert r.status_code == 415


async def test_leader_config_requires_admin(client):
    h = await login(client, "emp_water1")
    gp = (await client.get("/api/v1/panchayat/public")).json()
    assert (await client.put(f"/api/v1/admin/panchayats/{gp['id']}", headers=h, json={"leader_name": "X"})).status_code == 403
    assert (await client.put(f"/api/v1/admin/panchayats/{gp['id']}", json={"leader_name": "X"})).status_code == 401


async def test_village_specific_homepage(client):
    d = (await client.get("/api/v1/panchayat/public", params={"village_code": "BEL"})).json()
    assert d["selected_village"]["name"] == "Belur" and d["selected_village"]["name_kn"] == "ಬೇಲೂರು"


async def test_categories_and_villages_are_configurable(client):
    h = await login(client, "admin")
    r = await client.post("/api/v1/admin/categories", headers=h, json={"code": "FERRY", "name_en": "Ferry service"})
    assert r.status_code == 200
    assert "FERRY" in {c["code"] for c in (await client.get("/api/v1/panchayat/public")).json()["categories"]}
    r = await client.post("/api/v1/admin/villages", headers=h, json={"name": "Newpur", "code": "NEW"})
    assert r.status_code == 200
