"""S-05.3: loudness analysis, silent-clip guard, denoised copy for the speech service, clearer empty-result reasons.
Uses real ffmpeg-generated audio (skipped when ffmpeg is missing)."""
import hashlib
import os
import shutil
import subprocess
import tempfile
import pytest
from sqlalchemy import select
from conftest import FakeSTT, FakeLLM, login
from app.core.config import settings
from app.core.database import AsyncSessionLocal
from app.models.entities import AudioRecording
from app.providers import ai
from app.providers.audio_prep import analyze_audio, to_wav_chunks

API = "/api/v1"
pytestmark = pytest.mark.skipif(shutil.which("ffmpeg") is None, reason="ffmpeg not installed")


def make(kind, seconds=3):
    d = tempfile.mkdtemp()
    out = os.path.join(d, "t.webm")
    src = {
        "tone": f"sine=frequency=300:duration={seconds}",
        "silence": f"anullsrc=r=16000:cl=mono",
        "quiet_noise": f"anoisesrc=color=white:amplitude=0.0005:duration={seconds}",
        "noise": f"anoisesrc=color=white:amplitude=0.05:duration={seconds}",
    }[kind]
    cmd = ["ffmpeg", "-v", "error", "-f", "lavfi", "-i", src] + (["-t", str(seconds)] if kind == "silence" else []) + ["-c:a", "libopus", out]
    subprocess.run(cmd, check=True)
    return open(out, "rb").read()


async def new_session(client):
    return (await client.post(f"{API}/conversation/session", json={"language": "en", "village_code": "BEL"})).json()["session_token"]


async def upload(client, tok, data, speech="true", dur="3"):
    r = await client.post(f"{API}/conversation/audio", data={"session_token": tok, "consent": "true", "duration_seconds": dur, "speech_detected": speech},
                          files={"file": ("c.webm", data, "audio/webm")})
    assert r.status_code == 200, r.text
    return r.json()


async def clips():
    async with AsyncSessionLocal() as db:
        return (await db.execute(select(AudioRecording))).scalars().all()


async def test_analysis_reports_loudness_of_tone_silence_and_quiet_noise():
    loud, silent, quiet = await analyze_audio(make("tone")), await analyze_audio(make("silence")), await analyze_audio(make("quiet_noise"))
    assert loud and loud["max_db"] > -25 and 2.5 < loud["duration"] < 3.6
    assert silent and silent["max_db"] < -80
    assert quiet and quiet["max_db"] < settings.STT_MIN_PEAK_DB
    assert await analyze_audio(b"not audio at all") is None                                  # undecodable: no verdict, never a crash


async def test_silent_recording_is_not_sent_to_the_speech_service_but_is_kept(client):
    stt = FakeSTT("should never be used")
    ai.set_stt_chain([stt])
    tok = await new_session(client)
    r = await upload(client, tok, make("silence"))
    assert stt.calls == 0 and r["transcription_status"] == "EMPTY"
    rows = await clips()
    assert len(rows) == 1 and "silent or too quiet" in rows[0].transcript_error and rows[0].deleted_at is None     # saved, explained, not deleted
    assert hashlib.sha256(open(os.path.join(os.path.abspath(settings.PRIVATE_AUDIO_DIR), rows[0].storage_key), "rb").read()).hexdigest() == rows[0].sha256


async def test_very_quiet_noise_counts_as_silence_but_loud_audio_is_transcribed(client):
    stt = FakeSTT("water is not coming in our street")
    ai.set_stt_chain([stt])
    tok = await new_session(client)
    r = await upload(client, tok, make("quiet_noise"))
    assert stt.calls == 0 and r["transcription_status"] == "EMPTY"
    r = await upload(client, tok, make("tone"))
    assert stt.calls == 1 and r["transcription_status"] == "SUCCEEDED"


async def test_empty_result_from_the_service_explains_what_was_heard(client):
    ai.set_stt_chain([FakeSTT(ok=False, error="EMPTY")])
    tok = await new_session(client)
    r = await upload(client, tok, make("noise"))
    rows = await clips()
    err = rows[0].transcript_error
    assert r["transcription_status"] == "EMPTY" and "found no speech" in err and "mean" in err and "peak" in err and "3.0 s" in err.replace("2.9", "3.0").replace("3.1", "3.0")


async def test_noise_reduction_applies_to_the_copy_only():
    noisy = make("noise", 4)
    before = await analyze_audio(noisy)
    settings.STT_DENOISE = True
    cleaned = await to_wav_chunks(noisy)
    settings.STT_DENOISE = False
    try:
        plain = (await to_wav_chunks(noisy))[0]
    finally:
        settings.STT_DENOISE = True
    after, plain_stats = await analyze_audio(cleaned[0]), await analyze_audio(plain)
    assert cleaned[0][:4] == b"RIFF" and 3.5 < after["duration"] < 4.6                        # 16 kHz mono WAV copy, same length
    assert after["mean_db"] < plain_stats["mean_db"] - 3, (plain_stats, after)                # steady background noise is reduced by the filter
    assert plain_stats["mean_db"] <= before["mean_db"] + 0.5                                  # switched off: the copy is not made louder or filtered
    assert noisy[:4] == b"\x1a\x45\xdf\xa3"                                                    # the original bytes were never touched
