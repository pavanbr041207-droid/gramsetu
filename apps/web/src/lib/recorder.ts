'use client';
import { useCallback, useEffect, useRef, useState } from 'react';
import { VoiceActivityDetector, rmsDb } from './vad';

export type RecState = 'idle' | 'recording' | 'paused' | 'stopped';
export type RecError = 'unsupported' | 'denied' | 'failed' | null;
export type StopReason = 'manual' | 'silence' | 'no_speech' | 'limit' | null;
export const MAX_SECONDS = 60;

/** Hands-free listening: the recording stops by itself once the citizen has spoken and then paused. */
export interface AutoOptions { silenceMs: number; noSpeechMs: number; maxSeconds: number }
export const DEFAULT_AUTO: AutoOptions = { silenceMs: 2000, noSpeechMs: 8000, maxSeconds: MAX_SECONDS };
const SLOW_SPEAKER_SILENCE_MS = 3500;   // until about 3 s of speech has been heard, allow longer pauses (slow or hesitant speakers)

function pickMime(): string | undefined {
  if (typeof MediaRecorder === 'undefined') return undefined;
  return ['audio/webm;codecs=opus', 'audio/webm', 'audio/ogg;codecs=opus', 'audio/mp4'].find((m) => MediaRecorder.isTypeSupported(m));
}

export function micSupported(): boolean {
  return typeof navigator !== 'undefined' && !!navigator.mediaDevices?.getUserMedia && typeof MediaRecorder !== 'undefined';
}

export interface RecResult { blob: Blob; seconds: number; heardSpeech: boolean; voicedMs: number; reason: StopReason }

/** MediaRecorder wrapper: start (manual or hands-free), pause/resume, stop, live level bars and elapsed time.
 *  Speech/silence is judged on the loudness of the speech band (150-3800 Hz) against the room's noise level (see vad.ts).
 *  The recording itself is the original microphone signal; audio is never discarded by this hook. */
