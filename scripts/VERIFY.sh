#!/usr/bin/env bash
# Checks the running backend with real requests and prints PASS / FAIL for each feature. Start the backend first (RUN_ALL.sh), then:
#   bash ~/Downloads/GramSetu/scripts/VERIFY.sh
# Needs: curl and python3 (both are on a Mac). Uses the demo admin login (see the list printed at the end). Creates and then cancels ONE test session.
API="${API:-http://127.0.0.1:8000/api/v1}"
ADMIN_USER="${ADMIN_USER:-admin}"
ADMIN_PASS="${ADMIN_PASS:-Password@123}"
PASS=0; FAIL=0
j() { python3 -c "import sys,json
try:
    d=json.load(sys.stdin)
    v=eval(sys.argv[1], {'d': d})
    print('' if v is None else v)
except Exception as e:
    print('__ERR__')" "$1"; }
check() { # name, got, want-substring
  if [ "$2" != "__ERR__" ] && [[ "$2" == *"$3"* ]]; then printf '  PASS  %s\n' "$1"; PASS=$((PASS+1)); else printf '  FAIL  %s   (got: %s | wanted: %s)\n' "$1" "$2" "$3"; FAIL=$((FAIL+1)); fi
}
echo "Backend: $API"
H=$(curl -s -o /dev/null -w '%{http_code}' "$API/health") ; check "backend is running (/health)" "$H" "200"
[ "$H" != "200" ] && { echo "Start the backend first."; exit 1; }

echo; echo "== Login and error codes"
LOGIN=$(curl -s -X POST "$API/auth/login" -H 'Content-Type: application/json' -d "{\"identifier\":\"$ADMIN_USER\",\"password\":\"$ADMIN_PASS\"}")
TOKEN=$(echo "$LOGIN" | j "d['access_token']")
check "admin login works" "$(echo "$LOGIN" | j "d['role']")" "ADMIN"
AUTH=(-H "Authorization: Bearer $TOKEN")
BAD=$(curl -s -X POST "$API/auth/login" -H 'Content-Type: application/json' -d '{"identifier":"admin","password":"wrong-pass"}')
check "wrong password has code LOGIN_INVALID" "$(echo "$BAD" | j "d['code']")" "LOGIN_INVALID"
check "...and the English detail is unchanged" "$(echo "$BAD" | j "d['detail']")" "Incorrect username/mobile or password"

echo; echo "== Language, capture and finish words"
CFG=$(curl -s "$API/conversation/capture-config")
check "silence stop = 5 seconds" "$(echo "$CFG" | j "d['silence_stop_seconds']")" "5"
check "finish words exist for kn, hi and en" "$(echo "$CFG" | j "sorted(d['finish_words'].keys())")" "['en', 'hi', 'kn']"
check "language is detected from audio" "$(echo "$CFG" | j "d['detect_language']")" "True"
S=$(curl -s -X POST "$API/conversation/session" -H 'Content-Type: application/json' -d '{"language":"en","village_code":"BEL"}')
TOK=$(echo "$S" | j "d['session_token']")
check "page in English starts in auto language mode" "$(echo "$S" | j "d['language_mode']")" "auto"
check "greeting is three turns (kn, hi, en)" "$(echo "$S" | j "sorted(t['language'] for t in d['turns'])")" "['en', 'hi', 'kn']"

echo; echo "== Camera"
PNG="$(mktemp -d)/p.png"
python3 - "$PNG" <<'PY'
import sys, struct, zlib
def chunk(t, d): return struct.pack(">I", len(d)) + t + d + struct.pack(">I", zlib.crc32(t + d) & 0xffffffff)
raw = b"\x00\xff\x00\x00"
open(sys.argv[1], "wb").write(b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", 1, 1, 8, 2, 0, 0, 0)) + chunk(b"IDAT", zlib.compress(raw)) + chunk(b"IEND", b""))
PY
NOC=$(curl -s -X POST "$API/conversation/photo" -F "session_token=$TOK" -F "consent=false" -F "file=@$PNG;type=image/png")
check "photo without consent is refused" "$(echo "$NOC" | j "d['detail']")" "Consent is required"
OK=$(curl -s -X POST "$API/conversation/photo" -F "session_token=$TOK" -F "consent=true" -F "file=@$PNG;type=image/png")
check "photo with consent is accepted" "$(echo "$OK" | j "d['count']")" "1"
rm -f "$PNG"

echo; echo "== Cancel discards everything"
C=$(curl -s -X POST "$API/conversation/message" -H 'Content-Type: application/json' -d "{\"session_token\":\"$TOK\",\"user_speech_text\":\"cancel\"}")
check "saying 'cancel' ends the session" "$(echo "$C" | j "d['current_state']")" "CANCELLED"
check "...and tells the citizen it was deleted" "$(echo "$C" | j "d['system_response']")" "deleted"

echo; echo "== Admin: voice, appearance, diagnostics"
V=$(curl -s "${AUTH[@]}" "$API/admin/voices")
check "admin sees the voice list" "$(echo "$V" | j "len(d['voices'])>=5")" "True"
check "current voice is shown" "$(echo "$V" | j "bool(d['current'])")" "True"
echo "        (voice preview plays only when TTS_PROVIDER=sarvam and the key works: current provider = $(echo "$V" | j "d['tts_provider']"))"
T=$(curl -s "$API/theme/public")
check "public theme is available" "$(echo "$T" | j "d['preset']")" "govt"
check "public theme hides who changed it" "$(echo "$T" | j "'updated_by' in d")" "False"
check "theme is also inside /panchayat/public" "$(curl -s "$API/panchayat/public" | j "d['theme']['preset']")" "govt"
D=$(curl -s "${AUTH[@]}" "$API/admin/diagnostics")
check "diagnostics report the Sarvam key state" "$(echo "$D" | j "'sarvam_key_set' in d")" "True"
echo "        key set: $(echo "$D" | j "d['sarvam_key_set']")   stt: $(echo "$D" | j "d['stt_provider']")   tts: $(echo "$D" | j "d['tts_provider']")   llm: $(echo "$D" | j "d['llm_provider']")"
echo "$D" | python3 -c "import sys,json; [print('        HINT:', h) for h in json.load(sys.stdin).get('hints', [])]"

echo; echo "== Phone helpline (IVR)"
I=$(curl -s -X POST "$API/telephony/inbound" -H 'Content-Type: application/json' -d '{"call_sid":"VERIFY1","caller_number":"9000012345","called_number":"1800"}')
check "helpline greets in three languages" "$(echo "$I" | j "[x['language'] for x in d['speech_segments']]")" "['kn', 'hi', 'en']"
check "five seconds of quiet ends the recording" "$(echo "$I" | j "'timeout=\"5\"' in d['twiml_xml']")" "True"
check "the caller is told the call is recorded" "$(echo "$I" | j "'recorded' in d['greeting'].lower()")" "True"

echo; echo "== Hierarchy"
check "hierarchy chart data" "$(curl -s "$API/panchayat/hierarchy" | j "[x['level'] for x in d]")" "['STATE', 'DISTRICT', 'TALUK', 'GRAM_PANCHAYAT', 'GRAM_SETU']"

echo; echo "Result: $PASS passed, $FAIL failed"
echo
echo "Demo logins (password for ALL of them: Password@123, development database only):"
echo "  admin       Panchayat administrator     sysadmin   system administrator"
echo "  supervisor  grievance supervisor        emp_roads1, emp_roads2, emp_electric1, emp_electric2, emp_sanitation1, emp_sanitation2, emp_waste1, emp_office1  (employees)"
[ "$FAIL" = 0 ]
