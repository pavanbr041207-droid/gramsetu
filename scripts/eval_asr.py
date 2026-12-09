#!/usr/bin/env python3
"""Measure speech-recognition quality on YOUR recordings before trusting it with real citizens.

Usage (from apps/api with the venv active and keys in .env):
    python ../../scripts/eval_asr.py --folder ~/gramsetu_samples --manifest manifest.csv --modes transcribe,codemix --language auto,specified

manifest.csv columns:  filename,language,reference     (language = kn | hi | en ; reference = what a human heard, in the spoken script)

For every file and every setting it reports: word error rate, character error rate, whether the language was identified
correctly (and its probability), and latency. A summary per language and setting is printed and saved to eval_results.csv.
Use only TEST recordings: the audio is sent to the speech provider.
"""
import argparse
import asyncio
import csv
import os
import re
import sys
import time
from collections import defaultdict

sys.path.insert(0, os.getcwd())


def _norm(text: str) -> str:
    text = re.sub(r"[\u200b\u200c\u200d]", "", (text or "").casefold())
    return re.sub(r"[^\w\s]", " ", text).strip()


def edit_distance(a, b) -> int:
    prev = list(range(len(b) + 1))
    for i, x in enumerate(a, 1):
        cur = [i]
        for j, y in enumerate(b, 1):
            cur.append(min(prev[j] + 1, cur[j - 1] + 1, prev[j - 1] + (x != y)))
        prev = cur
    return prev[-1]


def wer(reference: str, hypothesis: str) -> float:
    ref, hyp = _norm(reference).split(), _norm(hypothesis).split()
    return edit_distance(ref, hyp) / max(1, len(ref))


def cer(reference: str, hypothesis: str) -> float:
    ref, hyp = _norm(reference).replace(" ", ""), _norm(hypothesis).replace(" ", "")
    return edit_distance(ref, hyp) / max(1, len(ref))


MIME = {".webm": "audio/webm", ".wav": "audio/wav", ".mp3": "audio/mpeg", ".ogg": "audio/ogg", ".m4a": "audio/mp4", ".mp4": "audio/mp4"}


async def run(args):
    from app.core.config import settings
    from app.providers.ai import SarvamSTT, OpenAISTT
    provider = {"sarvam": SarvamSTT, "openai": OpenAISTT}[args.provider]()
    rows = list(csv.DictReader(open(os.path.join(args.folder, args.manifest), encoding="utf-8")))
    hints = [h.strip() for h in args.keyterms.split(",") if h.strip()] if args.keyterms else None
    results = []
    for mode in args.modes.split(","):
        settings.SARVAM_STT_MODE = mode
        for lang_setting in args.language.split(","):
            for row in rows:
                path = os.path.join(args.folder, row["filename"])
                data = open(path, "rb").read()
                lang = "auto" if lang_setting == "auto" else row["language"]
                t0 = time.time()
                res = await provider.transcribe(data, MIME.get(os.path.splitext(path)[1].lower(), "audio/webm"), lang, hints)
                results.append({"file": row["filename"], "language": row["language"], "mode": mode, "language_setting": lang_setting,
                                "ok": res.ok, "error": res.error or "", "hypothesis": res.text, "detected": res.language or "",
                                "language_probability": res.language_probability if res.language_probability is not None else "",
                                "language_correct": (res.language == row["language"]) if res.language else False,
                                "wer": round(wer(row["reference"], res.text), 3) if res.ok else "", "cer": round(cer(row["reference"], res.text), 3) if res.ok else "",
                                "seconds": round(time.time() - t0, 2)})
                print(f"{mode:10} {lang_setting:9} {row['filename']:30} wer={results[-1]['wer']} detected={results[-1]['detected']} {results[-1]['error']}")
    with open("eval_results.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(results[0].keys()))
        w.writeheader()
        w.writerows(results)
    summary = defaultdict(list)
    for r in results:
        summary[(r["language"], r["mode"], r["language_setting"])].append(r)
    print("\n language | mode        | language setting | files | failed | mean WER | mean CER | language correct")
    for (lang, mode, setting), rs in sorted(summary.items()):
        okr = [r for r in rs if r["ok"]]
        mw = sum(r["wer"] for r in okr) / len(okr) if okr else float("nan")
        mc = sum(r["cer"] for r in okr) / len(okr) if okr else float("nan")
        lc = sum(1 for r in rs if r["language_correct"]) / len(rs)
        print(f" {lang:8} | {mode:11} | {setting:16} | {len(rs):5} | {len(rs) - len(okr):6} | {mw:8.3f} | {mc:8.3f} | {lc:6.0%}")
    print("\nSaved eval_results.csv. Suggested bar: failed = 0, mean WER as low as your officers need, language correct >= 95%.")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--folder", required=True)
    ap.add_argument("--manifest", default="manifest.csv")
    ap.add_argument("--provider", default="sarvam", choices=["sarvam", "openai"])
    ap.add_argument("--modes", default="transcribe", help="comma list, e.g. transcribe,codemix (Sarvam saaras only)")
    ap.add_argument("--language", default="auto,specified", help="auto = identify the language; specified = use the manifest language")
    ap.add_argument("--keyterms", default="", help="comma list of names to bias recognition (saaras:v4)")
    asyncio.run(run(ap.parse_args()))


if __name__ == "__main__":
    main()
