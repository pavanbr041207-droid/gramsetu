'use client';

import React, { useCallback, useEffect, useRef, useState } from 'react';
import { AlertCircle, Check, Loader2, Play, Volume2 } from 'lucide-react';
import { ApiError, getVoices, previewVoice, setVoice } from '../lib/api';
import type { VoiceList } from '../lib/types';

/** Admin: choose the voice the assistant speaks with. Listen to a sample in Kannada, Hindi or English first. */
const LANGS = [['kn', 'ಕನ್ನಡ'], ['hi', 'हिंदी'], ['en', 'English']] as const;

export function VoicePicker() {
  const [data, setData] = useState<VoiceList | null>(null);
  const [lang, setLang] = useState<'kn' | 'hi' | 'en'>('kn');
  const [playing, setPlaying] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [msg, setMsg] = useState<string | null>(null);
  const [err, setErr] = useState<string | null>(null);
  const audio = useRef<HTMLAudioElement | null>(null);

  const load = useCallback(async () => { try { setData(await getVoices()); } catch (e) { setErr(e instanceof ApiError ? e.message : 'Could not load voices'); } }, []);
  useEffect(() => { void load(); return () => { audio.current?.pause(); }; }, [load]);

  async function play(id: string) {
    setErr(null); setMsg(null); setPlaying(id);
    try {
      const p = await previewVoice(id, lang);
      audio.current?.pause();
      const a = new Audio(`data:${p.mime_type};base64,${p.audio_base64}`);
      audio.current = a;
      a.onended = () => setPlaying(null);
      await a.play();
    } catch (e) { setPlaying(null); setErr(e instanceof ApiError ? e.message : 'Could not play the sample'); }
  }
  async function choose(id: string) {
    setBusy(true); setErr(null); setMsg(null);
    try { setData(await setVoice(id)); setMsg(`The assistant now uses the voice "${id}".`); } catch (e) { setErr(e instanceof ApiError ? e.message : 'Could not save the voice'); } finally { setBusy(false); }
  }

  return (
    <section className="rounded-gs bg-surface border-2 border-ink/20 p-5 space-y-4" aria-labelledby="voice-h">
      <h2 id="voice-h" className="text-xl font-bold flex items-center gap-2"><Volume2 className="w-6 h-6 text-primary" aria-hidden="true" />Assistant voice</h2>
      {!data && !err && <Loader2 className="w-6 h-6 animate-spin" aria-label="Loading" />}
      {msg && <p role="status" className="rounded-gs border-2 border-primary bg-background p-3 font-semibold">{msg}</p>}
      {err && <p role="alert" className="rounded-gs border-2 border-danger p-3 text-danger font-semibold flex gap-2"><AlertCircle className="w-5 h-5 shrink-0" aria-hidden="true" />{err}</p>}
      {data?.note && <p className="rounded-gs border-2 border-accent bg-accent/30 p-3">{data.note}</p>}
      {data && (
        <>
          <div role="group" aria-label="Sample language" className="flex gap-2">
            {LANGS.map(([l, name]) => <button key={l} type="button" lang={l} aria-pressed={lang === l} onClick={() => setLang(l)} className={`min-h-12 px-4 rounded-gs border-2 border-primary font-bold ${lang === l ? 'bg-primary text-primary-ink' : 'bg-surface text-primary'}`}>{lang === l ? '✓ ' : ''}{name}</button>)}
          </div>
          <ul className="grid sm:grid-cols-2 gap-3">
            {data.voices.map((v) => {
              const active = data.current === v.id;
              return (
                <li key={v.id} className={`rounded-gs border-2 p-3 flex items-center gap-2 ${active ? 'border-primary bg-background' : 'border-ink/25'}`}>
                  <div className="flex-1"><p className="font-bold">{v.label}{active && <span className="ml-2 inline-flex items-center gap-1 text-primary"><Check className="w-4 h-4" aria-hidden="true" />In use</span>}</p>{v.gender !== 'unknown' && <p className="text-sm">{v.gender}</p>}</div>
                  <button type="button" onClick={() => play(v.id)} disabled={playing === v.id} aria-label={`Play sample of ${v.label}`} className="min-w-12 min-h-12 rounded-gs border-2 border-primary text-primary inline-flex items-center justify-center">{playing === v.id ? <Loader2 className="w-5 h-5 animate-spin" aria-hidden="true" /> : <Play className="w-5 h-5" aria-hidden="true" />}</button>
                  <button type="button" onClick={() => choose(v.id)} disabled={busy || active} className="min-h-12 px-4 rounded-gs bg-primary text-primary-ink font-bold disabled:opacity-50">Use</button>
                </li>
              );
            })}
          </ul>
        </>
      )}
    </section>
  );
}
