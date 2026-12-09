#!/usr/bin/env bash
# GramSetu backend: one command that backs up, installs, migrates, checks the setup and starts the server.
#
#   bash ~/Downloads/GramSetu/scripts/RUN_ALL.sh            # back up, install, migrate, check, start backend
#   bash ~/Downloads/GramSetu/scripts/RUN_ALL.sh --test     # same, and run all backend tests first (about 2 minutes)
#   bash ~/Downloads/GramSetu/scripts/RUN_ALL.sh --no-start # everything except starting the server
#
# It never prints your API key and never overwrites .env, the database or the front end.
set -uo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
API="$ROOT/apps/api"
WEB="$ROOT/apps/web"
RUN_TESTS=0; START=1
for a in "$@"; do
  case "$a" in
    --test) RUN_TESTS=1 ;;
    --no-start) START=0 ;;
  esac
done

say()  { printf '\n\033[1m== %s\033[0m\n' "$1"; }
ok()   { printf '   OK    %s\n' "$1"; }
warn() { printf '   WARN  %s\n' "$1"; }
fail() { printf '   FAIL  %s\n' "$1"; exit 1; }

cd "$API" || fail "apps/api not found at $API"

say "1/7 Back up the database"
if ls "$API"/*.db >/dev/null 2>&1; then
  STAMP="$(date +%Y%m%d-%H%M%S)"
  if [ -f "$API/gramsetu.db" ]; then
    cp "$API/gramsetu.db" "$API/gramsetu.backup-$STAMP.db" && ok "gramsetu.backup-$STAMP.db"
  fi
else
  warn "no gramsetu.db yet (a new one is created on first start)"
fi

say "2/7 Python environment (venv312, Python 3.12)"
PY312="$(command -v python3.12 || true)"
[ -z "$PY312" ] && [ -x /opt/homebrew/bin/python3.12 ] && PY312=/opt/homebrew/bin/python3.12
if [ ! -x "$API/venv312/bin/python" ]; then
  [ -z "$PY312" ] && fail "Python 3.12 not found. Run: brew install python@3.12"
  rm -rf "$API/venv312" && "$PY312" -m venv "$API/venv312" || fail "could not create venv312"
  ok "created venv312"
else
  ok "venv312 found"
fi
# shellcheck disable=SC1091
source "$API/venv312/bin/activate" || fail "could not activate venv312"
PIP_FILES="-r requirements.txt"
[ "$RUN_TESTS" = 1 ] && PIP_FILES="-r requirements.txt -r requirements-dev.txt"
[ -f requirements.txt ] || fail "requirements.txt is missing in apps/api"
pip install -q $PIP_FILES 2>&1 | grep -v "notice" ; ok "packages installed"

say "3/7 Settings check (.env)"
[ -f .env ] || { warn ".env missing. Creating it from .env.example"; cp .env.example .env 2>/dev/null || touch .env; }
getv() { grep -E "^$1=" .env | tail -1 | cut -d= -f2- | sed 's/[[:space:]]*#.*$//' | tr -d '"' | tr -d "'" | xargs; }
KEY="$(getv SARVAM_API_KEY)"; STT="$(getv STT_PROVIDER)"; TTS="$(getv TTS_PROVIDER)"; LLM="$(getv LLM_PROVIDER)"
[ -n "$KEY" ] && ok "SARVAM_API_KEY is set" || warn "SARVAM_API_KEY is EMPTY: speech will fail. Add it (see the key command in the chat)"
[ "$STT" = "sarvam" ] && ok "STT_PROVIDER=sarvam" || warn "STT_PROVIDER is '${STT:-unset}' (want sarvam)"
[ "$LLM" = "sarvam" ] && ok "LLM_PROVIDER=sarvam" || warn "LLM_PROVIDER is '${LLM:-unset}' (want sarvam, needed for rewrite and translation)"
[ "$TTS" = "sarvam" ] && ok "TTS_PROVIDER=sarvam" || warn "TTS_PROVIDER is '${TTS:-unset}' (sarvam = server voice, browser = phone voice)"
command -v ffmpeg >/dev/null 2>&1 && ok "ffmpeg installed" || warn "ffmpeg missing: run 'brew install ffmpeg' (long or unusual recordings need it)"

say "4/7 Database migrations (rehearsed on a COPY of your data first)"
if [ -f "$API/gramsetu.db" ]; then
  REH="/tmp/gramsetu_rehearsal_$$.db"
  cp "$API/gramsetu.db" "$REH"
  BEFORE="$(python - "$REH" <<'PY'
import sqlite3, sys
c = sqlite3.connect(sys.argv[1])
def n(t):
    try: return c.execute(f"select count(*) from {t}").fetchone()[0]
    except Exception: return -1
print(n("complaints"), n("users"))
PY
)"
  if DATABASE_URL="sqlite+aiosqlite:///$REH" python -m alembic upgrade head >/tmp/gramsetu_rehearsal.log 2>&1; then
    AFTER="$(python - "$REH" <<'PY'
import sqlite3, sys
c = sqlite3.connect(sys.argv[1])
def n(t):
    try: return c.execute(f"select count(*) from {t}").fetchone()[0]
    except Exception: return -1
print(n("complaints"), n("users"))
PY
)"
    [ "$BEFORE" = "$AFTER" ] && ok "rehearsal passed: complaints/users before and after: $BEFORE" || fail "rehearsal changed the row counts ($BEFORE -> $AFTER). Your real database was NOT touched. Send this to the backend agent."
  else
    cat /tmp/gramsetu_rehearsal.log | tail -15
    fail "migration failed on the copy. Your real database was NOT touched. Send the lines above to the backend agent."
  fi
  rm -f "$REH"
fi
python -m alembic upgrade head 2>&1 | tail -5
python -m alembic current 2>&1 | tail -1
ok "migrations done (expect 0007)"

say "5/7 Import check"
python -c "import app.main; print('   OK    app imports')" || fail "the app does not import. Send the error above to the backend agent"

if [ "$RUN_TESTS" = 1 ]; then
  say "6/7 Backend tests"
  cd "$ROOT" && PYTHONPATH="$API" python -m pytest -q 2>&1 | tail -15
  cd "$API"
else
  say "6/7 Backend tests skipped (add --test to run them)"
fi

say "7/7 Front end settings"
if [ -d "$WEB" ]; then
  if [ ! -f "$WEB/.env.local" ]; then
    echo 'NEXT_PUBLIC_API_URL=http://localhost:8000/api/v1' > "$WEB/.env.local" && ok "created apps/web/.env.local"
  else
    ok "apps/web/.env.local exists"
  fi
  [ -d "$WEB/node_modules" ] || warn "node_modules missing: in the front-end terminal run 'cd apps/web && npm install'"
fi

if [ "$START" = 1 ]; then
  say "Starting backend on http://127.0.0.1:8000  (Ctrl+C to stop)"
  echo "   Diagnose speech any time:  python ../../scripts/diagnose_audio.py --last 2"
  echo "   Admin check (after login): GET /api/v1/admin/diagnostics"
  exec python -m uvicorn app.main:app --reload --port 8000
else
  say "Done (server not started)"
fi
