'use client';
import React, { useEffect, useRef, useState } from 'react';
import { Pause, Play, RotateCcw, Volume2 } from 'lucide-react';
import { fetchAudioBlob } from '../lib/api';
import { AudioMeta } from '../lib/types';

/** Plays the ORIGINAL recording through an authenticated request. No public URL ever exists for it. */
export function AuthAudioPlayer({ audio }: { audio: AudioMeta }) {
  const ref = useRef<HTMLAudioElement>(null);
  const [src, setSrc] = useState<string | null>(null);
  const [playing, setPlaying] = useState(false);
  const [err, setErr] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);

  useEffect(() => () => { if (src) URL.revokeObjectURL(src); }, [src]);

  async function ensure(): Promise<boolean> {
    if (src) return true;
    setLoading(true);
    try {
      setSrc(URL.createObjectURL(await fetchAudioBlob(audio.id)));
      return true;
    } catch (e) {
      setErr((e as Error).message);
      return false;
    } finally {
      setLoading(false);
    }
  }

  async function toggle() {
    if (!(await ensure())) return;
    requestAnimationFrame(() => {
      const el = ref.current;
      if (!el) return;
      if (el.paused) { el.play().catch(() => setErr('Playback blocked')); } else el.pause();
    });
  }

  if (audio.deleted) return <p className="text-sm text-gray-500">Recording deleted under the retention policy.</p>;
  return (
    <div className="rounded-lg border border-gray-200 bg-gray-50 p-3 space-y-2">
      <div className="flex items-center gap-2 text-sm font-semibold text-gray-800"><Volume2 className="w-4 h-4 text-emerald-700" /> Original recording</div>
      <div className="flex items-center gap-2">
        <button type="button" onClick={toggle} disabled={loading} className="inline-flex items-center gap-1.5 px-3 py-2 rounded-lg bg-emerald-800 text-white text-sm font-semibold disabled:opacity-60">
          {playing ? <Pause className="w-4 h-4" /> : <Play className="w-4 h-4" />}{loading ? 'Loading…' : playing ? 'Pause' : 'Play'}
        </button>
        <button type="button" onClick={() => { if (ref.current) { ref.current.currentTime = 0; ref.current.play().catch(() => undefined); } }} disabled={!src}
          className="inline-flex items-center gap-1.5 px-3 py-2 rounded-lg border border-gray-300 text-sm disabled:opacity-40"><RotateCcw className="w-4 h-4" /> Replay</button>
        <span className="text-xs text-gray-600">{audio.duration_seconds ? `${audio.duration_seconds.toFixed(0)} s` : ''} · {audio.language?.toUpperCase() || '?'}{audio.detected_language ? ` (detected ${audio.detected_language.toUpperCase()})` : ''}</span>
      </div>
      {src && <audio ref={ref} src={src} controls className="w-full h-9" onPlay={() => setPlaying(true)} onPause={() => setPlaying(false)} onEnded={() => setPlaying(false)} />}
      {err && <p className="text-xs text-red-700" role="alert">{err}</p>}
      <p className="text-xs text-gray-600">Transcription: <b>{audio.transcription_status}</b>{audio.transcript_error ? ` (${audio.transcript_error})` : ''}</p>
    </div>
  );
}
