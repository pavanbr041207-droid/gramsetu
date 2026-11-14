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
