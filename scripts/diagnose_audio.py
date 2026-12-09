#!/usr/bin/env python3
"""Diagnose why a recording was not transcribed (standard library + ffmpeg/ffprobe only).

Run from apps/api with the venv active (it reads the same database and private_audio folder as the backend):
    python ../../scripts/diagnose_audio.py            # the 3 most recent recordings, calls Sarvam directly
    python ../../scripts/diagnose_audio.py --last 1 --no-sarvam   # only inspect the audio, no network

For each recording it prints: container/codec, sample rate, channels, length, loudness (mean/peak dB), what the browser reported
(speech detected, voiced milliseconds), what the backend stored, and then sends the SAME audio to Sarvam in four ways
(denoised / not denoised / fixed language / older model) and prints the status and Sarvam's own reply.
The API key is read from SARVAM_API_KEY or apps/api/.env and is never printed. Recordings are never modified or deleted.
"""
import argparse, json, os, re, shutil, sqlite3, subprocess, sys, tempfile, urllib.error, urllib.request, uuid

ap = argparse.ArgumentParser()
ap.add_argument("--db", default="gramsetu.db")
ap.add_argument("--audio-dir", default="private_audio")
ap.add_argument("--env", default=".env")
ap.add_argument("--last", type=int, default=3)
ap.add_argument("--no-sarvam", action="store_true")
args = ap.parse_args()


def need(tool):
    if not shutil.which(tool):
        sys.exit(f"{tool} is not installed (brew install ffmpeg)")


need("ffmpeg"); need("ffprobe")


def api_key():
    if os.environ.get("SARVAM_API_KEY"):
        return os.environ["SARVAM_API_KEY"].strip()
    if os.path.exists(args.env):
        for line in open(args.env, encoding="utf-8"):
            m = re.match(r"\s*SARVAM_API_KEY\s*=\s*(.*)\s*$", line)
            if m and m.group(1).strip().strip("'\""):
                return m.group(1).strip().strip("'\"")
    return ""


def probe(path):
    out = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "stream=codec_name,sample_rate,channels:format=duration,format_name,size,bit_rate",
                          "-of", "json", path], capture_output=True, text=True)
    try:
        j = json.loads(out.stdout or "{}")
        s = (j.get("streams") or [{}])[0]
        f = j.get("format") or {}
        return {"container": f.get("format_name"), "codec": s.get("codec_name"), "rate": s.get("sample_rate"), "channels": s.get("channels"),
                "seconds": round(float(f.get("duration") or 0), 2), "bytes": f.get("size")}
    except Exception:
        return None


def loudness(path):
    p = subprocess.run(["ffmpeg", "-nostdin", "-hide_banner", "-i", path, "-vn", "-af", "volumedetect", "-f", "null", "-"], capture_output=True, text=True)
    mean, peak = re.search(r"mean_volume:\s*(-?[\d.]+|-inf) dB", p.stderr), re.search(r"max_volume:\s*(-?[\d.]+|-inf) dB", p.stderr)
    f = lambda m: None if not m else (-120.0 if m.group(1) == "-inf" else float(m.group(1)))
    return f(mean), f(peak)


def to_wav(path, out, denoise):
    cmd = ["ffmpeg", "-nostdin", "-y", "-v", "error", "-i", path, "-t", "25", "-vn"] + (["-af", "highpass=f=100,afftdn=nf=-25"] if denoise else []) + \
          ["-ac", "1", "-ar", "16000", "-c:a", "pcm_s16le", out]
    return subprocess.run(cmd, capture_output=True, text=True).returncode == 0