export function useRecorder() {
  const [state, setState] = useState<RecState>('idle');
  const [error, setError] = useState<RecError>(null);
  const [seconds, setSeconds] = useState(0);
  const [levels, setLevels] = useState<number[]>(Array(24).fill(0.05));
  const [result, setResult] = useState<RecResult | null>(null);

  const rec = useRef<MediaRecorder | null>(null);
  const chunks = useRef<Blob[]>([]);
  const stream = useRef<MediaStream | null>(null);
  const ctx = useRef<AudioContext | null>(null);
  const vadAnalyser = useRef<AnalyserNode | null>(null);
  const vizAnalyser = useRef<AnalyserNode | null>(null);
  const raf = useRef<number | null>(null);
  const timer = useRef<ReturnType<typeof setInterval> | null>(null);
  const elapsed = useRef(0);
  const auto = useRef<AutoOptions | null>(null);
  const reason = useRef<StopReason>(null);
  const vad = useRef<VoiceActivityDetector>(new VoiceActivityDetector());
  const startedAt = useRef(0);
  const paused = useRef(false);

  const cleanup = useCallback(() => {
    if (raf.current) cancelAnimationFrame(raf.current);
    if (timer.current) clearInterval(timer.current);
    stream.current?.getTracks().forEach((t) => t.stop());
    ctx.current?.close().catch(() => undefined);
    raf.current = timer.current = null;
    stream.current = null;
    ctx.current = null;
  }, []);

  useEffect(() => cleanup, [cleanup]);

  const stopWith = useCallback((why: StopReason) => {
    reason.current = reason.current ?? why;
    if (rec.current && rec.current.state !== 'inactive') rec.current.stop();
  }, []);

  const loop = useCallback(() => {
    const a = vadAnalyser.current;
    const z = vizAnalyser.current;
    if (!a || !z) return;
    const wave = new Float32Array(a.fftSize);
    const bars = new Uint8Array(z.frequencyBinCount);
    const tick = () => {
      a.getFloatTimeDomainData(wave);
      z.getByteFrequencyData(bars);
      const step = Math.floor(bars.length / 24) || 1;
      setLevels(Array.from({ length: 24 }, (_, i) => Math.max(0.05, bars[i * step] / 255)));
      const now = performance.now();
      const opts = auto.current;
      if (!paused.current) {
        const v = vad.current;
        v.process(rmsDb(wave), now);
        if (opts) {
          const patience = v.voicedMs < 3000 ? Math.max(opts.silenceMs, SLOW_SPEAKER_SILENCE_MS) : opts.silenceMs;
          if (v.heard && !v.speaking && now - v.lastVoiceAt > patience) stopWith('silence');
          else if (!v.heard && now - startedAt.current > opts.noSpeechMs) stopWith('no_speech');
        }
      }
      raf.current = requestAnimationFrame(tick);
    };
    tick();
  }, [stopWith]);

  const startTimer = useCallback((limit: number) => {
    timer.current = setInterval(() => {
      elapsed.current += 1;
      setSeconds(elapsed.current);
      if (elapsed.current >= limit) stopWith('limit');
    }, 1000);
  }, [stopWith]);

  const stop = useCallback(() => stopWith('manual'), [stopWith]);

  const start = useCallback(async (autoOpts?: AutoOptions) => {
    setError(null);
    setResult(null);
    if (!micSupported()) { setError('unsupported'); return; }
    try {
      stream.current = await navigator.mediaDevices.getUserMedia({
        audio: { echoCancellation: true, noiseSuppression: true, autoGainControl: true, channelCount: 1 },   // the browser's own noise cancellation
      });
    } catch (e) {
      setError((e as DOMException).name === 'NotAllowedError' ? 'denied' : 'failed');
      return;
    }
    try {
      const mime = pickMime();
      const r = new MediaRecorder(stream.current, mime ? { mimeType: mime } : undefined);
      chunks.current = [];
      elapsed.current = 0;
      auto.current = autoOpts ?? null;
      reason.current = null;
      vad.current = new VoiceActivityDetector();
      paused.current = false;
      startedAt.current = performance.now();
      setSeconds(0);
      r.ondataavailable = (e) => { if (e.data.size) chunks.current.push(e.data); };
      r.onstop = () => {
        const blob = new Blob(chunks.current, { type: r.mimeType || mime || 'audio/webm' });
        cleanup();
        setResult({ blob, seconds: elapsed.current, heardSpeech: vad.current.heard || !auto.current, voicedMs: Math.round(vad.current.voicedMs), reason: reason.current });
        setState('stopped');
      };
      const AC = window.AudioContext || (window as unknown as { webkitAudioContext: typeof AudioContext }).webkitAudioContext;
      ctx.current = new AC();
      if (ctx.current.state === 'suspended') await ctx.current.resume().catch(() => undefined);
      const src = ctx.current.createMediaStreamSource(stream.current);
      const hp = ctx.current.createBiquadFilter();
      hp.type = 'highpass'; hp.frequency.value = 150;      // rumble, wind, table knocks
      const lp = ctx.current.createBiquadFilter();
      lp.type = 'lowpass'; lp.frequency.value = 3800;      // hiss and fan noise above the speech band
      vadAnalyser.current = ctx.current.createAnalyser();
      vadAnalyser.current.fftSize = 1024;
      vizAnalyser.current = ctx.current.createAnalyser();
      vizAnalyser.current.fftSize = 128;
      src.connect(hp); hp.connect(lp); lp.connect(vadAnalyser.current);
      src.connect(vizAnalyser.current);
      r.start(1000);
      rec.current = r;
      setState('recording');
      loop();
      startTimer(autoOpts?.maxSeconds ?? MAX_SECONDS);
    } catch {
      cleanup();
      setError('failed');
    }
  }, [cleanup, loop, startTimer]);

  const pause = useCallback(() => {
    if (rec.current?.state === 'recording') {
      rec.current.pause();
      paused.current = true;
      if (timer.current) clearInterval(timer.current);
      setState('paused');
    }
  }, []);

  const resume = useCallback(() => {
    if (rec.current?.state === 'paused') {
      rec.current.resume();
      paused.current = false;
      vad.current.lastVoiceAt = performance.now();
      startTimer(auto.current?.maxSeconds ?? MAX_SECONDS);
      setState('recording');
    }
  }, [startTimer]);

  const reset = useCallback(() => { setState('idle'); setResult(null); setSeconds(0); setError(null); }, []);

  return { state, error, seconds, levels, result, start, pause, resume, stop, reset, canPause: typeof MediaRecorder !== 'undefined' && 'pause' in MediaRecorder.prototype };
}
