'use client';

import React, { useCallback, useEffect, useRef, useState } from 'react';
import Link from 'next/link';
import { AlertCircle, CheckCircle2, Ban, Keyboard, Loader2, Mic, Pause, Play, RotateCcw, Send, ShieldCheck, Square, Volume2, X } from 'lucide-react';
import {
  ApiError, cancelSession, changeSessionLanguage, confirmComplaint, createSession, editDescription, editField, retryTranscription,
  sendText, serverTts, submitClarification, uploadAudio,
} from '../lib/api';
import { ConversationSession, PublicPanchayat } from '../lib/types';
import { DEFAULT_AUTO, micSupported, useRecorder } from '../lib/recorder';
import { deletePending, listPending, savePending } from '../lib/pendingUploads';
import { SPEECH_LANG, UI, categoryName, villageName } from '../lib/ui';
import type { Lang } from '../lib/useLang';
import { errorCode, errorSeconds } from '../lib/errors';
import { SessionPhotos } from './SessionPhotos';

type Phase = 'idle' | 'consent' | 'recording' | 'uploading' | 'uploadFailed' | 'typing' | 'working' | 'session';
type Pending = { blob: Blob; seconds: number; uploadId: string; speechDetected?: boolean; voicedMs?: number };

// States in which the assistant is waiting for the citizen to speak.
const LISTENING_STATES = ['LISTENING', 'ASKING_CLARIFICATION', 'CONFIRMATION', 'TRANSCRIPTION_FAILED'];

const uid = () => (crypto.randomUUID ? crypto.randomUUID() : `${Date.now()}-${Math.random().toString(36).slice(2)}`);
const fmt = (s: number) => `${Math.floor(s / 60)}:${String(s % 60).padStart(2, '0')}`;

interface Props { lang: Lang; panchayat: PublicPanchayat; villageCode?: string; autoLanguage?: boolean; onLanguageDetected?: (l: Lang) => void }

