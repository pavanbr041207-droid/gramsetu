'use client';

import React, { useEffect, useState } from 'react';
import { Loader2, ShieldCheck, Search } from 'lucide-react';
import { Navbar } from '../../components/Navbar';
import { StatusBadge } from '../../components/StatusBadge';
import { TrackExtras } from '../../components/TrackExtras';
import { ApiError, reopenTicket, sendFeedback, trackOwner, trackPublic } from '../../lib/api';
import { errorCode, errorSeconds } from '../../lib/errors';
import { CitizenComplaint, PublicComplaint } from '../../lib/types';
import { UI, localeOf } from '../../lib/ui';
import { translations } from '../../lib/translations';
import { useLang } from '../../lib/useLang';

export default function TrackPage() {
  const [lang, setLang] = useLang();
  const t = UI[lang];
  const loc = localeOf(lang);
  const [ticket, setTicket] = useState('');
  const [last4, setLast4] = useState('');
  const [pub, setPub] = useState<PublicComplaint | null>(null);
  const [owner, setOwner] = useState<CitizenComplaint | null>(null);
  const [busy, setBusy] = useState(false);
  const [msg, setMsg] = useState<string | null>(null);
  const [rating, setRating] = useState(0);
  const [fbText, setFbText] = useState('');
  const [reason, setReason] = useState('');

  const errText = (e: unknown) => {
    if (!(e instanceof ApiError)) return t.genericError;
    if (e.status === 0) return t.network;
    const c = errorCode(e);
    if (c === 'TICKET_NOT_FOUND' || (!c && e.status === 404)) return t.errTicketNotFound;
    if (c === 'TICKET_LAST4_MISMATCH') return t.errLast4Mismatch;
    if (c === 'RATE_LIMITED' || (!c && e.status === 429)) return t.errRateLimited.replace('{s}', String(errorSeconds(e) ?? 60));
    return e.message;
  };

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
  const eventLabel = (type: string) => (t as unknown as Record<string, string>)[`ev${type}`] || t.evOTHER;
  const input = 'w-full min-h-12 rounded-gs border-2 border-ink/40 bg-surface p-3 text-lg text-ink';
  const btn = 'min-h-12 px-5 rounded-gs text-lg font-bold bg-primary text-primary-ink disabled:opacity-50 inline-flex items-center justify-center gap-2';
  const card = 'rounded-gs bg-surface border-2 border-ink/20 p-5 space-y-4';

  return (
    <div className="min-h-screen flex flex-col bg-background text-ink">
      <Navbar currentLang={lang} onLanguageChange={(l) => setLang(l as 'kn' | 'hi' | 'en')} />
      <main className="flex-1 max-w-2xl w-full mx-auto px-4 py-6 space-y-5">
        <h1 className="text-3xl font-extrabold text-primary">{t.trackTitle}</h1>
        <form className="flex flex-col sm:flex-row gap-2" onSubmit={(e) => { e.preventDefault(); void lookup(); }}>
          <input value={ticket} onChange={(e) => setTicket(e.target.value)} placeholder={t.ticketPlaceholder} aria-label={t.ticketNumber} autoCapitalize="characters" className={input} />
          <button type="submit" disabled={busy || ticket.trim().length < 6} className={btn}><Search className="w-5 h-5" aria-hidden="true" />{t.check}</button>
        </form>
        {busy && <Loader2 className="w-8 h-8 animate-spin text-primary" role="img" aria-label={t.loadingLabel} />}
        {msg && <p role="alert" className="rounded-gs bg-surface border-2 border-danger p-3 text-danger font-semibold">{msg}</p>}

        {pub && (
          <section className={card} aria-label={pub.ticket_id}>
            <div className="flex items-center justify-between gap-3 flex-wrap">
              <p className="text-2xl font-mono font-bold break-all">{pub.ticket_id}</p>
              <StatusBadge status={pub.status} lang={lang} size="lg" />
            </div>
            <p className="text-lg">{pub.village_name} · {new Date(pub.created_at).toLocaleDateString(loc)}</p>
            {pub.sla_deadline && !['RESOLVED', 'CLOSED'].includes(pub.status) && <p className="text-lg">{t.slaDue}: <b>{new Date(pub.sla_deadline).toLocaleString(loc)}</b></p>}
            {pub.overdue && <p className="rounded-gs border-2 border-accent bg-accent/30 p-3 font-semibold">{t.overdueNote}</p>}
            <ol className="border-l-4 border-primary pl-4 space-y-3">
              {pub.timeline.map((e, i) => (
                <li key={i}>
                  <span className="font-semibold text-lg">{e.new_status ? statusLabel(e.new_status) : eventLabel(e.event_type)}</span>
                  <span className="block text-base">{new Date(e.created_at).toLocaleString(loc)}</span>
                </li>
              ))}
            </ol>
            <p className="text-base flex items-start gap-2"><ShieldCheck className="w-5 h-5 shrink-0 mt-0.5 text-primary" aria-hidden="true" />{t.trackPublicNote}</p>

            {!owner && (
              <form className="rounded-gs bg-background border-2 border-primary p-4 space-y-3" onSubmit={(e) => { e.preventDefault(); void details(); }}>
                <p className="flex items-center gap-2 font-semibold text-lg"><ShieldCheck className="w-6 h-6 text-primary" aria-hidden="true" />{t.seeMore}</p>
                <div className="flex gap-2">
                  <input value={last4} onChange={(e) => setLast4(e.target.value.replace(/\D/g, '').slice(0, 4))} inputMode="numeric" maxLength={4} placeholder="••••" aria-label={t.last4} className={input} />
                  <button type="submit" disabled={busy || last4.length !== 4} className={btn}>{t.check}</button>
                </div>
                <p className="text-base">{t.last4}</p>
              </form>
            )}
          </section>
        )}

        {owner && pub && (
          <section className={card}>
            <p className="text-lg"><span className="text-base block font-semibold">{t.description}</span>{owner.clean_description}</p>
            {owner.landmark && <p className="text-lg"><span className="text-base block font-semibold">{t.landmark}</span>{owner.landmark}</p>}
            {owner.department_name && <p className="text-lg"><span className="text-base block font-semibold">{t.office}</span>{owner.department_name}</p>}
            <div className="rounded-gs bg-background border-2 border-ink/20 p-3">
              <p className="text-base font-semibold">{t.officerTitle}</p>
              {owner.officer_name ? (
                <p className="text-lg">{owner.officer_name}{owner.officer_designation ? `, ${owner.officer_designation}` : ''}{owner.officer_phone && <> · <a href={`tel:${owner.officer_phone}`} className="underline text-primary font-semibold">{owner.officer_phone}</a></>}</p>
              ) : <p className="text-lg">{t.officerNotYet}</p>}
            </div>
            {owner.resolution_notes && <p className="rounded-gs bg-background border-2 border-primary p-3 text-lg"><b>{t.resolutionLabel}:</b> {owner.resolution_notes}</p>}

            {owner.can_reopen && !owner.feedback_rating && (
              <div className="space-y-3 border-t-2 border-ink/15 pt-4">
                <p className="font-semibold text-lg">{t.rateUs}</p>
                <div className="flex flex-wrap gap-2" role="radiogroup" aria-label={t.rateUs}>
                  {[1, 2, 3, 4, 5].map((n) => (
                    <button key={n} type="button" role="radio" aria-checked={rating === n} onClick={() => setRating(n)}
                      className={`min-w-14 min-h-14 rounded-full border-2 text-xl font-bold ${rating === n ? 'bg-primary text-primary-ink border-primary' : 'bg-surface text-ink border-ink/40'}`}>{rating === n ? '✓ ' : ''}{n}</button>
                  ))}
                </div>
                <textarea value={fbText} onChange={(e) => setFbText(e.target.value)} rows={2} maxLength={1000} className={input} aria-label={t.rateUs} />
                <button type="button" disabled={!rating || busy} className={btn}
                  onClick={async () => { setBusy(true); try { await sendFeedback(ticket, last4, rating, fbText); setOwner(await trackOwner(ticket, last4)); } catch (e) { setMsg(errText(e)); } finally { setBusy(false); } }}>{t.submitFeedback}</button>
              </div>
            )}
            {owner.can_reopen && (
              <div className="space-y-3 border-t-2 border-ink/15 pt-4">
                <p className="font-semibold text-lg">{t.reopen}</p>
                <textarea value={reason} onChange={(e) => setReason(e.target.value)} rows={2} maxLength={500} placeholder={t.reopenReason} aria-label={t.reopenReason} className={input} />
                <button type="button" disabled={reason.trim().length < 3 || busy} className="min-h-12 px-5 rounded-gs text-lg font-bold bg-accent text-ink border-2 border-ink/40 disabled:opacity-50"
                  onClick={async () => { setBusy(true); try { await reopenTicket(ticket, last4, reason); setReason(''); await lookup(); setOwner(await trackOwner(ticket, last4)); } catch (e) { setMsg(errText(e)); } finally { setBusy(false); } }}>{t.submit}</button>
              </div>
            )}
            <TrackExtras ticket={ticket} last4={last4} lang={lang} />
          </section>
        )}
      </main>
    </div>
  );
}
