'use client';

import React, { useEffect, useState } from 'react';
import { AlertCircle, CalendarPlus, Camera, Check, Loader2 } from 'lucide-react';
import { ApiError, addTrackPhoto, bookAppointment, listMyAppointments } from '../lib/api';
import { errorCode } from '../lib/errors';
import type { CitizenAppointment } from '../lib/types';
import { UI, localeOf } from '../lib/ui';
import type { Lang } from '../lib/useLang';

/** Shown after the citizen proves the last 4 digits: book a visit to the office, and add a photo to the registered complaint. */
export function TrackExtras({ ticket, last4, lang }: { ticket: string; last4: string; lang: Lang }) {
  const t = UI[lang] as unknown as Record<string, string>;
  const [appts, setAppts] = useState<CitizenAppointment[]>([]);
  const [purpose, setPurpose] = useState('');
  const [date, setDate] = useState('');
  const [consent, setConsent] = useState(false);
  const [busy, setBusy] = useState(false);
  const [msg, setMsg] = useState<string | null>(null);
  const [err, setErr] = useState<string | null>(null);

  useEffect(() => { listMyAppointments(ticket, last4).then(setAppts).catch(() => undefined); }, [ticket, last4]);

  const fail = (e: unknown, fallback: string) => {
    setMsg(null);
    if (e instanceof ApiError) {
      if (e.status === 0) return setErr(t.network);
      if (e.status === 409 && fallback === 'appt') return setErr(t.apptErrFull);
      if (e.status === 409) return setErr(t.trackPhotoMax);
      if (e.status === 422 && fallback === 'appt') return setErr(t.apptErrDate);
      const c = errorCode(e);
      if (c === 'IMAGE_TOO_LARGE') return setErr(t.photoTooLarge);
      if (c === 'IMAGE_UNSUPPORTED') return setErr(t.photoUnsupported);
    }
    setErr(fallback === 'appt' ? t.genericError : t.photoError);
  };

  async function book(e: React.FormEvent) {
    e.preventDefault();
    setBusy(true); setErr(null); setMsg(null);
    try {
      const a = await bookAppointment(ticket, last4, purpose.trim(), date || undefined);
      setMsg(t.apptBooked.replace('{n}', String(a.serial_number)).replace('{d}', new Date(a.date).toLocaleDateString(localeOf(lang))));
      setPurpose(''); setDate('');
      setAppts(await listMyAppointments(ticket, last4));
    } catch (x) { fail(x, 'appt'); } finally { setBusy(false); }
  }
  async function photo(e: React.ChangeEvent<HTMLInputElement>) {
    const f = e.target.files?.[0]; e.target.value = '';
    if (!f) return;
    if (!consent) { setErr(t.photoNeedConsent); return; }
    setBusy(true); setErr(null); setMsg(null);
    try { await addTrackPhoto(ticket, last4, f, true); setMsg(t.trackPhotoDone); } catch (x) { fail(x, 'photo'); } finally { setBusy(false); }
  }

  const input = 'w-full min-h-12 rounded-gs border-2 border-ink/40 bg-surface p-3 text-lg text-ink';
  const today = new Date().toISOString().slice(0, 10);

  return (
    <div className="space-y-6 border-t-2 border-ink/15 pt-4">
      {msg && <p role="status" className="rounded-gs border-2 border-primary bg-background p-3 font-semibold flex gap-2"><Check className="w-5 h-5 shrink-0" aria-hidden="true" />{msg}</p>}
      {err && <p role="alert" className="rounded-gs border-2 border-danger p-3 text-danger font-semibold flex gap-2"><AlertCircle className="w-5 h-5 shrink-0" aria-hidden="true" />{err}</p>}

      <form onSubmit={book} className="space-y-3">
        <h2 className="text-xl font-bold flex items-center gap-2"><CalendarPlus className="w-6 h-6 text-primary" aria-hidden="true" />{t.apptTitle}</h2>
        <label className="block font-semibold">{t.apptPurpose}<textarea value={purpose} onChange={(e) => setPurpose(e.target.value)} rows={2} maxLength={300} className={`${input} mt-1`} /></label>
        <label className="block font-semibold">{t.apptDate}<input type="date" value={date} min={today} onChange={(e) => setDate(e.target.value)} className={`${input} mt-1`} /></label>
        <button type="submit" disabled={busy || purpose.trim().length < 3} className="min-h-12 px-5 rounded-gs bg-primary text-primary-ink font-bold text-lg inline-flex items-center gap-2 disabled:opacity-50">{busy && <Loader2 className="w-5 h-5 animate-spin" aria-hidden="true" />}{t.apptBook}</button>
      </form>

      <div className="space-y-2">
        <h3 className="font-bold text-lg">{t.apptList}</h3>
        {appts.length === 0 ? <p className="text-lg">{t.apptNone}</p> : (
          <ul className="space-y-2">{appts.map((a) => (
            <li key={a.id} className="rounded-gs border-2 border-ink/20 bg-background p-3">
              <p className="text-lg font-semibold">{new Date(a.date).toLocaleDateString(localeOf(lang))} · {t.apptToken} {a.serial_number}</p>
              <p className="text-base">{t[`appt${a.status}`] || a.status}</p>
              <p className="text-base">{a.purpose}</p>
            </li>))}
          </ul>)}
      </div>

      <div className="space-y-3">
        <h3 className="font-bold text-lg flex items-center gap-2"><Camera className="w-6 h-6 text-primary" aria-hidden="true" />{t.trackPhotoTitle}</h3>
        <label className="flex items-start gap-3 min-h-12"><input type="checkbox" checked={consent} onChange={(e) => setConsent(e.target.checked)} className="mt-1 w-6 h-6 shrink-0 accent-[var(--gs-primary)]" /><span className="text-base">{t.photoConsent}</span></label>
        <label className={`min-h-12 px-4 rounded-gs border-2 border-primary text-primary bg-surface font-bold inline-flex items-center gap-2 ${!consent || busy ? 'opacity-50' : 'cursor-pointer'}`}>
          <Camera className="w-6 h-6" aria-hidden="true" />{t.photoTake}
          <input type="file" accept="image/jpeg,image/png,image/webp" capture="environment" disabled={!consent || busy} onChange={photo} className="sr-only" />
        </label>
      </div>
    </div>
  );
}
