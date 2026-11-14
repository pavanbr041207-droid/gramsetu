'use client';

import React, { useCallback, useEffect, useRef, useState } from 'react';
import Link from 'next/link';
import { AlertCircle, CheckCircle2, Keyboard, Loader2, Mic, Pause, Play, RotateCcw, Send, Square, Volume2, X } from 'lucide-react';
import {
  ApiError, cancelSession, changeSessionLanguage, confirmComplaint, createSession, editDescription, rerecord, retryTranscription,
  sendText, serverTts, submitClarification, submitForReview, uploadAudio,
} from '../lib/api';
import { ConversationSession, PublicPanchayat } from '../lib/types';
import { micSupported, useRecorder } from '../lib/recorder';
import { deletePending, listPending, savePending } from '../lib/pendingUploads';
import { SPEECH_LANG, UI, categoryName, villageName } from '../lib/ui';
import type { Lang } from '../lib/useLang';

type Phase = 'idle' | 'consent' | 'recording' | 'review' | 'uploading' | 'uploadFailed' | 'typing' | 'working' | 'session';

const uid = () => (crypto.randomUUID ? crypto.randomUUID() : `${Date.now()}-${Math.random().toString(36).slice(2)}`);
const fmt = (s: number) => `${Math.floor(s / 60)}:${String(s % 60).padStart(2, '0')}`;

interface Props { lang: Lang; panchayat: PublicPanchayat; villageCode?: string }