def sarvam(key, wav, fields):
    b = uuid.uuid4().hex
    body = b"".join(f'--{b}\r\nContent-Disposition: form-data; name="{k}"\r\n\r\n{v}\r\n'.encode() for k, v in fields.items())
    body += f'--{b}\r\nContent-Disposition: form-data; name="file"; filename="part.wav"\r\nContent-Type: audio/wav\r\n\r\n'.encode() + open(wav, "rb").read() + f"\r\n--{b}--\r\n".encode()
    req = urllib.request.Request("https://api.sarvam.ai/speech-to-text", data=body, method="POST",
                                 headers={"api-subscription-key": key, "content-type": f"multipart/form-data; boundary={b}"})
    try:
        with urllib.request.urlopen(req, timeout=90) as r:
            return r.status, r.read().decode(errors="ignore")
    except urllib.error.HTTPError as e:
        return e.code, e.read().decode(errors="ignore")
    except Exception as e:
        return 0, f"{type(e).__name__}: {e}"


db = os.path.abspath(args.db)
if not os.path.exists(db):
    sys.exit(f"database not found: {db} (run this from apps/api)")
con = sqlite3.connect(db)
con.row_factory = sqlite3.Row
rows = con.execute("select * from audio_recordings order by created_at desc limit ?", (args.last,)).fetchall()
if not rows:
    sys.exit("no recordings in the database yet: record one in the browser first")
key = "" if args.no_sarvam else api_key()
if not args.no_sarvam and not key:
    print("NOTE: no SARVAM_API_KEY found (environment or .env): the Sarvam calls are skipped")

for r in rows:
    path = os.path.join(os.path.abspath(args.audio_dir), r["storage_key"])
    print("=" * 78)
    print(f"recording {r['id'][:8]}  clip #{r['sequence']}  purpose={r['purpose']}  status={r['transcription_status']}")
    print(f"  backend stored: language={r['language']} detected={r['detected_language']} error={r['transcript_error']!r}")
    print(f"  browser said:   speech_detected={r['speech_detected']} voiced_ms={r['voiced_ms']} duration={r['duration_seconds']}")
    print(f"  heard text:     {r['transcript_original']!r}")
    if not os.path.exists(path):
        print("  FILE MISSING:", path); continue
    info = probe(path)
    mean, peak = loudness(path)
    print(f"  audio file:     {info}")
    print(f"  loudness:       mean {mean} dB, peak {peak} dB")
    if info is None:
        print("  VERDICT: the file cannot be decoded (corrupt or unsupported container)"); continue
    if peak is not None and peak < -50:
        print("  VERDICT: SILENT / TOO QUIET. The microphone captured almost nothing: check the microphone chosen in Chrome (lock icon > Site settings > Microphone) and the input level in macOS Sound settings.")
    elif info["seconds"] and info["seconds"] > 40 and mean is not None and mean < -45:
        print("  VERDICT: a LONG recording with little sound: the recorder did not stop at the pause (background noise looked like speech).")
    else:
        print("  VERDICT: the recording contains sound; if it still fails, see the Sarvam replies below.")
    if args.no_sarvam or not key:
        continue
    tmp = tempfile.mkdtemp()
    clean, plain = os.path.join(tmp, "clean.wav"), os.path.join(tmp, "plain.wav")
    if not (to_wav(path, clean, True) and to_wav(path, plain, False)):
        print("  ffmpeg could not convert the recording to WAV"); continue
    variants = [("A  saaras:v4, language auto, denoised", clean, {"model": "saaras:v4", "language_code": "unknown", "mode": "transcribe"}),
                ("B  saaras:v4, language auto, NOT denoised", plain, {"model": "saaras:v4", "language_code": "unknown", "mode": "transcribe"}),
                ("C  saaras:v4, language fixed en-IN, denoised", clean, {"model": "saaras:v4", "language_code": "en-IN", "mode": "transcribe"}),
                ("D  saaras:v3, language auto, denoised", clean, {"model": "saaras:v3", "language_code": "unknown", "mode": "transcribe"})]
    for name, wav, fields in variants:
        status, text = sarvam(key, wav, fields)
        try:
            j = json.loads(text)
            shown = f"language={j.get('language_code')} transcript={str(j.get('transcript'))[:100]!r}" if status == 200 else f"error={str(j.get('error', j))[:200]}"
        except Exception:
            shown = text[:200]
        print(f"  Sarvam {name}: HTTP {status} {shown}")
print("=" * 78)
