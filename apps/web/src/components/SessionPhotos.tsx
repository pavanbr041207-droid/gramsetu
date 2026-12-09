'use client';

import React, { useEffect, useRef, useState } from 'react';
import { AlertCircle, Camera, Trash2 } from 'lucide-react';
import { ApiError, addSessionPhoto, removeSessionPhoto } from '../lib/api';
import { errorCode } from '../lib/errors';
import { UI } from '../lib/ui';
import type { Lang } from '../lib/useLang';

/** Optional photo of the problem. Needs the citizen's consent (ticked here, sent as consent=true).
 *  Photos join the complaint when it is registered; the server deletes them if the conversation is cancelled.
 *  Self-contained: it does not touch the recording, upload or conversation logic. */
interface Item { id: string; url: string }

export function SessionPhotos({ sessionToken, lang, maxPhotos = 3 }: { sessionToken: string; lang: Lang; maxPhotos?: number }) {
  const t = UI[lang];
  const [consent, setConsent] = useState(false);
  const [items, setItems] = useState<Item[]>([]);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const input = useRef<HTMLInputElement | null>(null);
  const urls = useRef<string[]>([]);

  useEffect(() => () => { urls.current.forEach((u) => URL.revokeObjectURL(u)); }, []);

  const full = items.length >= maxPhotos;

  async function onFile(e: React.ChangeEvent<HTMLInputElement>) {
    const file = e.target.files?.[0];
    e.target.value = '';
    if (!file) return;
    if (!consent) { setError(t.photoNeedConsent); return; }
    setBusy(true); setError(null);
    try {
      const r = await addSessionPhoto(sessionToken, file, true);
      const url = URL.createObjectURL(file);
      urls.current.push(url);
      setItems((x) => [...x, { id: r.id, url }]);
    } catch (err) {
      const c = errorCode(err);
      setError(c === 'IMAGE_TOO_LARGE' ? t.photoTooLarge : c === 'IMAGE_UNSUPPORTED' ? t.photoUnsupported : err instanceof ApiError && err.status === 0 ? t.network : t.photoError);
    } finally { setBusy(false); }
  }

  async function remove(item: Item) {
    setBusy(true); setError(null);
    try {
      await removeSessionPhoto(sessionToken, item.id);
      URL.revokeObjectURL(item.url);
      setItems((x) => x.filter((i) => i.id !== item.id));
    } catch { setError(t.photoError); } finally { setBusy(false); }
  }

  return (
    <div className="space-y-3 rounded-gs border-2 border-ink/30 p-3">
      <p className="text-base font-semibold">{t.photoTitle}</p>
      <label className="flex items-start gap-3 min-h-12">
        <input type="checkbox" checked={consent} onChange={(e) => setConsent(e.target.checked)} className="mt-1 w-6 h-6 shrink-0 accent-[var(--gs-primary)]" />
        <span className="text-base">{t.photoConsent}</span>
      </label>
      {error && <p role="alert" className="flex gap-2 text-danger font-semibold"><AlertCircle className="w-5 h-5 shrink-0" aria-hidden="true" />{error}</p>}
      <input ref={input} type="file" accept="image/jpeg,image/png,image/webp" capture="environment" onChange={onFile} className="sr-only" tabIndex={-1} aria-hidden="true" />
      <button type="button" disabled={busy || full || !consent} onClick={() => input.current?.click()}
        className="min-h-12 px-4 rounded-gs border-2 border-primary text-primary bg-surface font-bold inline-flex items-center gap-2 disabled:opacity-50">
        <Camera className="w-6 h-6" aria-hidden="true" />{t.photoTake}
      </button>
      <p className="text-sm">{t.photoCount.replace('{n}', String(items.length)).replace('{max}', String(maxPhotos))}</p>
      {items.length > 0 && (
        <ul className="flex flex-wrap gap-3">
          {items.map((i) => (
            <li key={i.id} className="relative">
              {/* eslint-disable-next-line @next/next/no-img-element */}
              <img src={i.url} alt="" className="w-24 h-24 object-cover rounded-gs border-2 border-ink/30" />
              <button type="button" onClick={() => remove(i)} disabled={busy} aria-label={t.photoRemove}
                className="absolute -top-2 -right-2 min-w-12 min-h-12 rounded-full bg-surface border-2 border-danger text-danger inline-flex items-center justify-center">
                <Trash2 className="w-5 h-5" aria-hidden="true" />
              </button>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}
