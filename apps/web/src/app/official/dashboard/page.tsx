'use client';

import React, { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import { useRouter } from 'next/navigation';
import Link from 'next/link';
import { AlertTriangle, Bell, CheckCircle2, Copy, FileAudio, Loader2, LogOut, RefreshCw, Settings, Upload } from 'lucide-react';
import { StatusBadge } from '../../../components/StatusBadge';
import { SLAProgressBar } from '../../../components/SLAProgressBar';
import { TimelineView } from '../../../components/TimelineView';
import { AuthAudioPlayer } from '../../../components/AuthAudioPlayer';
import {
  ApiError, addWorkNote, assignComplaint, dismissDuplicate, fetchEvidenceBlobUrl, getAnalytics, getAssignmentHistory, getComplaint, getPanchayat,
  getStoredUser, linkDuplicate, listComplaints, listComplaintsFiltered, getCardItems, translateComplaint, listDuplicates, listEmployees, listNotifications, logoutOfficial, markNotificationRead,
  retranscribeAudio, reviewComplaint, runSlaNow, saveVerifiedTranscript, updateComplaintStatus, uploadEvidence,
} from '../../../lib/api';
import { AdminAnalytics, AdminEmployee, AuthSession, CardItems, Complaint, ComplaintTranslation, DuplicatePair, Notice, PublicPanchayat } from '../../../lib/types';

type Tab = 'overview' | 'complaints' | 'review' | 'duplicates' | 'alerts';
const SENIOR = ['SUPERVISOR', 'PANCHAYAT_ADMIN', 'SYSTEM_ADMIN'];
const NEXT: Record<string, string[]> = {
  ASSIGNED: ['IN_PROGRESS', 'WAITING_FOR_CITIZEN'], REGISTERED: ['IN_PROGRESS'], REOPENED: ['IN_PROGRESS'],
  IN_PROGRESS: ['WAITING_FOR_CITIZEN', 'RESOLVED'], WAITING_FOR_CITIZEN: ['IN_PROGRESS', 'RESOLVED'], RESOLVED: ['CLOSED'],
};
const CLIP_LABEL: Record<string, string> = {
  problem: 'Original complaint', problem_corrected: 'Corrected problem statement', landmark: 'Answer: landmark', village: 'Answer: village',
  category: 'Answer: category', name: 'Answer: name', phone: 'Answer: mobile number', phone_confirm: 'Answer: number confirmation',
  detail: 'Answer: more detail', edit_choice: 'Which answer to change', correction: 'Spoken correction', confirmation: 'Confirmation', answer: 'Answer',
};
const label = (s: string) => s.replace(/_/g, ' ').toLowerCase().replace(/^\w/, (c) => c.toUpperCase());

function EvidenceImg({ url }: { url: string }) {
  const [src, setSrc] = useState<string | null>(null);
  useEffect(() => { let u: string | null = null; fetchEvidenceBlobUrl(url).then((s) => { u = s; setSrc(s); }).catch(() => undefined); return () => { if (u) URL.revokeObjectURL(u); }; }, [url]);
  // eslint-disable-next-line @next/next/no-img-element
  return src ? <img src={src} alt="Evidence" className="h-24 rounded border" /> : <span className="text-sm text-ink/80">Loading image…</span>;
}

export default function DashboardPage() {
  const router = useRouter();
  const [user, setUser] = useState<AuthSession | null>(null);
  const [tab, setTab] = useState<Tab>('complaints');
  const [stats, setStats] = useState<AdminAnalytics | null>(null);
  const [list, setList] = useState<Complaint[]>([]);
  const [dups, setDups] = useState<DuplicatePair[]>([]);
  const [notes, setNotes] = useState<Notice[]>([]);
  const [selected, setSelected] = useState<Complaint | null>(null);
  const [employees, setEmployees] = useState<AdminEmployee[]>([]);
  const [gp, setGp] = useState<PublicPanchayat | null>(null);
  const [filter, setFilter] = useState('');
  const [search, setSearch] = useState('');
  const [prio, setPrio] = useState('');
  const [esc, setEsc] = useState(false);
  const touched = useRef(false);
  const [cardView, setCardView] = useState<{ title: string; data: CardItems } | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const senior = !!user && SENIOR.includes(user.role);
  const isAdmin = user?.role === 'PANCHAYAT_ADMIN' || user?.role === 'SYSTEM_ADMIN';

  const fail = useCallback((e: unknown) => {
    if (e instanceof ApiError && e.status === 401) { router.push('/official/login'); return; }
    setError(e instanceof ApiError ? (e.status === 0 ? 'No internet connection' : e.message) : 'Something went wrong');
  }, [router]);

  const load = useCallback(async (u: AuthSession) => {
    setBusy(true); setError(null);
    try {
      const isSenior = SENIOR.includes(u.role);
      const [c, n] = await Promise.all([listComplaints(), listNotifications()]);
      setList(c); setNotes(n);
      if (isSenior) {
        const [a, d, e, g] = await Promise.all([getAnalytics(), listDuplicates(), listEmployees(), getPanchayat()]);
        setStats(a); setDups(d); setEmployees(e); setGp(g);
      }
    } catch (e) { fail(e); } finally { setBusy(false); }
  }, [fail]);

  useEffect(() => {
    const u = getStoredUser();
    if (!u) { router.push('/official/login'); return; }
    if (u.role === 'TALUK_OFFICER') { router.push('/official/taluk'); return; }
    setUser(u);
    if (SENIOR.includes(u.role)) setTab('overview');
    void load(u);
  }, [load, router]);

  const refreshSelected = async (id: string) => { try { setSelected(await getComplaint(id)); } catch (e) { fail(e); } };
  const reload = () => user && load(user);

  // Search, priority and escalated filters are applied by the server.
  useEffect(() => {
    if (!touched.current) return;
    const id = window.setTimeout(() => { listComplaintsFiltered({ search: search.trim() || undefined, priority: prio || undefined, escalated: esc }).then(setList).catch(fail); }, 300);
    return () => window.clearTimeout(id);
  }, [search, prio, esc, fail]);

  const openCard = async (key: string, title: string) => {
    setBusy(true); setError(null);
    try { setCardView({ title, data: await getCardItems(key) }); } catch (e) { fail(e); } finally { setBusy(false); }
  };

  const reviewQueue = useMemo(() => list.filter((c) => c.needs_review && !['RESOLVED', 'CLOSED'].includes(c.status)), [list]);
  const shown = useMemo(() => {
    const base = tab === 'review' ? reviewQueue : list;
    return filter ? base.filter((c) => c.status === filter) : base;
  }, [list, reviewQueue, tab, filter]);
  const unread = notes.filter((n) => !n.is_read).length;

  if (!user) return <p className="p-10 flex justify-center"><Loader2 className="w-8 h-8 animate-spin" role="img" aria-label="Loading" /></p>;

  const tabBtn = (k: Tab, text: string, badge?: number) => (
    <button key={k} type="button" onClick={() => { setTab(k); setSelected(null); }} aria-current={tab === k}
      className={`px-4 min-h-12 rounded-gs font-semibold ${tab === k ? 'bg-primary text-primary-ink' : 'bg-surface border border-ink/25 text-ink'}`}>
      {text}{badge ? <span className="ml-2 px-2 py-0.5 rounded-full bg-amber-400 text-gray-950 text-sm">{badge}</span> : null}
    </button>
  );

  return (
    <div className="min-h-screen bg-background text-ink">
      <header className="bg-primary text-primary-ink px-4 py-3 flex flex-wrap items-center gap-3">
        <h1 className="text-xl font-bold mr-auto">GramSetu Officials</h1>
        <Link href="/official/appointments" className="min-h-12 px-3 inline-flex items-center rounded-gs bg-primary-ink/20 font-semibold">Appointments</Link>
        {isAdmin && <Link href="/official/admin" className="min-h-12 px-3 inline-flex items-center rounded-gs bg-primary-ink/20 font-semibold">Admin tools</Link>}
        <span className="text-sm text-primary-ink">{user.full_name} · {label(user.role)}</span>
        <button type="button" onClick={() => setTab('alerts')} className="relative min-w-12 min-h-12 inline-flex items-center justify-center rounded-gs bg-primary-ink/20" aria-label="Alerts"><Bell className="w-5 h-5" />{unread > 0 && <span className="absolute -top-1 -right-1 bg-amber-400 text-gray-950 text-sm rounded-full px-1.5">{unread}</span>}</button>
        <button type="button" onClick={reload} className="min-w-12 min-h-12 inline-flex items-center justify-center rounded-gs bg-primary-ink/20" aria-label="Refresh"><RefreshCw className={`w-5 h-5 ${busy ? 'animate-spin' : ''}`} /></button>
        {isAdmin && <Link href="/official/settings" className="min-w-12 min-h-12 inline-flex items-center justify-center rounded-gs bg-primary-ink/20" aria-label="Settings"><Settings className="w-5 h-5" /></Link>}
        <button type="button" onClick={async () => { await logoutOfficial(); router.push('/official/login'); }} className="min-w-12 min-h-12 inline-flex items-center justify-center rounded-gs bg-primary-ink/20" aria-label="Sign out"><LogOut className="w-5 h-5" /></button>
      </header>

      <main className="max-w-7xl mx-auto p-4 space-y-4">
        {error && <p role="alert" className="rounded-gs bg-surface border-2 border-danger p-3 text-danger font-semibold">{error}</p>}
        <nav className="flex flex-wrap gap-2" aria-label="Sections">
          {senior && tabBtn('overview', 'Overview')}
          {tabBtn('complaints', user.role === 'EMPLOYEE' ? 'My complaints' : 'Complaints')}
          {senior && tabBtn('review', 'Manual review', reviewQueue.length)}
          {senior && tabBtn('duplicates', 'Possible duplicates', dups.length)}
          {tabBtn('alerts', 'Alerts', unread)}
        </nav>

        {tab === 'overview' && stats && <Overview stats={stats} isAdmin={isAdmin} onCard={openCard} onSla={async () => { try { await runSlaNow(); await reload(); } catch (e) { fail(e); } }} />}
        {tab === 'overview' && cardView && (
          <section className="rounded-gs bg-surface border-2 border-primary p-4 space-y-2" aria-label={cardView.title}>
            <div className="flex items-center justify-between gap-2"><h2 className="text-lg font-bold">{cardView.title} ({cardView.data.total})</h2><button type="button" onClick={() => setCardView(null)} className="min-h-12 px-4 rounded-gs border-2 border-ink/40 font-semibold">Close list</button></div>
            {cardView.data.items.length === 0 && <p>Nothing here.</p>}
            <ul className="space-y-2">{cardView.data.items.map((c) => (
              <li key={c.id}><button type="button" onClick={async () => { setTab('complaints'); await refreshSelected(c.id); }} className="w-full text-left rounded-gs border-2 border-ink/25 p-3 bg-background hover:border-primary">
                <span className="flex items-center justify-between gap-2"><span className="font-mono text-sm">{c.ticket_id}</span><StatusBadge status={c.status} size="sm" /></span>
                <span className="block line-clamp-2">{c.clean_description}</span><span className="block text-sm">{c.village_name} · {label(c.category)}</span></button></li>))}</ul>
          </section>
        )}

        {tab === 'alerts' && (
          <section className="space-y-2">
            {notes.length === 0 && <p className="text-ink">No alerts.</p>}
            {notes.map((n) => (
              <div key={n.id} className={`rounded-gs border p-3 flex items-start gap-3 ${n.is_read ? 'bg-surface' : 'bg-amber-50 border-amber-300'}`}>
                <div className="flex-1"><p className="font-semibold">{n.title}</p><p className="text-sm">{n.message}</p><p className="text-sm text-ink/80">{new Date(n.created_at).toLocaleString()}</p></div>
                {n.complaint_id && <button type="button" className="underline text-primary" onClick={async () => { setTab('complaints'); await refreshSelected(n.complaint_id!); }}>Open</button>}
                {!n.is_read && <button type="button" className="underline" onClick={async () => { await markNotificationRead(n.id); setNotes((x) => x.map((y) => y.id === n.id ? { ...y, is_read: true } : y)); }}>Mark read</button>}
              </div>
            ))}
          </section>
        )}

        {tab === 'duplicates' && (
          <section className="space-y-3">
            <p className="text-sm text-ink">AI similarity only suggests. Nothing is merged or deleted; linking records a relationship and every citizen keeps their own ticket and recording.</p>
            {dups.length === 0 && <p className="text-ink">No suggestions.</p>}
            {dups.map((d) => (
              <div key={d.id} className="rounded-gs bg-surface border p-4 space-y-2">
                <p className="text-sm font-semibold">Similarity {Math.round(d.score * 100)}%</p>
                <div className="grid md:grid-cols-2 gap-3">{[d.a, d.b].map((x) => <div key={x.id} className="rounded-gs bg-background p-3"><p className="font-mono text-sm">{x.ticket_id} · {x.village}</p><p>{x.description}</p>{x.landmark && <p className="text-sm text-ink">Landmark: {x.landmark}</p>}</div>)}</div>
                <div className="flex gap-2">
                  <button type="button" className="px-4 min-h-12 rounded-gs bg-primary text-primary-ink" onClick={async () => { await linkDuplicate(d.id); setDups((x) => x.filter((y) => y.id !== d.id)); }}><Copy className="inline w-4 h-4 mr-1" />Link as related</button>
                  <button type="button" className="px-4 min-h-12 rounded-gs border" onClick={async () => { await dismissDuplicate(d.id); setDups((x) => x.filter((y) => y.id !== d.id)); }}>Not a duplicate</button>
                </div>
              </div>
            ))}
          </section>
        )}

        {(tab === 'complaints' || tab === 'review') && (
          <div className="grid lg:grid-cols-5 gap-4">
            <section className="lg:col-span-2 space-y-2">
              <input type="search" value={search} onChange={(e) => { touched.current = true; setSearch(e.target.value); }} placeholder="Search ticket, village, words" aria-label="Search complaints" className="w-full min-h-12 rounded-gs border-2 border-ink/40 bg-surface p-2 text-base text-ink" />
              <div className="flex flex-wrap gap-2 items-center">
                <select value={prio} onChange={(e) => { touched.current = true; setPrio(e.target.value); }} aria-label="Filter by priority" className="min-h-12 rounded-gs border-2 border-ink/40 bg-surface p-2 text-base text-ink"><option value="">All priorities</option><option value="LOW">Low</option><option value="MEDIUM">Medium</option><option value="HIGH">High</option><option value="CRITICAL">Critical</option></select>
                <label className="inline-flex items-center gap-2 min-h-12"><input type="checkbox" checked={esc} onChange={(e) => { touched.current = true; setEsc(e.target.checked); }} className="w-6 h-6" />Escalated only</label>
              </div>
              <select value={filter} onChange={(e) => setFilter(e.target.value)} aria-label="Filter by status" className="w-full min-h-12 rounded-gs border-2 border-ink/40 bg-surface p-2 text-base text-ink">
                <option value="">All statuses</option>
                {['PENDING_VERIFICATION', 'REGISTERED', 'ASSIGNED', 'IN_PROGRESS', 'WAITING_FOR_CITIZEN', 'RESOLVED', 'CLOSED', 'REOPENED'].map((s) => <option key={s} value={s}>{label(s)}</option>)}
              </select>
              <ul className="space-y-2 max-h-[70vh] overflow-y-auto">
                {shown.map((c) => (
                  <li key={c.id}>
                    <button type="button" onClick={() => refreshSelected(c.id)} className={`w-full text-left rounded-gs border p-3 bg-surface hover:border-primary ${selected?.id === c.id ? 'border-primary ring-2 ring-accent' : ''}`}>
                      <div className="flex items-center justify-between gap-2"><span className="font-mono text-sm">{c.ticket_id}</span><StatusBadge status={c.status} size="sm" /></div>
                      <p className="line-clamp-2">{c.clean_description}</p>
                      <p className="text-sm text-ink">{c.village_name} · {label(c.category)} {c.needs_review ? '· needs review' : ''} {c.is_escalated ? '· escalated' : ''}</p>
                    </button>
                  </li>
                ))}
                {shown.length === 0 && <li className="text-ink p-3">Nothing here.</li>}
              </ul>
            </section>
            <section className="lg:col-span-3">
              {selected ? <Detail key={selected.id + selected.updated_at} c={selected} senior={senior} employees={employees} gp={gp} review={tab === "review" || !!selected.needs_review}
                onChanged={async () => { await refreshSelected(selected.id); await reload(); }} fail={fail} /> : <p className="text-ink p-6">Select a complaint.</p>}
            </section>
          </div>
        )}
      </main>
    </div>
  );
}

function Overview({ stats, isAdmin, onSla, onCard }: { stats: AdminAnalytics; isAdmin: boolean; onSla: () => void; onCard: (key: string, title: string) => void }) {
  const card = (t: string, v: React.ReactNode, warn = false, key?: string) => {
    const cls = `rounded-gs border-2 p-4 text-left bg-surface ${warn ? 'border-danger' : 'border-ink/25'}`;
    const body = <><p className="text-sm text-ink">{t}{key ? ' ›' : ''}</p><p className="text-3xl font-bold">{v}{warn ? ' ⚠' : ''}</p></>;
    return key ? <button key={t} type="button" onClick={() => onCard(key, t)} className={`${cls} min-h-12 hover:border-primary`}>{body}</button> : <div key={t} className={cls}>{body}</div>;
  };
  const max = Math.max(1, ...stats.trend_14d.map((x) => x.count));
  return (
    <section className="space-y-4">
      <div className="grid grid-cols-2 md:grid-cols-4 gap-3">
        {card('Total', stats.total_complaints, false, 'total')}{card('Pending', stats.pending, false, 'pending')}{card('Resolved', stats.resolved + stats.closed, false, 'resolved')}{card('Overdue', stats.overdue_sla, stats.overdue_sla > 0, 'overdue')}
        {card('Manual review', stats.manual_review_pending, stats.manual_review_pending > 0, 'review')}{card('Audio failures', stats.audio_failures, stats.audio_failures > 0)}
        {card('SLA compliance', stats.sla_compliance_percent == null ? '–' : `${stats.sla_compliance_percent}%`)}{card('Avg feedback', stats.average_feedback ?? '–')}
      </div>
      <div className="rounded-gs bg-surface border p-4"><p className="font-semibold mb-2">Complaints, last 14 days</p>
        <div className="flex items-end gap-1 h-24">{stats.trend_14d.map((x) => <div key={x.date} title={`${x.date}: ${x.count}`} className="flex-1 bg-primary rounded-t" style={{ height: `${(x.count / max) * 100}%`, minHeight: 2 }} />)}</div></div>
      <div className="grid md:grid-cols-2 gap-4">
        <div className="rounded-gs bg-surface border p-4"><p className="font-semibold mb-2">By village</p>{Object.entries(stats.village_distribution).map(([k, v]) => <p key={k} className="flex justify-between"><span>{k}</span><b>{v}</b></p>)}</div>
        <div className="rounded-gs bg-surface border p-4"><p className="font-semibold mb-2">By category</p>{Object.entries(stats.category_distribution).map(([k, v]) => <p key={k} className="flex justify-between"><span>{label(k)}</span><b>{v}</b></p>)}</div>
        <div className="rounded-gs bg-surface border p-4 overflow-x-auto"><p className="font-semibold mb-2">Department workload</p><table className="w-full text-sm"><thead><tr className="text-left"><th>Dept</th><th>Assigned</th><th>In progress</th><th>Resolved</th><th>Breaches</th></tr></thead><tbody>{stats.department_workloads.map((d) => <tr key={d.department_id} className="border-t"><td><button type="button" onClick={() => onCard(`department:${d.department_id}`, d.department_name)} className="min-h-12 text-left underline text-primary">{d.department_name}</button></td><td>{d.total_assigned}</td><td>{d.in_progress}</td><td>{d.resolved}</td><td>{d.sla_breaches}</td></tr>)}</tbody></table></div>
        <div className="rounded-gs bg-surface border p-4 overflow-x-auto"><p className="font-semibold mb-2">Employee performance</p><table className="w-full text-sm"><thead><tr className="text-left"><th>Employee</th><th>Open</th><th>Resolved</th><th>Overdue</th></tr></thead><tbody>{stats.employee_performance.map((e) => <tr key={e.employee_id} className="border-t"><td><button type="button" onClick={() => onCard(`employee:${e.employee_id}`, e.employee_name)} className="min-h-12 text-left underline text-primary">{e.employee_name}</button></td><td>{e.open_assigned}</td><td>{e.resolved}</td><td>{e.overdue}</td></tr>)}</tbody></table></div>
      </div>
      {isAdmin && <button type="button" onClick={onSla} className="px-4 min-h-12 rounded-gs border bg-surface">Run SLA check now</button>}
    </section>
  );
}

function Detail({ c, senior, employees, gp, review, onChanged, fail }: {
  c: Complaint; senior: boolean; employees: AdminEmployee[]; gp: PublicPanchayat | null; review: boolean; onChanged: () => Promise<void>; fail: (e: unknown) => void;
}) {
  const [busy, setBusy] = useState(false);
  const [note, setNote] = useState('');
  const [resolution, setResolution] = useState('');
  const [files, setFiles] = useState<File[]>([]);
  const [verified, setVerified] = useState(c.audio?.transcript_verified || '');
  const [hist, setHist] = useState<Awaited<ReturnType<typeof getAssignmentHistory>> | null>(null);
  const [rv, setRv] = useState({ category: c.category, village_id: c.village_id ?? '', landmark: c.landmark || '', description: c.needs_review && c.status === 'PENDING_VERIFICATION' ? '' : c.clean_description, notes: '' });
  const [target, setTarget] = useState('');
  const [tr, setTr] = useState<(ComplaintTranslation & { lang: string }) | null>(null);
  const [trErr, setTrErr] = useState<string | null>(null);
  const run = async (fn: () => Promise<unknown>) => { setBusy(true); try { await fn(); await onChanged(); } catch (e) { fail(e); } finally { setBusy(false); } };
  useEffect(() => { getAssignmentHistory(c.id).then(setHist).catch(() => undefined); }, [c.id, c.updated_at]);

  const nexts = NEXT[c.status] || [];
  const deptEmployees = employees.filter((e) => e.department_id === c.assigned_department_id);
  const input = 'w-full min-h-12 rounded-gs border-2 border-ink/40 bg-surface p-2 text-base text-ink';
  const awaitingReview = c.needs_review;
  const corrected = [...(c.audio_clips ?? [])].reverse().find((x) => x.purpose === 'problem_corrected');

  return (
    <article className="rounded-gs bg-surface border p-5 space-y-4">
      <div className="flex flex-wrap items-center gap-2 justify-between"><h2 className="font-mono text-xl font-bold">{c.ticket_id}</h2><StatusBadge status={c.status} /></div>
      {c.is_escalated && <p className="flex items-center gap-2 text-amber-900 bg-amber-50 border border-amber-300 rounded-gs p-2"><AlertTriangle className="w-4 h-4" />Escalated (level {c.escalation_level}): {c.escalation_reason}</p>}
      <SLAProgressBar slaHours={c.sla_hours} slaDeadline={c.sla_deadline} status={c.status} />

      {c.audio && (
        <div className="rounded-gs border-2 border-primary bg-background p-4 space-y-3">
          <p className="font-semibold text-primary">Listen to what the citizen said {c.audio.sequence ? <span className="text-sm font-normal text-primary">(original complaint: recording {c.audio.sequence})</span> : null}</p>
          <p className="text-sm text-primary">Cannot understand the text below, or the transcription failed? Press Play to hear the original recording. It is visible only inside this complaint.</p>
          <AuthAudioPlayer audio={c.audio} />
          {(c.audio.transcript_original || c.original_transcript) && (
            <div className="rounded-gs bg-surface border p-3"><p className="text-sm text-ink">Transcript (speech recognition output)</p><p className="italic">{c.audio.transcript_original || c.original_transcript}</p></div>
          )}
          {corrected && (
            <div className="rounded-gs border-2 border-amber-400 bg-amber-50 p-3 space-y-2">
              <p className="font-semibold text-amber-950">The citizen corrected the problem statement (recording {corrected.sequence ?? '?'})</p>
              <AuthAudioPlayer audio={corrected} />
              {corrected.transcript_original && <p className="text-sm italic">“{corrected.transcript_original}”</p>}
            </div>
          )}
          {(c.audio_clips?.length ?? 0) > 1 && (
            <details open className="rounded-gs bg-surface border p-3">
              <summary className="cursor-pointer font-semibold text-sm">All recordings in this conversation ({c.audio_clips!.length})</summary>
              <ol className="space-y-3 pt-3">
                {c.audio_clips!.map((x) => (
                  <li key={x.id} className={`rounded-gs p-2 ${x.purpose === 'problem_corrected' ? 'bg-amber-50 border border-amber-300' : 'bg-background border'}`}>
                    <p className="text-sm font-semibold text-ink">{x.sequence ?? '?'}. {CLIP_LABEL[x.purpose ?? ''] ?? 'Recording'}{x.is_primary ? ' (original)' : ''}</p>
                    {x.transcript_original && <p className="text-sm italic text-ink mb-1">“{x.transcript_original}”</p>}
                    <AuthAudioPlayer audio={x} />
                  </li>
                ))}
              </ol>
            </details>
          )}
          {c.audio.transcription_status !== 'SUCCEEDED' && <p className="text-sm text-amber-900">Transcription {c.audio.transcription_status.toLowerCase()}{c.audio.transcript_error ? `: ${c.audio.transcript_error}` : ''}. Listen to the recording.</p>}
          {senior && !c.audio.deleted && (
            <div className="space-y-2">
              {c.audio.transcription_status !== 'SUCCEEDED' && <button type="button" disabled={busy} className="px-3 min-h-12 rounded-gs border bg-surface text-sm" onClick={() => run(() => retranscribeAudio(c.audio!.id))}><FileAudio className="inline w-4 h-4 mr-1" />Retry transcription</button>}
              <label className="block text-sm">Verified transcript (typed after listening)<textarea value={verified} onChange={(e) => setVerified(e.target.value)} rows={2} className={input} /></label>
              <button type="button" disabled={busy || verified.trim().length < 2} className="px-3 min-h-12 rounded-gs border bg-surface text-sm" onClick={() => run(() => saveVerifiedTranscript(c.audio!.id, verified))}>Save verified transcript</button>
            </div>
          )}
        </div>
      )}

      <dl className="grid sm:grid-cols-2 gap-3 text-sm">
        <div><dt className="text-ink/80">Citizen</dt><dd>{c.citizen_name} · {c.citizen_phone || 'no number given'}</dd></div>
        <div><dt className="text-ink/80">Location</dt><dd>{c.village_name}{c.ward_name ? `, ${c.ward_name}` : ''}{c.landmark ? ` · ${c.landmark}` : ''}</dd></div>
        <div><dt className="text-ink/80">Category / priority</dt><dd>{label(c.category)} · {c.priority}</dd></div>
        <div><dt className="text-ink/80">Department / officer</dt><dd>{c.department_name || '–'} · {c.employee_name || 'unassigned'}</dd></div>
      </dl>

      <div className="space-y-2">
        <p className="font-semibold">Complaint text</p>
        <div className="rounded-gs bg-background border border-primary/40 p-3"><p className="text-sm text-ink">Final (citizen approved)</p><p>{c.clean_description}</p></div>
        {c.ai_summary && c.ai_summary !== c.clean_description && <div className="rounded-gs bg-background border p-3"><p className="text-sm text-ink">AI summary (before citizen edit)</p><p>{c.ai_summary}</p></div>}
        {c.summary_translation_en && <div className="rounded-gs bg-background border p-3"><p className="text-sm text-ink">English translation (for officials)</p><p>{c.summary_translation_en}</p></div>}
      </div>

      <div className="rounded-gs border-2 border-ink/20 p-3 space-y-2">
        <p className="font-semibold">Translate this complaint for me</p>
        <div className="flex flex-wrap gap-2">{([['kn', 'ಕನ್ನಡ'], ['hi', 'हिंदी'], ['en', 'English']] as const).map(([l, n]) => (
          <button key={l} type="button" disabled={busy} className="min-h-12 px-4 rounded-gs border-2 border-primary text-primary bg-surface font-semibold" onClick={async () => { setTrErr(null); try { setTr({ ...(await translateComplaint(c.id, l)), lang: l }); } catch (e) { setTr(null); setTrErr(e instanceof ApiError ? e.message : 'Translation failed'); } }}>{n}</button>))}</div>
        {trErr && <p role="alert" className="text-danger font-semibold">{trErr}</p>}
        {tr && <div lang={tr.lang} className="rounded-gs bg-background border-2 border-ink/20 p-3"><p>{tr.description}</p>{tr.transcript && <p className="text-sm italic mt-1">{tr.transcript}</p>}{tr.same_language && <p className="text-sm mt-1">Already written in this language.</p>}</div>}
      </div>

      {c.attachments.length > 0 && <div className="flex flex-wrap gap-2">{c.attachments.map((a) => <div key={a.id}><p className="text-sm text-ink">{label(a.attachment_type)}</p><EvidenceImg url={a.file_url} /></div>)}</div>}

      {awaitingReview && senior && (
        <div className="rounded-gs border-2 border-amber-400 bg-amber-50 p-4 space-y-2">
          <p className="font-semibold">Manual review{c.review_reason ? `: ${c.review_reason}` : ''}</p>
          <p className="text-sm">Listen to the recording, then confirm or correct the details. Releasing routes the complaint to the responsible department.</p>
          <label className="block text-sm">Category<select value={rv.category} onChange={(e) => setRv({ ...rv, category: e.target.value })} className={input}>{(gp?.categories ?? []).map((k) => <option key={k.code} value={k.code}>{k.name_en}</option>)}</select></label>
          <label className="block text-sm">Village<select value={rv.village_id} onChange={(e) => setRv({ ...rv, village_id: e.target.value })} className={input}><option value="">Choose village</option>{(gp?.villages ?? []).map((v) => <option key={v.id} value={v.id}>{v.name}</option>)}</select></label>
          <label className="block text-sm">Landmark<input value={rv.landmark} onChange={(e) => setRv({ ...rv, landmark: e.target.value })} className={input} /></label>
          <label className="block text-sm">Complaint description<textarea rows={3} value={rv.description} onChange={(e) => setRv({ ...rv, description: e.target.value })} className={input} /></label>
          <label className="block text-sm">Review note<input value={rv.notes} onChange={(e) => setRv({ ...rv, notes: e.target.value })} className={input} /></label>
          <button type="button" disabled={busy || !rv.village_id || rv.description.trim().length < 5 || rv.notes.trim().length < 3} className="px-4 min-h-12 rounded-gs bg-primary text-primary-ink font-semibold disabled:opacity-50"
            onClick={() => run(() => reviewComplaint(c.id, { category: rv.category, village_id: rv.village_id || undefined, landmark: rv.landmark || undefined, clean_description: rv.description, transcript_verified: verified || undefined, notes: rv.notes }))}><CheckCircle2 className="inline w-4 h-4 mr-1" />Verify and route</button>
        </div>
      )}

      {!awaitingReview && c.status !== 'CLOSED' && (
        <div className="space-y-3 border-t pt-3">
          <p className="font-semibold">Update progress</p>
          <input value={note} onChange={(e) => setNote(e.target.value)} placeholder="Note (required when waiting for citizen)" className={input} />
          <div className="flex flex-wrap gap-2">
            {nexts.filter((s) => s !== 'RESOLVED' && (s !== 'CLOSED' || senior)).map((s) => (
              <button key={s} type="button" disabled={busy} className="px-4 min-h-12 rounded-gs border bg-surface font-semibold" onClick={() => run(async () => { await updateComplaintStatus(c.id, s, note || undefined); setNote(''); })}>{label(s)}</button>
            ))}
            <button type="button" disabled={busy || note.trim().length < 2} className="px-4 min-h-12 rounded-gs border" onClick={() => run(async () => { await addWorkNote(c.id, note); setNote(''); })}>Add work note</button>
          </div>
          {nexts.includes('RESOLVED') && (
            <div className="rounded-gs bg-background border p-3 space-y-2">
              <p className="font-semibold">Mark resolved</p>
              <textarea rows={2} value={resolution} onChange={(e) => setResolution(e.target.value)} placeholder="What was done? (required, at least 10 characters)" className={input} />
              <label className="flex items-center gap-2 text-sm"><Upload className="w-4 h-4" />Photo evidence<input type="file" accept="image/jpeg,image/png,image/webp" multiple onChange={(e) => setFiles(Array.from(e.target.files || []))} /></label>
              <button type="button" disabled={busy || resolution.trim().length < 10} className="px-4 min-h-12 rounded-gs bg-primary text-primary-ink font-semibold disabled:opacity-50"
                onClick={() => run(async () => { const urls: string[] = []; for (const f of files) urls.push((await uploadEvidence(f)).file_url); await updateComplaintStatus(c.id, 'RESOLVED', note || undefined, resolution, urls); setResolution(''); setFiles([]); })}>Resolve</button>
            </div>
          )}
          {nexts.includes('CLOSED') && senior && <button type="button" disabled={busy} className="px-4 min-h-12 rounded-gs bg-primary text-primary-ink font-semibold" onClick={() => run(() => updateComplaintStatus(c.id, 'CLOSED', note || 'Resolution verified'))}>Verify and close</button>}
        </div>
      )}

      {senior && !awaitingReview && c.assigned_department_id && (
        <div className="border-t pt-3 space-y-2">
          <p className="font-semibold">Reassign</p>
          <div className="flex gap-2"><select value={target} onChange={(e) => setTarget(e.target.value)} className={input} aria-label="Employee"><option value="">Choose employee</option>{deptEmployees.map((e) => <option key={e.id} value={e.id}>{e.full_name} ({e.open_complaints} open)</option>)}</select>
            <button type="button" disabled={!target || busy} className="px-4 min-h-12 rounded-gs border-2 border-ink/40" onClick={() => run(async () => { await assignComplaint(c.id, undefined, target, note || undefined); setTarget(''); })}>Assign</button></div>
        </div>
      )}

      {c.resolution_notes && <p className="rounded-gs bg-background border border-primary/40 p-3"><b>Resolution:</b> {c.resolution_notes}</p>}
      {c.feedback_rating && <p className="text-sm">Citizen feedback: {c.feedback_rating}/5 {c.feedback_text}</p>}
      {hist && (hist.assignments.length > 0 || hist.escalations.length > 0) && (
        <details className="text-sm"><summary className="cursor-pointer font-semibold">Assignment and escalation history</summary>
          <ul className="mt-2 space-y-1">{hist.assignments.map((a, i) => <li key={`a${i}`}>{new Date(a.at).toLocaleString()} · {a.by || 'system'} · {a.reason || 'assigned'}</li>)}{hist.escalations.map((a, i) => <li key={`e${i}`} className="text-amber-900">{new Date(a.at).toLocaleString()} · escalated to {label(a.to_role)} · {a.reason}</li>)}</ul></details>
      )}
      <TimelineView events={c.events} />
    </article>
  );
}
