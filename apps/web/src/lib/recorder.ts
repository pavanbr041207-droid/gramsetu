'use client';
import { useCallback, useEffect, useRef, useState } from 'react';

export type RecState = 'idle' | 'recording' | 'paused' | 'stopped';
export type RecError = 'unsupported' | 'denied' | 'failed' | null;
export const MAX_SECONDS = 180;

function pickMime(): string | undefined {
  if (typeof MediaRecorder === 'undefined') return undefined;
  return ['audio/webm;codecs=opus', 'audio/webm', 'audio/ogg;codecs=opus', 'audio/mp4'].find((m) => MediaRecorder.isTypeSupported(m));
}

export function micSupported(): boolean {
  return typeof navigator !== 'undefined' && !!navigator.mediaDevices?.getUserMedia && typeof MediaRecorder !== 'undefined';
}

/** MediaRecorder wrapper: start, pause/resume, stop, live level bars and elapsed time. Audio is never discarded by this hook. */
export function useRecorder() {
  const [state, setState] = useState<RecState>('idle');
  const [error, setError] = useState<RecError>(null);
  const [seconds, setSeconds] = useState(0);
  const [levels, setLevels] = useState<number[]>(Array(24).fill(0.05));
  const [result, setResult] = useState<{ blob: Blob; seconds: number } | null>(null);

  const rec = useRef<MediaRecorder | null>(null);
  const chunks = useRef<Blob[]>([]);
  const stream = useRef<MediaStream | null>(null);
  const ctx = useRef<AudioContext | null>(null);
  const analyser = useRef<AnalyserNode | null>(null);
  const raf = useRef<number | null>(null);
  const timer = useRef<ReturnType<typeof setInterval> | null>(null);
  const elapsed = useRef(0);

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

  const drawLevels = useCallback(() => {
    const a = analyser.current;
    if (!a) return;
    const data = new Uint8Array(a.frequencyBinCount);
    const tick = () => {
      a.getByteFrequencyData(data);
      const step = Math.floor(data.length / 24) || 1;
      setLevels(Array.from({ length: 24 }, (_, i) => Math.max(0.05, data[i * step] / 255)));
      raf.current = requestAnimationFrame(tick);
    };
    tick();
  }, []);

  const startTimer = useCallback((onLimit: () => void) => {
    timer.current = setInterval(() => {
      elapsed.current += 1;
      setSeconds(elapsed.current);
      if (elapsed.current >= MAX_SECONDS) onLimit();
    }, 1000);
  }, []);

  const stop = useCallback(() => {
    if (rec.current && rec.current.state !== 'inactive') rec.current.stop();
  }, []);

  const start = useCallback(async () => {
    setError(null);
    setResult(null);
    if (!micSupported()) { setError('unsupported'); return; }
    try {
      stream.current = await navigator.mediaDevices.getUserMedia({ audio: { echoCancellation: true, noiseSuppression: true } });
    } catch (e) {
      setError((e as DOMException).name === 'NotAllowedError' ? 'denied' : 'failed');
      return;
    }
    try {
      const mime = pickMime();
      const r = new MediaRecorder(stream.current, mime ? { mimeType: mime } : undefined);
      chunks.current = [];
      elapsed.current = 0;
      setSeconds(0);
      r.ondataavailable = (e) => { if (e.data.size) chunks.current.push(e.data); };
      r.onstop = () => {
        const blob = new Blob(chunks.current, { type: r.mimeType || mime || 'audio/webm' });
        cleanup();
        setResult({ blob, seconds: elapsed.current });
        setState('stopped');
      };
      const AC = window.AudioContext || (window as unknown as { webkitAudioContext: typeof AudioContext }).webkitAudioContext;
      ctx.current = new AC();
      analyser.current = ctx.current.createAnalyser();
      analyser.current.fftSize = 128;
      ctx.current.createMediaStreamSource(stream.current).connect(analyser.current);
      r.start(1000);
      rec.current = r;
      setState('recording');
      drawLevels();
      startTimer(stop);
    } catch {
      cleanup();
      setError('failed');
    }
  }, [cleanup, drawLevels, startTimer, stop]);

  const pause = useCallback(() => {
    if (rec.current?.state === 'recording') {
      rec.current.pause();
      if (timer.current) clearInterval(timer.current);
      setState('paused');
    }
  }, []);

  const resume = useCallback(() => {
    if (rec.current?.state === 'paused') {
      rec.current.resume();
      startTimer(stop);
      setState('recording');
    }
  }, [startTimer, stop]);

  const reset = useCallback(() => { setState('idle'); setResult(null); setSeconds(0); setError(null); }, []);

  return { state, error, seconds, levels, result, start, pause, resume, stop, reset, canPause: typeof MediaRecorder !== 'undefined' && 'pause' in MediaRecorder.prototype };
}
