'use client';

import React, { useCallback, useEffect, useState } from 'react';
import { useRouter } from 'next/navigation';
import { AlertCircle, CheckCircle2, Loader2 } from 'lucide-react';
import { OfficialHeader } from '../../../components/OfficialHeader';
import {
  ApiError, createEmployee, createTalukOfficer, getDepartmentReports, getDiagnostics, getEmployeeFormOptions, getStoredUser, listEmployees, listMessages,
  purgeExpiredAudio, purgeExpiredPhotos, resetUserPassword, retryFailedMessages, setUserActive,
} from '../../../lib/api';
import type { AdminEmployee, DepartmentReport, Diagnostics, EmployeeFormOptions, MessageRecord } from '../../../lib/types';

type Tab = 'reports' | 'team' | 'messages' | 'system';
const label = (s: string) => s.replace(/_/g, ' ').toLowerCase().replace(/^\w/, (c) => c.toUpperCase());
const input = 'w-full min-h-12 rounded-gs border-2 border-ink/40 bg-surface p-2 text-base text-ink';
const card = 'rounded-gs bg-surface border-2 border-ink/20 p-5 space-y-3';
const btn = 'min-h-12 px-4 rounded-gs bg-primary text-primary-ink font-semibold disabled:opacity-50';
const outline = 'min-h-12 px-4 rounded-gs border-2 border-primary text-primary bg-surface font-semibold disabled:opacity-50';
const EMPTY_EMP = { username: '', full_name: '', phone: '', initial_password: '', department_id: '', village_id: '', designation: '', employee_code: '', role: 'EMPLOYEE' };
const EMPTY_TO = { username: '', full_name: '', phone: '', initial_password: '', taluk: '' };

