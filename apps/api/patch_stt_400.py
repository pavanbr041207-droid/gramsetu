"""Patch apps/api/app/providers/ai.py: sanitise keyterms (<=64 chars, unique, max N) and
include Sarvam's own error message in the failure text + server log.
Run from apps/api:  python patch_stt_400.py
Makes ai.py.bak first. Safe to run twice."""
import pathlib, shutil, sys

p = pathlib.Path("app/providers/ai.py")
s = p.read_text(encoding="utf-8")
if "_clean_terms" in s:
    sys.exit("already patched")

old1 = '''            terms = [h.strip() for h in hints if h and h.strip()][: settings.STT_KEYTERMS_MAX]
'''
new1 = '''            terms = _clean_terms(hints, settings.STT_KEYTERMS_MAX)
'''
old2 = '''                        return STTResult(ok=False, provider=self.name, error=f"HTTP {r.status_code}{hint}")
'''
new2 = '''                        detail = _sarvam_error(r)
                        import logging
                        logging.getLogger("gramsetu.stt").error("Sarvam STT %s: %s", r.status_code, detail)
                        return STTResult(ok=False, provider=self.name, error=f"HTTP {r.status_code}{hint}" + (f" - {detail}" if detail else ""))
'''
old3 = "class SarvamSTT(STTProvider):"
new3 = '''def _clean_terms(hints, limit):
    """Sarvam keyterms: strings only, <=64 chars each, unique, at most 50 (and our own limit)."""
    out, seen = [], set()
    for h in hints or []:
        t = " ".join(str(h).split()) if h is not None else ""
        if not t or len(t) > 64 or t.lower() in seen:
            continue
        seen.add(t.lower())
        out.append(t)
        if len(out) >= min(int(limit), 50):
            break
    return out


def _sarvam_error(r):
    try:
        e = r.json().get("error", {})
        return str(e.get("message") or e)[:200]
    except Exception:
        return (r.text or "")[:200]


class SarvamSTT(STTProvider):'''
for o in (old1, old2, old3):
    if s.count(o) != 1:
        sys.exit(f"anchor not found exactly once: {o[:50]!r}")
shutil.copy(p, "app/providers/ai.py.bak")
s = s.replace(old1, new1).replace(old2, new2).replace(old3, new3)
p.write_text(s, encoding="utf-8")
print("patched OK (backup: ai.py.bak)")