export function VoiceComplaintFlow({ lang, panchayat, villageCode }: Props) {
  const t = UI[lang];
  const rec = useRecorder();
  const [phase, setPhase] = useState<Phase>('idle');
  const [session, setSession] = useState<ConversationSession | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [typed, setTyped] = useState('');
  const [consent, setConsent] = useState(false);
  const [name, setName] = useState('');
  const [phone, setPhone] = useState('');
  const [editing, setEditing] = useState(false);
  const [draft, setDraft] = useState('');
  const [answer, setAnswer] = useState('');
  const [speaking, setSpeaking] = useState(false);
  const [voiceNote, setVoiceNote] = useState(false);
  const [pending, setPending] = useState<{ blob: Blob; seconds: number; uploadId: string } | null>(null);
  const [localUrl, setLocalUrl] = useState<string | null>(null);
  const lastSpoken = useRef<string>('');
  const audioEl = useRef<HTMLAudioElement | null>(null);
  const micOk = typeof window !== 'undefined' ? micSupported() : true;

  // ---------------------------------------------------------------- speaking (read-aloud in the chosen language)
  const speak = useCallback(async (text: string) => {
    if (!text) return;
    setVoiceNote(false);
    if (session && lang !== 'en') {
      try {
        const r = await serverTts(session.session_token, text);
        if (r.provider !== 'browser' && r.audio_base64) {
          audioEl.current?.pause();
          const a = new Audio(`data:${r.mime_type};base64,${r.audio_base64}`);
          audioEl.current = a;
          a.onplay = () => setSpeaking(true);
          a.onended = a.onpause = () => setSpeaking(false);
          await a.play().catch(() => undefined);
          return;
        }
      } catch { /* fall back to the browser voice */ }
    }
    if (typeof speechSynthesis === 'undefined') { setVoiceNote(true); return; }
    speechSynthesis.cancel();
    const u = new SpeechSynthesisUtterance(text);
    u.lang = SPEECH_LANG[lang];
    const voice = speechSynthesis.getVoices().find((v) => v.lang.toLowerCase().startsWith(lang));
    if (voice) u.voice = voice; else if (lang !== 'en') setVoiceNote(true);
    u.onstart = () => setSpeaking(true);
    u.onend = u.onerror = () => setSpeaking(false);
    speechSynthesis.speak(u);
  }, [lang, session]);

  const stopSpeaking = () => { speechSynthesis?.cancel(); audioEl.current?.pause(); setSpeaking(false); };

  useEffect(() => {
    const text = session?.system_response;
    if (text && text !== lastSpoken.current && phase === 'session') { lastSpoken.current = text; void speak(text); }
  }, [session?.system_response, phase, speak]);

  useEffect(() => () => { speechSynthesis?.cancel(); }, []);

  // recording result -> review
  useEffect(() => {
    if (rec.state === 'stopped' && rec.result) {
      const id = uid();
      setPending({ blob: rec.result.blob, seconds: rec.result.seconds, uploadId: id });
      setLocalUrl(URL.createObjectURL(rec.result.blob));
      setPhase('review');
    }
  }, [rec.state, rec.result]);

  useEffect(() => () => { if (localUrl) URL.revokeObjectURL(localUrl); }, [localUrl]);

  // resume a recording that was saved on this device but never sent
  useEffect(() => {
    listPending().then((items) => {
      const p = items.sort((a, b) => b.savedAt - a.savedAt)[0];
      if (p) {
        setPending({ blob: p.blob, seconds: p.seconds, uploadId: p.id });
        setLocalUrl(URL.createObjectURL(p.blob));
        setPhase('uploadFailed');
        setError(null);
      }
    });
  }, []);

  const friendly = (e: unknown) => (e instanceof ApiError ? (e.status === 0 ? t.network : e.message) : t.genericError);

  async function ensureSession(): Promise<ConversationSession> {
    if (session) return session;
    const s = await createSession(lang, villageCode);
    setSession(s);
    return s;
  }

  // ---------------------------------------------------------------- recording
  async function startRecording() {
    setError(null);
    if (!consent) { setPhase('consent'); return; }
    setPhase('recording');
    await rec.start();
  }

  useEffect(() => {
    if (rec.error && phase === 'recording') { setPhase('idle'); setError(rec.error === 'denied' ? t.micDenied : t.micUnavailable); }
  }, [rec.error, phase, t.micDenied, t.micUnavailable]);

  async function sendRecording() {
    if (!pending) return;
    setPhase('uploading');
    setError(null);
    try {
      const s = await ensureSession();
      await savePending({ id: pending.uploadId, sessionToken: s.session_token, blob: pending.blob, seconds: pending.seconds, savedAt: Date.now() });
      let attempt = 0;
      for (;;) {   // automatic retry with backoff for flaky rural networks; same upload id => no duplicates
        try {
          const next = await uploadAudio({ sessionToken: s.session_token, blob: pending.blob, durationSeconds: pending.seconds, clientUploadId: pending.uploadId, consent: true });
          await deletePending(pending.uploadId);
          setSession(next); setPending(null); setLocalUrl(null); rec.reset(); setPhase('session');
          return;
        } catch (e) {
          attempt += 1;
          if (!(e instanceof ApiError) || e.status !== 0 || attempt >= 3) throw e;
          await new Promise((r) => setTimeout(r, 1500 * attempt));
        }
      }
    } catch (e) {
      setError(`${t.uploadFailed} (${friendly(e)})`);
      setPhase('uploadFailed');
    }
  }

  // ---------------------------------------------------------------- generic session actions
  async function act(fn: () => Promise<ConversationSession>) {
    setError(null);
    setPhase('working');
    try { setSession(await fn()); setPhase('session'); } catch (e) { setError(friendly(e)); setPhase('session'); }
  }

  async function sendTyped() {
    if (typed.trim().length < 3) return;
    setPhase('working');
    setError(null);
    try {
      const s = await ensureSession();
      setSession(await sendText(s.session_token, typed.trim()));
      setTyped(''); setPhase('session');
    } catch (e) { setError(friendly(e)); setPhase('typing'); }
  }

  async function switchLanguage(l: Lang) {   // language of an open session follows the page language
    if (session && session.language !== l && !['SUCCESS', 'CANCELLED'].includes(session.current_state)) {
      try { setSession(await changeSessionLanguage(session.session_token, l)); lastSpoken.current = ''; } catch { /* keep going */ }
    }
  }
  useEffect(() => { void switchLanguage(lang); /* eslint-disable-next-line react-hooks/exhaustive-deps */ }, [lang]);

  function resetAll() {
    stopSpeaking(); rec.reset(); setSession(null); setPending(null); setLocalUrl(null); setPhase('idle'); setError(null);
    setTyped(''); setEditing(false); setAnswer(''); lastSpoken.current = '';
  }

  const phoneOk = /^(\+?91)?[6-9]\d{9}$/.test(phone.replace(/[\s-]/g, ''));
  const contactOk = name.trim().length >= 2 && phoneOk;
  const cats = panchayat.categories;
  const lockedVillage = panchayat.selected_village;

  // ---------------------------------------------------------------- UI pieces
  const bigBtn = 'min-h-14 px-5 rounded-xl text-lg font-bold inline-flex items-center justify-center gap-2 disabled:opacity-50';
  const Alert = error ? <div role="alert" className="flex gap-2 items-start rounded-xl bg-red-50 border border-red-300 text-red-900 p-3 text-base"><AlertCircle className="w-5 h-5 shrink-0 mt-0.5" /><span>{error}</span></div> : null;

  const MicButton = (
    <button type="button" onClick={startRecording} disabled={!micOk && false}
      aria-label={t.tapToSpeak}
      className="mx-auto flex flex-col items-center justify-center w-44 h-44 sm:w-52 sm:h-52 rounded-full bg-emerald-700 hover:bg-emerald-600 text-white shadow-xl border-8 border-amber-300 focus:outline-none focus-visible:ring-4 ring-amber-400">
      <Mic className="w-20 h-20" aria-hidden />
    </button>
  );

  const TypeBox = (
    <div className="space-y-2">
      <textarea value={typed} onChange={(e) => setTyped(e.target.value)} rows={4} maxLength={1500} placeholder={t.typeHere} aria-label={t.typeHere}
        className="w-full rounded-xl border-2 border-gray-300 p-3 text-lg focus:border-emerald-600 outline-none" />
      <button type="button" onClick={sendTyped} disabled={typed.trim().length < 3} className={`${bigBtn} w-full bg-emerald-800 text-white`}><Send className="w-5 h-5" />{t.send}</button>
    </div>
  );

  const speakerBar = session?.system_response && (
    <div className="rounded-2xl bg-white border-2 border-emerald-700 p-4 space-y-3">
      <p className="text-xl leading-relaxed text-gray-900" aria-live="polite">{session.system_response}</p>
      <div className="flex flex-wrap gap-2">
        <button type="button" onClick={() => (speaking ? stopSpeaking() : speak(session.system_response!))} className={`${bigBtn} min-h-12 text-base bg-amber-100 border border-amber-400 text-amber-950`}>
          {speaking ? <Pause className="w-5 h-5" /> : <Volume2 className="w-5 h-5" />}{speaking ? t.stopReading : t.repeat}
        </button>
      </div>
      {voiceNote && <p className="text-sm text-amber-800">This phone has no {lang === 'kn' ? 'Kannada' : 'Hindi'} voice. Please read the text above.</p>}
    </div>
  );

  // ---------------------------------------------------------------- render
  if (phase === 'consent') {
    return (
      <div className="rounded-2xl bg-white border-2 border-emerald-700 p-6 space-y-4 max-w-xl mx-auto">
        <h2 className="text-2xl font-bold text-emerald-950">{t.consentTitle}</h2>
        <p className="text-lg text-gray-800">{t.consentText}</p>
        <div className="flex flex-col sm:flex-row gap-3">
          <button type="button" className={`${bigBtn} bg-emerald-800 text-white flex-1`} onClick={() => { setConsent(true); setPhase('recording'); void rec.start(); }}>{t.consentAgree}</button>
          <button type="button" className={`${bigBtn} bg-gray-100 border border-gray-300 text-gray-800`} onClick={() => setPhase('idle')}>{t.cancel}</button>
        </div>
      </div>
    );
  }

  if (phase === 'recording') {
    return (
      <div className="rounded-2xl bg-white border-2 border-red-600 p-6 space-y-5 max-w-xl mx-auto text-center" aria-live="polite">
        <p className="text-2xl font-bold text-red-700 flex items-center justify-center gap-2"><span className="w-3 h-3 rounded-full bg-red-600 animate-pulse" />{rec.state === 'paused' ? t.paused : t.recording}</p>
        <div className="flex items-end justify-center gap-1 h-20" aria-hidden>
          {rec.levels.map((l, i) => <span key={i} className="w-2 rounded bg-emerald-600" style={{ height: `${Math.round(l * 100)}%` }} />)}
        </div>
        <p className="text-4xl font-mono font-bold">{fmt(rec.seconds)}</p>
        <div className="flex flex-wrap justify-center gap-3">
          {rec.canPause && (rec.state === 'paused'
            ? <button type="button" onClick={rec.resume} className={`${bigBtn} bg-amber-400 text-gray-950`}><Play className="w-6 h-6" />{t.resume}</button>
            : <button type="button" onClick={rec.pause} className={`${bigBtn} bg-amber-100 border border-amber-400 text-amber-950`}><Pause className="w-6 h-6" />{t.pause}</button>)}
          <button type="button" onClick={rec.stop} className={`${bigBtn} bg-red-700 text-white`}><Square className="w-6 h-6" />{t.stop}</button>
          <button type="button" onClick={() => { rec.stop(); rec.reset(); setPending(null); setPhase('idle'); }} className={`${bigBtn} bg-gray-100 border border-gray-300`}><X className="w-6 h-6" />{t.cancel}</button>
        </div>
      </div>
    );
  }

  if (phase === 'review' || phase === 'uploadFailed' || phase === 'uploading') {
    return (
      <div className="rounded-2xl bg-white border-2 border-emerald-700 p-6 space-y-4 max-w-xl mx-auto">
        <p className="text-xl font-bold">{t.listenBack}</p>
        {localUrl && <audio src={localUrl} controls className="w-full" />}
        {Alert}
        {phase === 'uploading' ? (
          <p className="flex items-center gap-2 text-lg" aria-live="polite"><Loader2 className="w-6 h-6 animate-spin" />{t.uploading}</p>
        ) : (
          <div className="flex flex-col sm:flex-row gap-3">
            <button type="button" onClick={sendRecording} className={`${bigBtn} bg-emerald-800 text-white flex-1`}>{phase === 'uploadFailed' ? <RotateCcw className="w-5 h-5" /> : <Send className="w-5 h-5" />}{phase === 'uploadFailed' ? t.retry : t.sendRecording}</button>
            <button type="button" onClick={async () => { if (pending) await deletePending(pending.uploadId); setPending(null); setLocalUrl(null); rec.reset(); setPhase('idle'); void startRecording(); }} className={`${bigBtn} bg-amber-100 border border-amber-400 text-amber-950`}>{t.recordAgain}</button>
            <button type="button" onClick={async () => { if (pending) await deletePending(pending.uploadId); setPending(null); setLocalUrl(null); rec.reset(); setPhase('idle'); }} className={`${bigBtn} bg-gray-100 border border-gray-300`}>{t.cancel}</button>
          </div>
        )}
      </div>
    );
  }

  if (phase === 'working') return <p className="flex items-center justify-center gap-3 text-xl p-10" aria-live="polite"><Loader2 className="w-7 h-7 animate-spin" />{t.understanding}</p>;

  if (phase === 'typing') {
    return (
      <div className="max-w-xl mx-auto space-y-3">
        {Alert}{TypeBox}
        <button type="button" onClick={() => setPhase(session ? 'session' : 'idle')} className="text-emerald-900 underline text-lg">{t.cancel}</button>
      </div>
    );
  }

  if (phase === 'session' && session) {
    const st = session.current_state;
    const d = session.collected_data || {};
    const mf = session.missing_fields?.[0];
    const catObj = cats.find((c) => c.code === d.category);
    const village = panchayat.villages.find((v) => v.id === d.village_id);

    return (
      <div className="max-w-2xl mx-auto space-y-4">
        {Alert}
        {speakerBar}

        {st === 'SUCCESS' && (
          <div className="rounded-2xl bg-emerald-50 border-2 border-emerald-700 p-6 text-center space-y-3">
            <CheckCircle2 className="w-14 h-14 text-emerald-700 mx-auto" />
            <h2 className="text-2xl font-bold">{t.successTitle}</h2>
            <p className="text-lg">{t.ticketNumber}</p>
            <p className="text-4xl font-mono font-extrabold tracking-wide text-emerald-900 select-all">{session.ticket_id}</p>
            <p className="text-lg">{t.writeItDown}</p>
            {session.needs_review && <p className="text-base text-amber-900">{t.needsReview}</p>}
            <div className="flex flex-col sm:flex-row gap-3 justify-center pt-2">
              <Link href={`/track?ticket=${session.ticket_id}`} className={`${bigBtn} bg-emerald-800 text-white`}>{t.trackIt}</Link>
              <button type="button" onClick={resetAll} className={`${bigBtn} bg-white border-2 border-emerald-800 text-emerald-900`}>{t.newComplaint}</button>
            </div>
          </div>
        )}

        {st === 'CANCELLED' && <div className="text-center"><button type="button" onClick={resetAll} className={`${bigBtn} bg-emerald-800 text-white`}>{t.newComplaint}</button></div>}

        {st === 'LISTENING' && (
          <div className="space-y-4 text-center">
            {micOk ? <button type="button" onClick={startRecording} className={`${bigBtn} bg-emerald-700 text-white`}><Mic className="w-6 h-6" />{t.tapToSpeak}</button> : null}
            <button type="button" onClick={() => setPhase('typing')} className="block mx-auto text-emerald-900 underline text-lg"><Keyboard className="inline w-5 h-5 mr-1" />{t.typeInstead}</button>
          </div>
        )}

        {st === 'ASKING_CLARIFICATION' && (
          <div className="space-y-3">
            {mf === 'village' && (
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-3" role="group" aria-label={t.chooseVillage}>
                {panchayat.villages.map((v) => (
                  <button key={v.id} type="button" className={`${bigBtn} bg-white border-2 border-emerald-800 text-emerald-950`} onClick={() => act(() => submitClarification(session.session_token, 'village', v.id))}>{villageName(v, lang)}</button>
                ))}
              </div>
            )}
            {mf === 'category' && (
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-3" role="group" aria-label={t.chooseCategory}>
                {cats.map((c) => (
                  <button key={c.code} type="button" className={`${bigBtn} bg-white border-2 border-emerald-800 text-emerald-950`} onClick={() => act(() => submitClarification(session.session_token, 'category', c.code))}>{categoryName(c, lang)}</button>
                ))}
              </div>
            )}
            {(mf === 'landmark' || mf === 'detail') && (
              <div className="space-y-2">
                <input value={answer} onChange={(e) => setAnswer(e.target.value)} maxLength={120} placeholder={t.answer} aria-label={t.answer}
                  className="w-full rounded-xl border-2 border-gray-300 p-3 text-lg focus:border-emerald-600 outline-none" />
                <div className="flex gap-3">
                  <button type="button" disabled={answer.trim().length < 2} className={`${bigBtn} bg-emerald-800 text-white flex-1`}
                    onClick={() => { const a = answer.trim(); setAnswer(''); void act(() => mf === 'landmark' ? submitClarification(session.session_token, 'landmark', a) : sendText(session.session_token, a)); }}><Send className="w-5 h-5" />{t.send}</button>
                  {mf === 'landmark' && <button type="button" className={`${bigBtn} bg-gray-100 border border-gray-300`} onClick={() => act(() => submitClarification(session.session_token, 'landmark', '__skip__'))}>{t.skip}</button>}
                </div>
              </div>
            )}
          </div>
        )}

        {st === 'CONFIRMATION' && (
          <div className="rounded-2xl bg-white border-2 border-gray-300 p-5 space-y-4">
            <h2 className="text-xl font-bold text-emerald-950">{t.summaryTitle}</h2>
            {editing ? (
              <div className="space-y-2">
                <textarea value={draft} onChange={(e) => setDraft(e.target.value)} rows={4} maxLength={1500} className="w-full rounded-xl border-2 border-gray-300 p-3 text-lg" aria-label={t.description} />
                <button type="button" disabled={draft.trim().length < 5} className={`${bigBtn} w-full bg-emerald-800 text-white`} onClick={async () => { setEditing(false); await act(() => editDescription(session.session_token, draft)); }}>{t.saveEdit}</button>
              </div>
            ) : (
              <dl className="space-y-2 text-lg">
                <div><dt className="text-sm text-gray-600">{t.description}</dt><dd className="font-semibold bg-amber-50 border-l-4 border-amber-400 px-3 py-2 rounded">{d.cleaned_description}</dd></div>
                <div className="grid grid-cols-2 gap-3">
                  <div><dt className="text-sm text-gray-600">{t.village}</dt><dd className="font-semibold">{villageName(village, lang) || d.village_name}</dd></div>
                  <div><dt className="text-sm text-gray-600">{t.category}</dt><dd className="font-semibold">{categoryName(catObj, lang)}</dd></div>
                </div>
                {d.landmark && <div><dt className="text-sm text-gray-600">{t.landmark}</dt><dd className="font-semibold">{d.landmark}</dd></div>}
                {session.transcript && <details className="text-sm text-gray-700"><summary className="cursor-pointer">{t.yourWords}</summary><p className="mt-1 italic">{session.transcript}</p></details>}
                {session.needs_review && <p className="text-sm text-amber-900">{t.needsReview}</p>}
              </dl>
            )}
            {!editing && (
              <>
                <div className="grid sm:grid-cols-2 gap-3">
                  <label className="block text-base font-semibold">{t.yourName}<input value={name} onChange={(e) => setName(e.target.value)} maxLength={100} autoComplete="name" className="mt-1 w-full rounded-xl border-2 border-gray-300 p-3 text-lg font-normal" /></label>
                  <label className="block text-base font-semibold">{t.yourPhone}<input value={phone} onChange={(e) => setPhone(e.target.value)} inputMode="numeric" autoComplete="tel" maxLength={14} aria-describedby="ph" className="mt-1 w-full rounded-xl border-2 border-gray-300 p-3 text-lg font-normal" /><span id="ph" className="text-xs font-normal text-gray-600">{t.phoneHint}</span></label>
                </div>
                <div className="flex flex-col gap-3">
                  <button type="button" disabled={!contactOk} onClick={() => act(() => confirmComplaint(session.session_token, name.trim(), phone))} className={`${bigBtn} bg-emerald-700 text-white text-xl`}><CheckCircle2 className="w-6 h-6" />{t.confirm}</button>
                  <div className="grid grid-cols-3 gap-2">
                    <button type="button" className={`${bigBtn} min-h-12 text-base bg-amber-100 border border-amber-400 text-amber-950`} onClick={() => { setDraft(d.cleaned_description || ''); setEditing(true); }}>{t.edit}</button>
                    <button type="button" className={`${bigBtn} min-h-12 text-base bg-white border-2 border-emerald-800 text-emerald-900`} onClick={async () => { stopSpeaking(); await act(() => rerecord(session.session_token)); lastSpoken.current = ''; }}>{t.recordAgain}</button>
                    <button type="button" className={`${bigBtn} min-h-12 text-base bg-gray-100 border border-gray-300`} onClick={() => act(() => cancelSession(session.session_token))}>{t.cancel}</button>
                  </div>
                </div>
              </>
            )}
          </div>
        )}

        {st === 'TRANSCRIPTION_FAILED' && (
          <div className="rounded-2xl bg-white border-2 border-amber-500 p-5 space-y-4">
            <h2 className="text-xl font-bold text-amber-900">{t.failedTitle}</h2>
            <p className="text-lg">{t.failedBody}</p>
            <div className="grid gap-3">
              <button type="button" className={`${bigBtn} bg-emerald-800 text-white`} onClick={() => act(() => retryTranscription(session.session_token))}><RotateCcw className="w-5 h-5" />{t.retry}</button>
              <button type="button" className={`${bigBtn} bg-white border-2 border-emerald-800 text-emerald-900`} onClick={() => setPhase('typing')}><Keyboard className="w-5 h-5" />{t.typeProblem}</button>
              <button type="button" className={`${bigBtn} bg-amber-100 border border-amber-400 text-amber-950`} onClick={() => act(() => rerecord(session.session_token))}>{t.recordAgain}</button>
              <div className="rounded-xl bg-gray-50 border border-gray-200 p-3 space-y-3">
                <p className="font-semibold">{t.sendToOffice}</p>
                {!d.village_id && (
                  <div className="grid grid-cols-2 gap-2" role="group" aria-label={t.chooseVillage}>
                    {panchayat.villages.map((v) => <button key={v.id} type="button" className="min-h-12 rounded-lg border-2 border-emerald-800 bg-white font-semibold" onClick={() => act(() => submitClarification(session.session_token, 'village', v.id))}>{villageName(v, lang)}</button>)}
                  </div>
                )}
                {d.village_id && <p className="text-sm text-gray-700">{t.village}: <b>{villageName(village, lang)}</b></p>}
                <div className="grid sm:grid-cols-2 gap-2">
                  <input value={name} onChange={(e) => setName(e.target.value)} placeholder={t.yourName} aria-label={t.yourName} className="rounded-lg border-2 border-gray-300 p-3 text-lg" />
                  <input value={phone} onChange={(e) => setPhone(e.target.value)} inputMode="numeric" placeholder={t.yourPhone} aria-label={t.yourPhone} className="rounded-lg border-2 border-gray-300 p-3 text-lg" />
                </div>
                <button type="button" disabled={!contactOk || !d.village_id} className={`${bigBtn} w-full bg-emerald-700 text-white`} onClick={() => act(() => submitForReview(session.session_token, name.trim(), phone))}><Send className="w-5 h-5" />{t.sendToOffice}</button>
              </div>
            </div>
          </div>
        )}
      </div>
    );
  }

  // idle
  return (
    <div className="max-w-xl mx-auto space-y-5 text-center">
      <p className="text-xl text-gray-800">{t.howItWorks}</p>
      {Alert}
      {micOk ? (
        <>
          {MicButton}
          <p className="text-2xl font-bold text-emerald-950">{t.tapToSpeak}</p>
        </>
      ) : <p role="alert" className="rounded-xl bg-amber-50 border border-amber-300 p-3 text-lg text-amber-900">{t.micUnavailable}</p>}
      {!panchayat.stt_available && <p className="text-xs text-gray-500">Speech recognition is not configured on this server: recordings are saved and checked by an officer.</p>}
      {lockedVillage && <p className="text-sm text-gray-600">{t.village}: {villageName(lockedVillage, lang)}</p>}
      <button type="button" onClick={() => setPhase('typing')} className="inline-flex items-center gap-2 text-emerald-900 underline text-xl"><Keyboard className="w-5 h-5" />{t.typeInstead}</button>
    </div>
  );
}