export default function AdminToolsPage() {
  const router = useRouter();
  const [tab, setTab] = useState<Tab>('reports');
  const [ready, setReady] = useState(false);
  const [busy, setBusy] = useState(false);
  const [msg, setMsg] = useState<string | null>(null);
  const [err, setErr] = useState<string | null>(null);
  const [reports, setReports] = useState<DepartmentReport[]>([]);
  const [opts, setOpts] = useState<EmployeeFormOptions | null>(null);
  const [staff, setStaff] = useState<AdminEmployee[]>([]);
  const [emp, setEmp] = useState(EMPTY_EMP);
  const [to, setTo] = useState(EMPTY_TO);
  const [newPw, setNewPw] = useState<Record<string, string>>({});
  const [messages, setMessages] = useState<MessageRecord[]>([]);
  const [msgFilter, setMsgFilter] = useState('');
  const [diag, setDiag] = useState<Diagnostics | null>(null);

  const fail = useCallback((e: unknown) => {
    if (e instanceof ApiError && e.status === 401) { router.push('/official/login'); return; }
    setErr(e instanceof ApiError ? (e.status === 0 ? 'No internet connection' : e.message) : 'Something went wrong');
  }, [router]);

  const loadTab = useCallback(async (t: Tab) => {
    setBusy(true); setErr(null);
    try {
      if (t === 'reports') setReports(await getDepartmentReports());
      if (t === 'team') { const [o, s] = await Promise.all([getEmployeeFormOptions(), listEmployees()]); setOpts(o); setStaff(s); }
      if (t === 'messages') setMessages(await listMessages(msgFilter || undefined));
      if (t === 'system') setDiag(await getDiagnostics());
    } catch (e) { fail(e); } finally { setBusy(false); }
  }, [fail, msgFilter]);

  useEffect(() => {
    const u = getStoredUser();
    if (!u) { router.push('/official/login'); return; }
    if (u.role !== 'PANCHAYAT_ADMIN' && u.role !== 'SYSTEM_ADMIN') { router.push('/official/dashboard'); return; }
    setReady(true);
  }, [router]);
  useEffect(() => { if (ready) void loadTab(tab); }, [ready, tab, loadTab]);

  const act = async (fn: () => Promise<unknown>, ok: string, then?: () => void) => {
    setBusy(true); setErr(null); setMsg(null);
    try { await fn(); setMsg(ok); then?.(); await loadTab(tab); } catch (e) { fail(e); } finally { setBusy(false); }
  };

  if (!ready) return <p className="p-10 flex justify-center"><Loader2 className="w-8 h-8 animate-spin" role="img" aria-label="Loading" /></p>;

  const tabBtn = (k: Tab, text: string) => <button key={k} type="button" aria-pressed={tab === k} onClick={() => { setTab(k); setMsg(null); }} className={`min-h-12 px-4 rounded-gs font-semibold ${tab === k ? 'bg-primary text-primary-ink' : 'bg-surface border-2 border-ink/30'}`}>{text}</button>;

  return (
    <div className="min-h-screen bg-background text-ink">
      <OfficialHeader title="Admin tools" />
      <main className="max-w-6xl mx-auto p-4 space-y-4">
        <nav aria-label="Sections" className="flex flex-wrap gap-2">{tabBtn('reports', 'Department reports')}{tabBtn('team', 'Team and logins')}{tabBtn('messages', 'Citizen messages')}{tabBtn('system', 'System check')}</nav>
        {msg && <p role="status" className="rounded-gs border-2 border-primary bg-surface p-3 font-semibold flex gap-2"><CheckCircle2 className="w-5 h-5 shrink-0" aria-hidden="true" />{msg}</p>}
        {err && <p role="alert" className="rounded-gs border-2 border-danger bg-surface p-3 text-danger font-semibold flex gap-2"><AlertCircle className="w-5 h-5 shrink-0" aria-hidden="true" />{err}</p>}
        {busy && <Loader2 className="w-6 h-6 animate-spin" role="img" aria-label="Loading" />}

        {tab === 'reports' && (
          <section className="space-y-3" aria-label="Department reports">
            {reports.map((d) => (
              <article key={d.department_id} className={card}>
                <h2 className="text-lg font-bold">{d.department_name} <span className="text-base font-normal">({d.employees} officers)</span></h2>
                <dl className="grid grid-cols-2 md:grid-cols-5 gap-3">
                  {([['Total', d.total], ['Open', d.open], ['Resolved or closed', d.resolved_or_closed], ['Overdue now', d.overdue_now], ['Average time to resolve', d.average_resolution_hours == null ? '–' : `${d.average_resolution_hours} h`], ['On time (SLA)', d.sla_compliance_percent == null ? '–' : `${d.sla_compliance_percent}%`]] as const).map(([k, v]) => (
                    <div key={k} className={`rounded-gs border-2 p-3 ${k === 'Overdue now' && Number(v) > 0 ? 'border-danger' : 'border-ink/20'}`}><dt className="text-sm">{k}</dt><dd className="text-2xl font-bold">{v}{k === 'Overdue now' && Number(v) > 0 ? ' ⚠' : ''}</dd></div>))}
                </dl>
                <div className="flex flex-wrap gap-2">{Object.entries(d.by_status).map(([k, v]) => <span key={k} className="rounded-full border-2 border-ink/30 px-3 py-0.5 text-base">{label(k)}: <b>{v}</b></span>)}</div>
                <div className="flex flex-wrap gap-2">{Object.entries(d.by_category).map(([k, v]) => <span key={k} className="rounded-full border-2 border-primary/50 px-3 py-0.5 text-base">{label(k)}: <b>{v}</b></span>)}</div>
              </article>))}
            {reports.length === 0 && !busy && <p className="text-lg">No departments yet.</p>}
          </section>
        )}

        {tab === 'team' && opts && (
          <div className="grid lg:grid-cols-2 gap-4">
            <section className={card} aria-label="Add an employee">
              <h2 className="text-lg font-bold">Add an employee</h2>
              <p className="text-base">{opts.password_rules}</p>
              {([['username', 'Username'], ['full_name', 'Full name'], ['phone', 'Mobile number (10 digits)'], ['initial_password', 'First password'], ['designation', 'Designation'], ['employee_code', 'Employee code']] as const).map(([k, l]) => (
                <label key={k} className="block text-base font-semibold">{l}<input type={k === 'initial_password' ? 'password' : 'text'} autoComplete="off" inputMode={k === 'phone' ? 'numeric' : 'text'} value={emp[k]} onChange={(e) => setEmp({ ...emp, [k]: e.target.value })} className={`${input} mt-1`} /></label>))}
              <label className="block text-base font-semibold">Role<select value={emp.role} onChange={(e) => setEmp({ ...emp, role: e.target.value })} className={`${input} mt-1`}>{opts.roles.map((r) => <option key={r} value={r}>{label(r)}</option>)}</select></label>
              <label className="block text-base font-semibold">Department<select value={emp.department_id} onChange={(e) => setEmp({ ...emp, department_id: e.target.value })} className={`${input} mt-1`}><option value="">Choose…</option>{opts.departments.map((d) => <option key={d.id} value={d.id}>{d.name}</option>)}</select></label>
              <label className="block text-base font-semibold">Village (optional)<select value={emp.village_id} onChange={(e) => setEmp({ ...emp, village_id: e.target.value })} className={`${input} mt-1`}><option value="">Any village</option>{opts.villages.map((v) => <option key={v.id} value={v.id}>{v.name}</option>)}</select></label>
              <button type="button" className={btn} disabled={busy || !emp.username || !emp.full_name || !/^[6-9]\d{9}$/.test(emp.phone) || !emp.initial_password || !emp.department_id || !emp.designation || !emp.employee_code}
                onClick={() => act(() => createEmployee({ ...emp, village_id: emp.village_id || undefined }), 'Employee added. They must change the password at first sign-in.', () => setEmp(EMPTY_EMP))}>Add employee</button>

              <h2 className="text-lg font-bold pt-4 border-t-2 border-ink/15">Add a taluk officer (read only)</h2>
              {([['username', 'Username'], ['full_name', 'Full name'], ['phone', 'Mobile number (10 digits)'], ['initial_password', 'First password'], ['taluk', 'Taluk']] as const).map(([k, l]) => (
                <label key={k} className="block text-base font-semibold">{l}<input type={k === 'initial_password' ? 'password' : 'text'} autoComplete="off" inputMode={k === 'phone' ? 'numeric' : 'text'} value={to[k]} onChange={(e) => setTo({ ...to, [k]: e.target.value })} className={`${input} mt-1`} /></label>))}
              <button type="button" className={btn} disabled={busy || !to.username || !to.full_name || !/^[6-9]\d{9}$/.test(to.phone) || !to.initial_password || !to.taluk} onClick={() => act(() => createTalukOfficer(to), 'Taluk officer added.', () => setTo(EMPTY_TO))}>Add taluk officer</button>
            </section>

            <section className={card} aria-label="Team">
              <h2 className="text-lg font-bold">Team ({staff.length})</h2>
              <ul className="space-y-3">
                {staff.map((s) => (
                  <li key={s.id} className="rounded-gs border-2 border-ink/20 p-3 space-y-2">
                    <p className="font-bold">{s.full_name} <span className="font-normal">· {s.designation} · {s.department_name}</span></p>
                    <div className="flex flex-wrap gap-2">
                      <button type="button" className={outline} disabled={busy} onClick={() => act(() => setUserActive(s.user_id, false), `${s.full_name} can no longer sign in.`)}>Deactivate</button>
                      <button type="button" className={outline} disabled={busy} onClick={() => act(() => setUserActive(s.user_id, true), `${s.full_name} can sign in again.`)}>Reactivate</button>
                    </div>
                    <div className="flex flex-wrap gap-2">
                      <input type="password" autoComplete="off" placeholder="New password" aria-label={`New password for ${s.full_name}`} value={newPw[s.user_id] ?? ''} onChange={(e) => setNewPw({ ...newPw, [s.user_id]: e.target.value })} className={`${input} sm:w-56`} />
                      <button type="button" className={outline} disabled={busy || !(newPw[s.user_id] ?? '')} onClick={() => act(() => resetUserPassword(s.user_id, newPw[s.user_id]), 'Password reset. They must change it at next sign-in.', () => setNewPw({ ...newPw, [s.user_id]: '' }))}>Reset password</button>
                    </div>
                  </li>))}
              </ul>
            </section>
          </div>
        )}

        {tab === 'messages' && (
          <section className={card} aria-label="Citizen messages">
            <div className="flex flex-wrap gap-2 items-end">
              <label className="block text-base font-semibold">Status<select value={msgFilter} onChange={(e) => setMsgFilter(e.target.value)} className={`${input} mt-1 sm:w-64`}><option value="">All</option><option value="SENT">Sent</option><option value="FAILED">Failed</option><option value="NOT_SENT_NO_PROVIDER">Not sent (no provider)</option></select></label>
              <button type="button" className={outline} onClick={() => loadTab('messages')}>Refresh</button>
              <button type="button" className={btn} disabled={busy} onClick={() => act(() => retryFailedMessages(), 'Failed messages were sent again.')}>Resend failed messages</button>
            </div>
            <div className="overflow-x-auto"><table className="w-full text-left text-base"><thead><tr><th className="p-2" scope="col">When</th><th className="p-2" scope="col">Channel</th><th className="p-2" scope="col">To</th><th className="p-2" scope="col">Message</th><th className="p-2" scope="col">Status</th></tr></thead>
              <tbody>{messages.map((m) => <tr key={m.id} className="border-t-2 border-ink/10"><td className="p-2">{m.at ? new Date(m.at).toLocaleString() : '–'}</td><td className="p-2">{m.channel}</td><td className="p-2 font-mono">{m.to}</td><td className="p-2">{label(m.template_code)}</td><td className={`p-2 font-bold ${m.status === 'FAILED' ? 'text-danger' : ''}`}>{m.status === 'FAILED' ? '✗ ' : m.status === 'SENT' ? '✓ ' : '– '}{label(m.status)}</td></tr>)}</tbody></table></div>
            {messages.length === 0 && !busy && <p className="text-lg">No messages.</p>}
          </section>
        )}

        {tab === 'system' && diag && (
          <div className="space-y-4">
            {diag.hints.length > 0 && <section className="rounded-gs border-2 border-accent bg-accent/30 p-4 space-y-1" aria-label="What to fix"><h2 className="text-lg font-bold">What to fix</h2><ul className="list-disc pl-5">{diag.hints.map((h, i) => <li key={i} className="text-lg">{h}</li>)}</ul></section>}
            <section className={card} aria-label="Providers">
              <h2 className="text-lg font-bold">Providers and switches</h2>
              <dl className="grid sm:grid-cols-2 md:grid-cols-3 gap-3">
                {([['Speech to text', diag.stt_provider], ['Text to speech', diag.tts_provider], ['Language model', diag.llm_provider], ['Sarvam key set', diag.sarvam_key_set], ['ffmpeg installed', diag.ffmpeg_installed], ['Messaging', `${diag.messaging_provider} (${diag.messaging_ready ? 'ready' : 'not ready'})`], ['Redis rate limit', diag.redis_rate_limit], ['Cookie login', diag.cookie_login]] as const).map(([k, v]) => (
                  <div key={k} className="rounded-gs border-2 border-ink/20 p-3"><dt className="text-sm">{k}</dt><dd className="text-lg font-bold">{typeof v === 'boolean' ? (v ? '✓ Yes' : '✗ No') : v}</dd></div>))}
              </dl>
              <h3 className="font-semibold pt-2">Last 24 hours: transcriptions</h3>
              <div className="flex flex-wrap gap-2">{Object.entries(diag.last_24h_transcriptions).map(([k, v]) => <span key={k} className="rounded-full border-2 border-ink/30 px-3 py-0.5">{label(k)}: <b>{v}</b></span>)}</div>
              {diag.last_24h_errors.length > 0 && <ul className="space-y-1">{diag.last_24h_errors.map((e, i) => <li key={i} className="text-danger font-semibold">{e.count} × {e.error}</li>)}</ul>}
            </section>
            <section className={card} aria-label="Clean-up">
              <h2 className="text-lg font-bold">Clean-up</h2>
              <p className="text-base">Remove recordings and photos that passed their keeping period. Complaints are not deleted.</p>
              <div className="flex flex-wrap gap-2">
                <button type="button" className={outline} disabled={busy} onClick={() => { if (window.confirm('Delete expired recordings now?')) void act(() => purgeExpiredAudio(), 'Expired recordings removed.'); }}>Remove expired recordings</button>
                <button type="button" className={outline} disabled={busy} onClick={() => { if (window.confirm('Delete expired photos now?')) void act(() => purgeExpiredPhotos(), 'Expired photos removed.'); }}>Remove expired photos</button>
              </div>
            </section>
          </div>
        )}
      </main>
    </div>
  );
}
