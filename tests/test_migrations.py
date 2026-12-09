"""Migration safety: an original-schema database with real data upgrades without losing anything."""
import os
import sqlite3
import subprocess
import sys
import tempfile

API = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "apps", "api"))


def run(env_db, *args):
    env = {**os.environ, "DATABASE_URL": f"sqlite+aiosqlite:///{env_db}", "SECRET_KEY": "x" * 40, "ENV": "development"}
    return subprocess.run([sys.executable, "-m", "alembic", *args], cwd=API, env=env, capture_output=True, text=True)


def test_upgrade_preserves_existing_data_and_adds_new_objects():
    db = os.path.join(tempfile.mkdtemp(), "m.db")
    assert run(db, "upgrade", "0001").returncode == 0
    con = sqlite3.connect(db)
    cols = [r[1] for r in con.execute("PRAGMA table_info(villages)")]
    assert "gram_panchayat_id" not in cols
    con.execute(f"INSERT INTO villages ({','.join(['id','name','code'])}) VALUES ('v1','OldVillage','OLD')")
    con.commit(); con.close()
    r = run(db, "upgrade", "head")
    assert r.returncode == 0, r.stderr
    con = sqlite3.connect(db)
    assert con.execute("SELECT name FROM villages WHERE id='v1'").fetchone()[0] == "OldVillage"       # data preserved
    assert "gram_panchayat_id" in [r[1] for r in con.execute("PRAGMA table_info(villages)")]
    tables = {r[0] for r in con.execute("SELECT name FROM sqlite_master WHERE type='table'")}
    assert {"audio_recordings", "gram_panchayats", "complaint_categories", "assignment_history", "sla_escalations"} <= tables
    assert con.execute("SELECT is_active FROM villages WHERE id='v1'").fetchone()[0] == 1             # server default applied
    con.close()


def test_migrations_match_models_no_drift():
    db = os.path.join(tempfile.mkdtemp(), "d.db")
    assert run(db, "upgrade", "head").returncode == 0
    r = run(db, "check")
    assert r.returncode == 0, r.stdout + r.stderr


def test_downgrade_roundtrip():
    db = os.path.join(tempfile.mkdtemp(), "r.db")
    assert run(db, "upgrade", "head").returncode == 0
    assert run(db, "downgrade", "0001").returncode == 0
    assert run(db, "upgrade", "head").returncode == 0


def test_0003_preserves_data_makes_phone_and_village_optional_and_adds_department_fields():
    db = os.path.join(tempfile.mkdtemp(), "m3.db")
    assert run(db, "upgrade", "0002").returncode == 0
    con = sqlite3.connect(db)
    con.execute("INSERT INTO departments (id,name,code) VALUES ('d1','Water','W')")
    con.execute("INSERT INTO villages (id,name,code) VALUES ('v1','Belur','BEL')")
    con.commit(); con.close()
    r = run(db, "upgrade", "head")
    assert r.returncode == 0, r.stderr
    con = sqlite3.connect(db)
    assert con.execute("SELECT name FROM departments WHERE id='d1'").fetchone()[0] == "Water"       # data kept
    dep_cols = [c[1] for c in con.execute("PRAGMA table_info(departments)")]
    assert {"name_kn", "name_hi", "responsibilities"} <= set(dep_cols)
    notnull = {c[1]: c[3] for c in con.execute("PRAGMA table_info(complaints)")}
    assert notnull["citizen_phone"] == 0 and notnull["village_id"] == 0                           # now optional
    assert con.execute("SELECT count(*) FROM blocked_words").fetchone()[0] == 0                   # table exists (starter list is seeded by the app)
    con.close()


def test_0004_adds_clip_order_and_speech_flags_and_keeps_existing_recordings():
    db = os.path.join(tempfile.mkdtemp(), "m4.db")
    assert run(db, "upgrade", "0003").returncode == 0
    con = sqlite3.connect(db)
    con.execute("INSERT INTO audio_recordings (id,storage_key,mime_type,size_bytes,sha256,consent_given,transcription_attempts) VALUES ('a1','2026/11/x.webm','audio/webm',10,'abc',1,0)")
    con.commit(); con.close()
    r = run(db, "upgrade", "head")
    assert r.returncode == 0, r.stderr
    con = sqlite3.connect(db)
    cols = {c[1]: c[3] for c in con.execute("PRAGMA table_info(audio_recordings)")}
    assert {"sequence", "speech_detected", "voiced_ms"} <= set(cols) and cols["sequence"] == 0           # nullable: old rows stay valid
    assert con.execute("SELECT storage_key, sequence FROM audio_recordings WHERE id='a1'").fetchone() == ("2026/11/x.webm", None)
    con.close()


def test_0005_adds_clip_purpose_and_keeps_existing_recordings():
    db = os.path.join(tempfile.mkdtemp(), "m5.db")
    assert run(db, "upgrade", "0004").returncode == 0
    con = sqlite3.connect(db)
    con.execute("INSERT INTO audio_recordings (id,storage_key,mime_type,size_bytes,sha256,consent_given,transcription_attempts,sequence) VALUES ('a1','2026/11/x.webm','audio/webm',10,'abc',1,0,1)")
    con.commit(); con.close()
    assert run(db, "upgrade", "head").returncode == 0
    con = sqlite3.connect(db)
    assert "purpose" in [c[1] for c in con.execute("PRAGMA table_info(audio_recordings)")]
    assert con.execute("SELECT storage_key, sequence, purpose FROM audio_recordings WHERE id='a1'").fetchone() == ("2026/11/x.webm", 1, None)
    con.close()
