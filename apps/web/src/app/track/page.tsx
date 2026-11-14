'use client';

import React, { useEffect, useState } from 'react';
import { Loader2, ShieldCheck } from 'lucide-react';
import { Navbar } from '../../components/Navbar';
import { StatusBadge } from '../../components/StatusBadge';
import { ApiError, reopenTicket, sendFeedback, trackOwner, trackPublic } from '../../lib/api';
import { CitizenComplaint, PublicComplaint } from '../../lib/types';
import { UI } from '../../lib/ui';
import { translations } from '../../lib/translations';
import { useLang } from '../../lib/useLang';

export default function TrackPage() {
  const [lang, setLang] = useLang();
  const t = UI[lang];
  const [ticket, setTicket] = useState('');
  const [last4, setLast4] = useState('');
  const [pub, setPub] = useState<PublicComplaint | null>(null);
  const [owner, setOwner] = useState<CitizenComplaint | null>(null);
  const [busy, setBusy] = useState(false);
  const [msg, setMsg] = useState<string | null>(null);
  const [rating, setRating] = useState(0);
  const [fbText, setFbText] = useState('');
  const [reason, setReason] = useState('');

  const errText = (e: unknown) => (e instanceof ApiError ? (e.status === 0 ? t.network : e.status === 404 ? 'Complaint not found' : e.status === 429 ? 'Too many tries. Please wait a few minutes.' : e.message) : t.genericError);

  async function lookup(tk = ticket) {
    setBusy(true); setMsg(null); setOwner(null);
    try { setPub(await trackPublic(tk)); } catch (e) { setPub(null); setMsg(errText(e)); } finally { setBusy(false); }
  }
  async function details() {
    setBusy(true); setMsg(null);
    try { setOwner(await trackOwner(ticket, last4)); } catch (e) { setMsg(errText(e)); } finally { setBusy(false); }
  }

  useEffect(() => {
    const q = new URLSearchParams(window.location.search).get('ticket');
    if (q) { setTicket(q); void lookup(q); }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const statusLabel = (s: string) => (translations[lang] || translations.en).statuses[s] || s;
  const input = 'w-full rounded-xl border-2 border-gray-300 p-3 text-lg';
  const btn = 'min-h-12 px-5 rounded-xl text-lg font-bold bg-emerald-800 text-white disabled:opacity-50';

  return (
    <div className="min-h-screen flex flex-col">
      <Navbar currentLang={lang} onLanguageChange={(l) => setLang(l as 'kn' | 'hi' | 'en')} />
      <main className="flex-1 max-w-2xl w-full mx-auto px-4 py-6 space-y-5">
        <h1 className="text-3xl font-extrabold text-emerald-950">{t.trackTitle}</h1>
        <div className="flex gap-2">
          <input value={ticket} onChange={(e) => setTicket(e.target.value)} placeholder={t.ticketPlaceholder} aria-label={t.ticketNumber} className={input} />
          <button type="button" onClick={() => lookup()} disabled={busy || ticket.trim().length < 6} className={btn}>{t.check}</button>
        </div>
        {busy && <Loader2 className="w-7 h-7 animate-spin text-emerald-700" />}
        {msg && <p role="alert" className="rounded-xl bg-red-50 border border-red-300 p-3 text-red-900">{msg}</p>}

        {pub && (
          <section className="rounded-2xl bg-white border border-gray-200 p-5 space-y-4">
            <div className="flex items-center justify-between gap-3 flex-wrap">
              <p className="text-2xl font-mono font-bold">{pub.ticket_id}</p>
              <StatusBadge status={pub.status} lang={lang} size="lg" />
            </div>
            <p className="text-gray-700">{pub.village_name} · {new Date(pub.created_at).toLocaleDateString()}</p>
            {pub.overdue && <p className="text-amber-800 font-semibold">This complaint has passed its target date and has been escalated.</p>}
            <ol className="border-l-4 border-emerald-700 pl-4 space-y-2">
              {pub.timeline.map((e, i) => (
                <li key={i}><span className="font-semibold">{e.new_status ? statusLabel(e.new_status) : e.event_type.replace(/_/g, ' ')}</span><span className="block text-sm text-gray-600">{new Date(e.created_at).toLocaleString()}</span></li>
              ))}
            </ol>

            {!owner && (
              <div className="rounded-xl bg-emerald-50 border border-emerald-200 p-4 space-y-2">
                <p className="flex items-center gap-2 font-semibold"><ShieldCheck className="w-5 h-5 text-emerald-700" />{t.seeMore}</p>
                <div className="flex gap-2">
                  <input value={last4} onChange={(e) => setLast4(e.target.value.replace(/\D/g, '').slice(0, 4))} inputMode="numeric" maxLength={4} placeholder="••••" aria-label={t.last4} className={input} />
                  <button type="button" onClick={details} disabled={busy || last4.length !== 4} className={btn}>{t.check}</button>
                </div>
                <p className="text-sm text-gray-600">{t.last4}</p>
              </div>
            )}
          </section>
        )}

        {owner && pub && (
          <section className="rounded-2xl bg-white border border-gray-200 p-5 space-y-4">
            <p className="text-lg"><span className="text-sm text-gray-600 block">{t.description}</span>{owner.clean_description}</p>
            {owner.landmark && <p><span className="text-sm text-gray-600 block">{t.landmark}</span>{owner.landmark}</p>}
            {owner.department_name && <p><span className="text-sm text-gray-600 block">{t.office}</span>{owner.department_name}</p>}
            {owner.resolution_notes && <p className="rounded-xl bg-emerald-50 border border-emerald-200 p-3"><b>Resolution:</b> {owner.resolution_notes}</p>}

            {owner.can_reopen && !owner.feedback_rating && (
              <div className="space-y-2 border-t pt-4">
                <p className="font-semibold">{t.rateUs}</p>
                <div className="flex gap-2" role="radiogroup" aria-label={t.rateUs}>
                  {[1, 2, 3, 4, 5].map((n) => <button key={n} type="button" role="radio" aria-checked={rating === n} onClick={() => setRating(n)} className={`w-12 h-12 rounded-full border-2 text-xl font-bold ${rating === n ? 'bg-amber-400 border-amber-500' : 'bg-white border-gray-300'}`}>{n}</button>)}
                </div>
                <textarea value={fbText} onChange={(e) => setFbText(e.target.value)} rows={2} maxLength={1000} className={input} aria-label={t.rateUs} />
                <button type="button" disabled={!rating || busy} className={btn} onClick={async () => { setBusy(true); try { await sendFeedback(ticket, last4, rating, fbText); setOwner(await trackOwner(ticket, last4)); } catch (e) { setMsg(errText(e)); } finally { setBusy(false); } }}>{t.submitFeedback}</button>
              </div>
            )}
            {owner.can_reopen && (
              <div className="space-y-2 border-t pt-4">
                <p className="font-semibold">{t.reopen}</p>
                <textarea value={reason} onChange={(e) => setReason(e.target.value)} rows={2} maxLength={500} placeholder={t.reopenReason} className={input} />
                <button type="button" disabled={reason.trim().length < 3 || busy} className="min-h-12 px-5 rounded-xl text-lg font-bold bg-amber-500 text-gray-950 disabled:opacity-50"
                  onClick={async () => { setBusy(true); try { await reopenTicket(ticket, last4, reason); setReason(''); await lookup(); setOwner(await trackOwner(ticket, last4)); } catch (e) { setMsg(errText(e)); } finally { setBusy(false); } }}>{t.submit}</button>
              </div>
            )}
          </section>
        )}
      </main>
    </div>
  );
}
