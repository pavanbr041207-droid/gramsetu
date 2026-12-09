"""Find which parameter makes Sarvam speech-to-text return 400.

Run from apps/api with the venv active:
    python sarvam_stt_probe.py                 # uses a generated 2 s silent WAV
    python sarvam_stt_probe.py path/to/rec.webm  # or a real recording

It reads SARVAM_API_KEY from the environment or from .env in the current folder.
It sends 8 requests, each changing ONE thing, and prints status + Sarvam's own error text.
The first variant that prints 200 while a later one prints 400 shows the culprit.
"""
import io
import json
import mimetypes
import os
import struct
import sys
import wave

import httpx

URL = "https://api.sarvam.ai/speech-to-text"


def load_key() -> str:
    key = os.environ.get("SARVAM_API_KEY", "")
    if not key and os.path.exists(".env"):
        for line in open(".env", encoding="utf-8"):
            if line.strip().startswith("SARVAM_API_KEY"):
                key = line.split("=", 1)[1].strip().strip('"').strip("'")
    return key


def silent_wav(seconds: float = 2.0, rate: int = 16000) -> bytes:
    buf = io.BytesIO()
    with wave.open(buf, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(rate)
        w.writeframes(struct.pack("<h", 0) * int(rate * seconds))
    return buf.getvalue()


def main() -> None:
    key = load_key()
    if not key:
        sys.exit("SARVAM_API_KEY not found (env or .env in this folder)")

    if len(sys.argv) > 1:
        path = sys.argv[1]
        data = open(path, "rb").read()
        name = os.path.basename(path)
        mime = mimetypes.guess_type(path)[0] or "audio/webm"
    else:
        data, name, mime = silent_wav(), "probe.wav", "audio/wav"

    # (label, form fields, mime override)
    variants = [
        ("1 minimal: file only", {}, None),
        ("2 + model=saaras:v4", {"model": "saaras:v4"}, None),
        ("3 + mode=transcribe", {"model": "saaras:v4", "mode": "transcribe"}, None),
        ("4 + language_code=unknown", {"model": "saaras:v4", "mode": "transcribe", "language_code": "unknown"}, None),
        ("5 + language_code=kn-IN", {"model": "saaras:v4", "mode": "transcribe", "language_code": "kn-IN"}, None),
        ("6 + keyterms JSON array (correct form)",
         {"model": "saaras:v4", "mode": "transcribe", "language_code": "unknown",
          "keyterms": json.dumps(["Belur", "Gram Panchayat"])}, None),
        ("7 + keyterm comma string (OLD/WRONG form)",
         {"model": "saaras:v4", "mode": "transcribe", "language_code": "unknown",
          "keyterm": "Belur,Gram Panchayat"}, None),
        ("8 + hotwords (OLD/WRONG form)",
         {"model": "saaras:v4", "mode": "transcribe", "language_code": "unknown",
          "hotwords": "Belur,Gram Panchayat"}, None),
    ]

    with httpx.Client(timeout=60) as c:
        for label, fields, mime_override in variants:
            files = {"file": (name, data, mime_override or mime)}
            try:
                r = c.post(URL, headers={"api-subscription-key": key}, data=fields, files=files)
                body = r.text[:300].replace("\n", " ")
                print(f"[{r.status_code}] {label}\n      {body}")
            except Exception as e:  # network etc.
                print(f"[ERR] {label}: {e}")


if __name__ == "__main__":
    main()
