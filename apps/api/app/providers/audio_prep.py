"""Audio preparation for speech APIs: convert any browser recording to 16 kHz mono WAV and split it into short chunks
(Sarvam's REST speech-to-text accepts at most 30 seconds per request). Needs the `ffmpeg` binary; without it the caller
falls back to sending the original file, and long recordings fail explicitly (audio is still preserved)."""
import asyncio
import os
import re
import shutil
import tempfile
from typing import Dict, List, Optional

from app.core.config import settings


def ffmpeg_available() -> bool:
    return shutil.which("ffmpeg") is not None


async def to_wav_chunks(audio: bytes, chunk_seconds: Optional[int] = None) -> Optional[List[bytes]]:
    """Return WAV chunks, or None when ffmpeg is not installed. Raises RuntimeError if ffmpeg cannot decode the audio."""
    exe = shutil.which("ffmpeg")
    if not exe:
        return None
    seconds = chunk_seconds or settings.STT_CHUNK_SECONDS
    with tempfile.TemporaryDirectory(prefix="gs_audio_") as tmp:
        src = os.path.join(tmp, "in.bin")
        with open(src, "wb") as f:
            f.write(audio)
        proc = await asyncio.create_subprocess_exec(
            exe, "-nostdin", "-v", "error", "-i", src, "-vn",
            *(["-af", "highpass=f=100,afftdn=nf=-25"] if settings.STT_DENOISE else []),     # mild noise reduction on the copy only
            "-ac", "1", "-ar", "16000", "-c:a", "pcm_s16le",
            "-f", "segment", "-segment_time", str(seconds), "-reset_timestamps", "1", os.path.join(tmp, "chunk_%03d.wav"),
            stdout=asyncio.subprocess.DEVNULL, stderr=asyncio.subprocess.PIPE)
        try:
            _, err = await asyncio.wait_for(proc.communicate(), timeout=90)
        except asyncio.TimeoutError:
            proc.kill()
            raise RuntimeError("ffmpeg timed out")
        names = sorted(n for n in os.listdir(tmp) if n.startswith("chunk_"))
        if proc.returncode != 0 or not names:
            raise RuntimeError("ffmpeg could not decode the recording: " + (err.decode(errors="ignore")[:150] if err else ""))
        out = []
        for n in names:
            with open(os.path.join(tmp, n), "rb") as f:
                out.append(f.read())
        return out


_DUR = re.compile(r"Duration:\s*(\d+):(\d+):(\d+(?:\.\d+)?)")
_MEAN = re.compile(r"mean_volume:\s*(-?[\d.]+|-inf) dB")
_MAX = re.compile(r"max_volume:\s*(-?[\d.]+|-inf) dB")


async def analyze_audio(audio: bytes) -> Optional[Dict[str, float]]:
    """Length and loudness of a recording (needs ffmpeg): {"duration","mean_db","max_db"} or None if it cannot be decoded."""
    exe = shutil.which("ffmpeg")
    if not exe:
        return None
    with tempfile.TemporaryDirectory(prefix="gs_an_") as tmp:
        src = os.path.join(tmp, "in.bin")
        with open(src, "wb") as f:
            f.write(audio)
        proc = await asyncio.create_subprocess_exec(exe, "-nostdin", "-hide_banner", "-i", src, "-vn", "-af", "volumedetect", "-f", "null", "-",
                                                    stdout=asyncio.subprocess.DEVNULL, stderr=asyncio.subprocess.PIPE)
        try:
            _, err = await asyncio.wait_for(proc.communicate(), timeout=60)
        except asyncio.TimeoutError:
            proc.kill()
            return None
    text = (err or b"").decode(errors="ignore")
    m_mean, m_max, m_dur = _MEAN.search(text), _MAX.search(text), _DUR.search(text)
    if proc.returncode != 0 or not m_mean or not m_max:
        return None
    num = lambda x: -120.0 if x == "-inf" else float(x)
    dur = (int(m_dur.group(1)) * 3600 + int(m_dur.group(2)) * 60 + float(m_dur.group(3))) if m_dur else 0.0
    return {"duration": dur, "mean_db": num(m_mean.group(1)), "max_db": num(m_max.group(1))}