export function VoiceComplaintFlow({ lang, panchayat, villageCode, autoLanguage = true, onLanguageDetected }: Props) {
  const t = UI[lang];
  const rec = useRecorder();
  const [phase, setPhase] = useState<Phase>('idle');
  const [session, setSession] = useState<ConversationSession | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [typed, setTyped] = useState('');
  const [answer, setAnswer] = useState('');
  const [draft, setDraft] = useState('');
  const [speaking, setSpeaking] = useState(false);
  const [voiceNote, setVoiceNote] = useState(false);
  const [handsFree, setHandsFree] = useState(false);
  const [lastSaid, setLastSaid] = useState<string | null>(null);
  const [pending, setPending] = useState<Pending | null>(null);
  const [localUrl, setLocalUrl] = useState<string | null>(null);

  const consent = useRef(false);
  const handsFreeRef = useRef(false);
  const silentRounds = useRef(0);
  const lastSpoken = useRef('');
  const audioEl = useRef<HTMLAudioElement | null>(null);
  const sessionRef = useRef<ConversationSession | null>(null);
  const micOk = typeof window !== 'undefined' ? micSupported() : true;

  // Text shown for an error. Same decisions as before (network, 410, backend message); known backend codes are shown in the citizen's language.
  const friendly = useCallback((e: unknown) => {
    if (!(e instanceof ApiError)) return t.genericError;
    if (e.status === 0) return t.network;
    if (e.status === 410) return t.sessionExpired;
    const c = errorCode(e);
    if (c === 'SESSION_NOT_FOUND') return t.errSessionNotFound;
    if (c === 'RATE_LIMITED') return t.errRateLimited.replace('{s}', String(errorSeconds(e) ?? 60));
    if (c === 'AUDIO_TOO_LARGE') return t.errAudioTooLarge;
    if (c === 'AUDIO_UNSUPPORTED') return t.errAudioUnsupported;
    return e.message;
  }, [t]);
  const setHands = useCallback((v: boolean) => { handsFreeRef.current = v; setHandsFree(v); }, []);
  const applySession = useCallback((s: ConversationSession) => {
    sessionRef.current = s;
    setSession(s);
    if (['SUCCESS', 'CANCELLED'].includes(s.current_state)) setHands(false);
  }, [setHands]);

  // ---------------------------------------------------------------- the assistant speaks; the promise resolves when it has finished
  const speak = useCallback(async (text: string, language: Lang = lang): Promise<void> => {
    if (!text) return;
    setVoiceNote(false);
    const waitFor = Math.min(9000, 1200 + text.length * 55);   // used when no voice is available, so the loop never stalls
    const s = sessionRef.current;
    if (s && language !== 'en') {
      try {
        const r = await serverTts(s.session_token, text, language);
        if (r.provider !== 'browser' && r.audio_base64) {
          audioEl.current?.pause();
          const a = new Audio(`data:${r.mime_type};base64,${r.audio_base64}`);
          audioEl.current = a;
          setSpeaking(true);
          await new Promise<void>((resolve) => {
            a.onended = () => resolve();
            a.onerror = () => resolve();
            a.play().catch(() => resolve());
          });
          setSpeaking(false);
          return;
        }
      } catch { /* use the phone's own voice */ }
    }
    if (typeof speechSynthesis === 'undefined') { setVoiceNote(true); await new Promise((r) => setTimeout(r, waitFor)); return; }
    speechSynthesis.cancel();
    const u = new SpeechSynthesisUtterance(text);
    u.lang = SPEECH_LANG[language];
    const voice = speechSynthesis.getVoices().find((v) => v.lang.toLowerCase().startsWith(language));
    if (voice) u.voice = voice;
    else if (language !== 'en') { setVoiceNote(true); }
    setSpeaking(true);
    await new Promise<void>((resolve) => {
      let done = false;
      const finish = () => { if (!done) { done = true; resolve(); } };
      u.onend = finish;
      u.onerror = finish;
      setTimeout(finish, voice || language === 'en' ? 45000 : waitFor);   // no voice for this language: do not wait for an event that never comes
      speechSynthesis.speak(u);
    });
    setSpeaking(false);
  }, [lang]);
  const speakRef = useRef(speak);
  useEffect(() => { speakRef.current = speak; }, [speak]);   // latest function kept in the ref outside render
  const speakSession = useCallback(async (s: ConversationSession) => {   // greetings are spoken once per language, one after another
    const segs = s.speech_segments ?? [];
    if (segs.length > 0) { for (const g of segs) await speakRef.current(g.text, g.language as Lang); return; }
    await speakRef.current(s.system_response ?? '', (s.language as Lang) || lang);
  }, [lang]);
  const speakSessionRef = useRef(speakSession);
  useEffect(() => { speakSessionRef.current = speakSession; }, [speakSession]);   // latest function kept in the ref outside render

  const stopSpeaking = () => { if (typeof speechSynthesis !== 'undefined') speechSynthesis.cancel(); audioEl.current?.pause(); setSpeaking(false); };

  // ---------------------------------------------------------------- hands-free loop: assistant speaks -> microphone opens by itself
  const listen = useCallback(async () => {
    if (!handsFreeRef.current) return;
    setError(null);
    setPhase('recording');
    await rec.start(DEFAULT_AUTO);
  }, [rec]);
  const listenRef = useRef(listen);
  useEffect(() => { listenRef.current = listen; }, [listen]);   // latest function kept in the ref outside render

  useEffect(() => {
    const s = session;
    const text = s?.system_response;
    if (!s || !text || phase !== 'session' || text === lastSpoken.current) return;
    lastSpoken.current = text;
    let cancelled = false;
    (async () => {
      await speakSessionRef.current(s);
      if (cancelled || !handsFreeRef.current || !LISTENING_STATES.includes(s.current_state)) return;
      await listenRef.current();
    })();
    return () => { cancelled = true; };
  }, [session, phase]);

  useEffect(() => () => { if (typeof speechSynthesis !== 'undefined') speechSynthesis.cancel(); }, []);

  // ---------------------------------------------------------------- recording finished
  const upload = useCallback(async (p: Pending) => {
    setPhase('uploading');
    setError(null);
    try {
      let s = sessionRef.current;
      if (!s) { s = await createSession(autoLanguage ? 'auto' : lang, villageCode, 'WEB_VOICE', lang); applySession(s); }
      await savePending({ id: p.uploadId, sessionToken: s.session_token, blob: p.blob, seconds: p.seconds, savedAt: Date.now() });
      for (let attempt = 1; ; attempt += 1) {   // automatic retry with backoff; the same upload id never creates a duplicate
        try {
          const next = await uploadAudio({ sessionToken: s.session_token, blob: p.blob, durationSeconds: p.seconds, clientUploadId: p.uploadId, consent: true, speechDetected: p.speechDetected, voicedMs: p.voicedMs });
          await deletePending(p.uploadId);
          setLastSaid(next.transcript ?? null);
          setPending(null); setLocalUrl(null); rec.reset();
          silentRounds.current = 0;
          applySession(next);
          setPhase('session');
          return;
        } catch (e) {
          if (!(e instanceof ApiError) || e.status !== 0 || attempt >= 3) throw e;
          await new Promise((r) => setTimeout(r, 1500 * attempt));
        }
      }
    } catch (e) {
      setPending(p);
      setLocalUrl((u) => u ?? URL.createObjectURL(p.blob));
      setError(`${t.uploadFailed} (${friendly(e)})`);
      setPhase('uploadFailed');
    }
  // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [lang, villageCode, t, friendly]);

  useEffect(() => {
    if (rec.state !== 'stopped' || !rec.result) return;
    const res = rec.result;
    const gotSpeech = res.reason === 'manual' || res.heardSpeech;
    if (!gotSpeech) {   // nothing was said: remind twice by voice, then pause (the conversation is kept; nothing is filed)
      rec.reset();
      silentRounds.current += 1;
      setPhase('session');
      if (silentRounds.current >= 3) {
        setHands(false); setError(null);
        void speakRef.current(t.pausedMsg, (sessionRef.current?.language as Lang) || lang);
      } else {
        const reminder = silentRounds.current === 1 ? t.remind1 : t.remind2;
        void (async () => { await speakRef.current(reminder, (sessionRef.current?.language as Lang) || lang); await listenRef.current(); })();
      }
      return;
    }
    void upload({ blob: res.blob, seconds: res.seconds, uploadId: uid(), speechDetected: true, voicedMs: res.voicedMs });
  // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [rec.state, rec.result]);

  useEffect(() => () => { if (localUrl) URL.revokeObjectURL(localUrl); }, [localUrl]);

  useEffect(() => {   // a recording saved on this device but never sent (network drop, page reload)
    listPending().then((items) => {
      const p = items.sort((a, b) => b.savedAt - a.savedAt)[0];
      if (p) { setPending({ blob: p.blob, seconds: p.seconds, uploadId: p.id }); setLocalUrl(URL.createObjectURL(p.blob)); setPhase('uploadFailed'); }
    });
  }, []);

  useEffect(() => {
    if (rec.error && ['recording', 'consent'].includes(phase)) { setHands(false); setPhase(sessionRef.current ? 'session' : 'idle'); setError(rec.error === 'denied' ? t.micDenied : t.micUnavailable); }
  }, [rec.error, phase, t.micDenied, t.micUnavailable, setHands]);

  // ---------------------------------------------------------------- starting
  async function onMicTap() {
    setError(null);
    if (!consent.current) { setPhase('consent'); void speak(t.spokenConsent); return; }
    await startConversation();
  }

  async function startConversation() {
    stopSpeaking();
    consent.current = true;
    setHands(true);
    silentRounds.current = 0;
    lastSpoken.current = '';
    setPhase('working');
    try {
      applySession(await createSession(autoLanguage ? 'auto' : lang, villageCode, 'WEB_VOICE', lang));
      setPhase('session');
    } catch (e) { setHands(false); setError(friendly(e)); setPhase('idle'); }
  }

  async function resumeTalking() {   // after a pause or two silent rounds
    silentRounds.current = 0;
    setHands(true);
    setError(null);
    stopSpeaking();
    setPhase('recording');
    await rec.start(DEFAULT_AUTO);
  }

  // ---------------------------------------------------------------- explicit actions (optional extras for people who can read)
  async function act(fn: () => Promise<ConversationSession>) {
    setError(null);
    stopSpeaking();
    setPhase('working');
    try { applySession(await fn()); setPhase('session'); } catch (e) {
      if (e instanceof ApiError && e.status === 410) { resetAll(); setError(t.sessionExpired); return; }   // paused too long: begin a fresh conversation
      setError(friendly(e)); setPhase('session');
    }
  }

  useEffect(() => {   // an explicit language choice overrides automatic detection for this conversation
    const s = sessionRef.current;
    if (!autoLanguage && s && (s.language !== lang || s.language_mode === 'auto') && !['SUCCESS', 'CANCELLED'].includes(s.current_state)) {
      changeSessionLanguage(s.session_token, lang).then((n) => { lastSpoken.current = ''; applySession(n); }).catch(() => undefined);
    }
  }, [lang, autoLanguage, applySession]);

  useEffect(() => {   // automatic detection drives the page language (text on screen follows what the citizen speaks)
    if (autoLanguage && session?.language_mode === 'auto' && session.language_detected && session.language !== lang) onLanguageDetected?.(session.language as Lang);
  }, [session?.language, session?.language_detected, session?.language_mode, autoLanguage, lang, onLanguageDetected]);

  // Keep the newest line of the conversation in view (display only).
  const endRef = useRef<HTMLDivElement | null>(null);
  const turnCount = session?.turns?.length ?? 0;
  useEffect(() => {
    const reduce = typeof window !== 'undefined' && window.matchMedia?.('(prefers-reduced-motion: reduce)').matches;
    endRef.current?.scrollIntoView({ block: 'nearest', behavior: reduce ? 'auto' : 'smooth' });
  }, [turnCount, lastSaid, session?.system_response]);

  function resetAll() {
    stopSpeaking(); rec.reset(); sessionRef.current = null; setSession(null); setPending(null); setLocalUrl(null);
    setPhase('idle'); setError(null); setTyped(''); setAnswer(''); setLastSaid(null); setHands(false); lastSpoken.current = '';
  }

  const cats = panchayat.categories;
  const d = session?.collected_data || {};
  const mf = session?.missing_fields?.[0];
  const st = session?.current_state;
  const village = panchayat.villages.find((v) => v.id === d.village_id);
  const btn = 'min-h-14 px-5 rounded-gs text-lg font-bold inline-flex items-center justify-center gap-2 transition-all duration-150 active:scale-[0.97] disabled:opacity-50';
  const solid = `${btn} bg-primary text-primary-ink`;
  const outline = `${btn} bg-surface border-2 border-primary text-primary`;
  const quiet = `${btn} bg-surface border-2 border-ink/40 text-ink`;
  const soft = `${btn} bg-accent text-ink border-2 border-ink/30`;
  const field = 'w-full rounded-gs border-2 border-ink/40 bg-surface p-3 text-lg text-ink';
  const noVoice = t.noVoiceNote.replace('{lang}', lang === 'kn' ? 'ಕನ್ನಡ' : 'हिंदी');

  const Alert = error ? <div role="alert" className="flex gap-2 items-start rounded-gs bg-surface border-2 border-danger text-danger p-3 text-base font-semibold"><AlertCircle className="w-6 h-6 shrink-0" aria-hidden="true" /><span>{error}</span></div> : null;

  // The recording notice is always on screen (never removed).
  const consentNotice = (
    <aside className="flex gap-3 items-start rounded-gs border-2 border-ink/30 bg-surface p-3 text-left" aria-label={t.consentBadge}>
      <ShieldCheck className="w-6 h-6 shrink-0 text-primary mt-0.5" aria-hidden="true" />
      <p className="text-base"><span className="font-bold">{t.consentTitle}. </span>{t.consentText}</p>
    </aside>
  );

  // One state for the microphone panel: ready, listening, paused, speaking, processing, error.
  const uiState: 'error' | 'listening' | 'paused' | 'processing' | 'speaking' | 'ready' =
    error ? 'error'
      : phase === 'recording' ? (rec.state === 'paused' ? 'paused' : 'listening')
        : (phase === 'working' || phase === 'uploading') ? 'processing'
          : speaking ? 'speaking' : 'ready';
  const stateLabel = { error: t.stateError, listening: t.listening, paused: t.paused, processing: phase === 'uploading' ? t.uploading : t.thinking, speaking: t.stateSpeaking, ready: t.stateReady }[uiState];
  const StateIcon = uiState === 'error' ? AlertCircle : uiState === 'processing' ? Loader2 : uiState === 'speaking' ? Volume2 : Mic;
  const ringTone = uiState === 'error' ? 'border-danger' : uiState === 'listening' ? 'border-danger' : 'border-accent';
  const micCircle = (extra = '') => `flex flex-col items-center justify-center rounded-full bg-primary text-primary-ink shadow-xl border-8 ${ringTone} ${extra}`;

  // ---------------------------------------------------------------- the conversation as text, oldest first, newest at the bottom
  type Line = { key: string; role: 'assistant' | 'citizen'; text: string; language: string };
  const lines: Line[] = (session?.turns && session.turns.length > 0)
    ? session.turns.map((x) => ({ key: `t${x.seq}`, role: x.role, text: x.text, language: x.language }))
    : [
      ...(session?.system_response ? [{ key: 'a-last', role: 'assistant' as const, text: session.system_response, language: session.language }] : []),
      ...(lastSaid ? [{ key: 'c-last', role: 'citizen' as const, text: lastSaid, language: session?.language ?? lang }] : []),
    ];
  let lastAssistant = -1;
  lines.forEach((l, i) => { if (l.role === 'assistant') lastAssistant = i; });

  const transcript = (
    <section aria-label={t.transcriptTitle} className="rounded-gs border-2 border-ink/30 bg-surface">
      <h2 className="px-4 pt-3 text-base font-bold text-primary">{t.transcriptTitle}</h2>
      <div role="log" aria-live="polite" className="max-h-[42vh] overflow-y-auto px-3 py-3 space-y-3">
        {lines.length === 0 && <p className="text-lg text-ink/80 px-1">{t.transcriptEmpty}</p>}
        {lines.map((l, i) => l.role === 'assistant' ? (
          <div key={l.key} className="flex gap-2 items-start">
            <div className="w-10 h-10 shrink-0 rounded-full bg-primary text-primary-ink flex items-center justify-center font-bold" aria-hidden="true">G</div>
            <div className="rounded-gs rounded-tl-sm bg-background border-2 border-primary p-3 space-y-2 max-w-[90%]">
              <p className="text-sm font-semibold text-primary">{t.assistant}</p>
              <p lang={l.language} className="text-xl leading-relaxed">{l.text}</p>
              {i === lastAssistant && session && (
                <>
                  <button type="button" onClick={() => (speaking ? stopSpeaking() : void speakSession(session))} className="inline-flex items-center gap-2 min-h-12 px-4 rounded-gs bg-accent border-2 border-ink/30 text-ink font-semibold">
                    {speaking ? <Pause className="w-5 h-5" aria-hidden="true" /> : <Volume2 className="w-5 h-5" aria-hidden="true" />}{speaking ? t.stopReading : t.repeat}
                  </button>
                  {voiceNote && <p className="text-base font-semibold">{noVoice}</p>}
                </>
              )}
            </div>
          </div>
        ) : (
          <div key={l.key} className="flex justify-end">
            <div className="rounded-gs rounded-tr-sm bg-accent/50 border-2 border-ink/30 p-3 max-w-[90%]">
              <p className="text-sm font-semibold">{t.you}</p>
              <p lang={l.language} className="text-lg">{l.text}</p>
            </div>
          </div>
        ))}
        <div ref={endRef} />
      </div>
    </section>
  );

  // ---------------------------------------------------------------- screens
  if (phase === 'consent') {
    return (
      <div className="rounded-gs bg-surface border-2 border-primary p-6 space-y-5 max-w-xl mx-auto shadow-sm">
        <h2 className="text-2xl font-bold text-primary flex items-center gap-2"><ShieldCheck className="w-7 h-7" aria-hidden="true" />{t.consentTitle}</h2>
        <p className="text-lg">{t.consentText}</p>
        <div className="flex flex-col sm:flex-row gap-3">
          <button type="button" className={`${solid} flex-1 text-xl`} onClick={startConversation}><Mic className="w-6 h-6" aria-hidden="true" />{t.consentAgree}</button>
          <button type="button" className={quiet} onClick={() => { stopSpeaking(); setPhase('idle'); }}>{t.cancel}</button>
        </div>
      </div>
    );
  }

  if (phase === 'idle' && !session) {
    return (
      <div className="max-w-xl mx-auto space-y-5 text-center">
        <p className="text-xl">{t.startTalking}</p>
        {Alert}
        {micOk ? (
          <button type="button" onClick={onMicTap} aria-label={t.tapToSpeak} className={`${micCircle('w-48 h-48 sm:w-56 sm:h-56 mx-auto active:scale-95 transition-transform')}`}>
            <Mic className="w-24 h-24" aria-hidden="true" />
          </button>
        ) : <p role="alert" className="rounded-gs bg-surface border-2 border-ink/50 p-3 text-lg">{t.micUnavailable}</p>}
        <p className="text-2xl font-bold text-primary">{t.tapToSpeak}</p>
        <p className="text-lg font-semibold" aria-live="polite">{stateLabel}</p>
        {consentNotice}
        {!panchayat.stt_available && <p className="text-base">{t.sttNotConfigured}</p>}
        {transcript}
        <button type="button" onClick={() => setPhase('typing')} className="inline-flex items-center gap-2 min-h-12 text-primary underline text-lg"><Keyboard className="w-5 h-5" aria-hidden="true" />{t.typeInstead}</button>
      </div>
    );
  }

  if (phase === 'typing') {
    return (
      <div className="max-w-xl mx-auto space-y-3">
        {Alert}
        <textarea value={typed} onChange={(e) => setTyped(e.target.value)} rows={4} maxLength={1500} placeholder={t.typeHere} aria-label={t.typeHere} className={field} />
        <button type="button" disabled={typed.trim().length < 3} className={`${solid} w-full`}
          onClick={async () => {
            setHands(true); lastSpoken.current = '';
            setPhase('working');
            try {
              let s = sessionRef.current;
              if (!s) { s = await createSession(autoLanguage ? 'auto' : lang, villageCode, 'WEB_VOICE', lang); }
              applySession(await sendText(s.session_token, typed.trim()));
              setTyped(''); setPhase('session');
            } catch (e) { setError(friendly(e)); setPhase('typing'); }
          }}><Send className="w-5 h-5" aria-hidden="true" />{t.send}</button>
        <button type="button" onClick={() => setPhase(session ? 'session' : 'idle')} className="min-h-12 text-primary underline text-lg">{t.cancel}</button>
        {consentNotice}
      </div>
    );
  }

  if (phase === 'uploadFailed' && pending) {
    return (
      <div className="rounded-gs bg-surface border-2 border-danger p-6 space-y-4 max-w-xl mx-auto">
        {Alert}
        {localUrl && <audio src={localUrl} controls className="w-full" />}
        <div className="flex flex-col sm:flex-row gap-3">
          <button type="button" onClick={() => upload(pending)} className={`${solid} flex-1`}><RotateCcw className="w-5 h-5" aria-hidden="true" />{t.retry}</button>
          <button type="button" onClick={async () => { await deletePending(pending.uploadId); setPending(null); setLocalUrl(null); setPhase(session ? 'session' : 'idle'); }} className={quiet}>{t.cancel}</button>
        </div>
      </div>
    );
  }

  // ---------------------------------------------------------------- conversation
  const waitingForTap = phase === 'session' && !!session && LISTENING_STATES.includes(session.current_state) && !handsFree && !speaking;
  return (
    <div className="max-w-2xl mx-auto space-y-4">
      {Alert}

      {transcript}

      {/* ---- microphone panel: the main element of the page, always shows the current state in words and an icon */}
      {st !== 'SUCCESS' && st !== 'CANCELLED' && (
        <section className="rounded-gs bg-surface border-2 border-primary p-5 text-center space-y-3" aria-label={stateLabel}>
          {waitingForTap ? (
            <button type="button" onClick={resumeTalking} aria-label={t.tapToTalk} className={micCircle('w-40 h-40 mx-auto active:scale-95 transition-transform')}>
              <Mic className="w-20 h-20" aria-hidden="true" />
            </button>
          ) : (
            <div className={micCircle('w-40 h-40 mx-auto')} aria-hidden="true">
              <StateIcon className={`w-20 h-20 ${uiState === 'processing' ? 'animate-spin' : uiState === 'listening' || uiState === 'speaking' ? 'animate-pulse' : ''}`} />
            </div>
          )}
          <p className="text-2xl font-bold flex items-center justify-center gap-2" aria-live="polite">
            {uiState === 'listening' && <span className="w-3 h-3 rounded-full bg-danger animate-pulse" aria-hidden="true" />}{waitingForTap ? t.tapToTalk : stateLabel}
          </p>

          {phase === 'recording' && (
            <>
              <div className="flex items-end justify-center gap-1 h-14" aria-hidden="true">
                {rec.levels.map((l, i) => <span key={i} className="w-2 rounded bg-primary transition-[height] duration-75" style={{ height: `${Math.round(l * 100)}%` }} />)}
              </div>
              <p className="text-2xl font-mono font-bold">{fmt(rec.seconds)}</p>
              <div className="flex flex-wrap justify-center gap-3">
                <button type="button" onClick={rec.stop} className={`${btn} bg-danger text-white`}><Square className="w-6 h-6" aria-hidden="true" />{t.doneSpeaking}</button>
                {rec.canPause && (rec.state === 'paused'
                  ? <button type="button" onClick={rec.resume} className={soft}><Play className="w-6 h-6" aria-hidden="true" />{t.resume}</button>
                  : <button type="button" onClick={rec.pause} className={soft}><Pause className="w-6 h-6" aria-hidden="true" />{t.pause}</button>)}
                <button type="button" onClick={() => { setHands(false); rec.stop(); rec.reset(); setPhase('session'); }} className={quiet}><X className="w-6 h-6" aria-hidden="true" />{t.cancel}</button>
              </div>
            </>
          )}
        </section>
      )}

      {/* ---- read-back card with optional Yes / No buttons (a spoken yes or no works too) */}
      {phase === 'session' && session && st === 'CONFIRMATION' && (
        <div className="rounded-gs bg-surface border-2 border-ink/40 p-5 space-y-4">
          <h2 className="text-xl font-bold text-primary">{t.summaryTitle}</h2>
          <dl className="space-y-2 text-lg">
            <div><dt className="text-sm">{t.description}</dt><dd className="font-semibold bg-accent/40 border-l-4 border-primary px-3 py-2 rounded">{d.cleaned_description}</dd></div>
            <div className="grid grid-cols-2 gap-3">
              <div><dt className="text-sm">{t.village}</dt><dd className="font-semibold">{villageName(village, lang) || d.village_name}</dd></div>
              <div><dt className="text-sm">{t.departmentLabel}</dt><dd className="font-semibold">{d.department_name || categoryName(cats.find((c) => c.code === d.category), lang)}</dd></div>
            </div>
            {d.landmark && <div><dt className="text-sm">{t.landmark}</dt><dd className="font-semibold">{d.landmark}</dd></div>}
            {session.needs_review && <p className="text-base font-semibold">{t.needsReview}</p>}
          </dl>
          <div className="grid grid-cols-2 gap-3">
            <button type="button" onClick={() => act(() => confirmComplaint(session.session_token))} className={`${solid} text-xl`}><CheckCircle2 className="w-6 h-6" aria-hidden="true" />{t.yes}</button>
            <button type="button" onClick={() => act(() => sendText(session.session_token, 'no'))} className={`${outline} text-xl`}>{t.no}</button>
          </div>
        </div>
      )}

      {phase === 'session' && st === 'TRANSCRIPTION_FAILED' && (
        <button type="button" className={`${outline} w-full`} onClick={() => act(() => retryTranscription(session!.session_token))}><RotateCcw className="w-5 h-5" aria-hidden="true" />{t.retry}</button>
      )}

      {st === 'SUCCESS' && session && (
        <div className="rounded-gs bg-surface border-2 border-primary p-6 text-center space-y-3">
          <CheckCircle2 className="w-14 h-14 text-primary mx-auto" aria-hidden="true" />
          <h2 className="text-2xl font-bold">{t.successTitle}</h2>
          <p className="text-lg">{t.ticketNumber}</p>
          <p className="text-4xl font-mono font-extrabold tracking-wide text-primary select-all break-all">{session.ticket_id}</p>
          <p className="text-lg">{t.writeItDown}</p>
          {session.needs_review && <p className="text-base font-semibold">{t.needsReview}</p>}
          <div className="flex flex-col sm:flex-row gap-3 justify-center pt-2">
            <Link href={`/track?ticket=${session.ticket_id}`} className={solid}>{t.trackIt}</Link>
            <button type="button" onClick={resetAll} className={outline}>{t.newComplaint}</button>
          </div>
        </div>
      )}
      {st === 'CANCELLED' && (
        <div className="rounded-gs bg-surface border-2 border-ink/40 p-6 text-center space-y-3">
          <Ban className="w-12 h-12 mx-auto text-ink" aria-hidden="true" />
          <h2 className="text-2xl font-bold">{t.cancelledTitle}</h2>
          <button type="button" onClick={resetAll} className={solid}>{t.newComplaint}</button>
        </div>
      )}

      {/* ---- optional extras: everything can be done by voice alone */}
      {phase === 'session' && session && !['SUCCESS', 'CANCELLED'].includes(session.current_state) && (
        <details className="rounded-gs border-2 border-ink/30 bg-surface p-3">
          <summary className="cursor-pointer min-h-12 flex items-center font-semibold text-lg">{t.otherWays}</summary>
          <div className="space-y-3 pt-3">
            {mf === 'village' && (
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-2" role="group" aria-label={t.chooseVillage}>
                {panchayat.villages.map((v) => <button key={v.id} type="button" className={`${outline} min-h-12`} onClick={() => act(() => submitClarification(session.session_token, 'village', v.id))}>{villageName(v, lang)}</button>)}
              </div>
            )}
            {mf === 'category' && (
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-2" role="group" aria-label={t.chooseCategory}>
                {cats.map((c) => <button key={c.code} type="button" className={`${outline} min-h-12`} onClick={() => act(() => submitClarification(session.session_token, 'category', c.code))}>{categoryName(c, lang)}</button>)}
              </div>
            )}
            {['landmark', 'detail', 'name', 'phone'].includes(mf ?? '') && (
              <div className="space-y-2">
                <input value={answer} onChange={(e) => setAnswer(e.target.value)} maxLength={mf === 'phone' ? 14 : 120} inputMode={mf === 'phone' ? 'numeric' : 'text'}
                  placeholder={mf === 'name' ? t.nameQ : mf === 'phone' ? t.phoneQ : t.answer} aria-label={t.answer} className={field} />
                <div className="flex gap-2">
                  <button type="button" disabled={answer.trim().length < 2} className={`${solid} min-h-12 flex-1`}
                    onClick={() => { const a = answer.trim(); setAnswer(''); void act(() => mf === 'detail' ? sendText(session.session_token, a) : submitClarification(session.session_token, mf!, a)); }}><Send className="w-5 h-5" aria-hidden="true" />{t.send}</button>
                  {mf === 'landmark' && <button type="button" className={`${quiet} min-h-12`} onClick={() => act(() => submitClarification(session.session_token, 'landmark', '__skip__'))}>{t.skip}</button>}
                  {mf === 'phone' && <button type="button" className={`${quiet} min-h-12`} onClick={() => act(() => submitClarification(session.session_token, 'phone', '__skip__'))}>{t.skipPhone}</button>}
                </div>
              </div>
            )}
            {st === 'CONFIRMATION' && (
              <div className="space-y-2">
                <p className="text-base font-semibold">{t.changeWhich}</p>
                <div className="flex flex-wrap gap-2">
                  {([['description', t.editProblem], ['village', t.editVillage], ['landmark', t.editLandmark], ['name', t.editName], ['phone', t.editNumber]] as const).map(([f, label]) => (
                    <button key={f} type="button" className={`${outline} min-h-12 px-4 text-base`} onClick={() => act(() => editField(session.session_token, f))}>{label}</button>
                  ))}
                </div>
                <textarea value={draft} onChange={(e) => setDraft(e.target.value)} rows={3} maxLength={1500} placeholder={d.cleaned_description} aria-label={t.description} className={field} />
                <button type="button" disabled={draft.trim().length < 5} className={`${soft} min-h-12 w-full`} onClick={async () => { const x = draft; setDraft(''); await act(() => editDescription(session.session_token, x)); }}>{t.saveEdit}</button>
              </div>
            )}
            <SessionPhotos sessionToken={session.session_token} lang={lang} />
            <button type="button" onClick={() => setPhase('typing')} className="inline-flex items-center gap-2 min-h-12 text-primary underline text-lg"><Keyboard className="w-5 h-5" aria-hidden="true" />{t.typeInstead}</button>
          </div>
        </details>
      )}

      {phase === 'session' && session && !['SUCCESS', 'CANCELLED'].includes(session.current_state) && (
        <div className="text-center"><button type="button" onClick={() => { stopSpeaking(); setHands(false); void act(() => cancelSession(session.session_token)); }} className="min-h-12 px-4 text-ink underline text-lg">{t.cancel}</button></div>
      )}

      {consentNotice}
    </div>
  );
}
