'use client';

import React, { useCallback, useEffect, useState } from 'react';
import { useRouter } from 'next/navigation';
import { Loader2 } from 'lucide-react';
import { OfficialHeader } from '../../../components/OfficialHeader';
import { ApiError, appointmentAction, assignAppointment, forwardAppointment, getStoredUser, listAppointmentDesk, listAppointments, listEmployees } from '../../../lib/api';
import type { Appointment, AdminEmployee, AuthSession } from '../../../lib/types';

const STATUSES = ['', 'REQUESTED', 'CONFIRMED', 'COMPLETED', 'CANCELLED', 'FORWARDED'];
const label = (s: string) => s.replace(/_/g, ' ').toLowerCase().replace(/^\w/, (c) => c.toUpperCase());
const input = 'w-full min-h-12 rounded-gs border-2 border-ink/40 bg-surface p-2 text-base text-ink';
const btn = 'min-h-12 px-4 rounded-gs font-semibold border-2 border-primary text-primary bg-surface disabled:opacity-50';

export default function AppointmentsPage() {
  const router = useRouter();
  const [user, setUser] = useState<AuthSession | null>(null);
  const [tab, setTab] = useState<'list' | 'desk'>('list');
  const [date, setDate] = useState('');
  const [status, setStatus] = useState('');
  const [items, setItems] = useState<Appointment[]>([]);
  const [employees, setEmployees] = useState<AdminEmployee[]>([]);
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState<string | null>(null);
  const [note, setNote] = useState<Record<string, string>>({});
  const [pick, setPick] = useState<Record<string, string>>({});

  const senior = !!user && ['SUPERVISOR', 'PANCHAYAT_ADMIN', 'SYSTEM_ADMIN'].includes(user.role);

  const fail = useCallback((e: unknown) => {
    if (e instanceof ApiError && e.status === 401) { router.push('/official/login'); return; }
    setErr(e instanceof ApiError ? (e.status === 0 ? 'No internet connection' : e.message) : 'Something went wrong');
  }, [router]);

  const load = useCallback(async (u: AuthSession, which: 'list' | 'desk') => {
    setBusy(true); setErr(null);
    try { setItems(which === 'desk' ? await listAppointmentDesk() : await listAppointments(date || undefined, status || undefined)); if (['SUPERVISOR', 'PANCHAYAT_ADMIN', 'SYSTEM_ADMIN'].includes(u.role)) setEmployees(await listEmployees()); }
    catch (e) { fail(e); } finally { setBusy(false); }
  }, [date, status, fail]);

  useEffect(() => {
    const u = getStoredUser();
    if (!u) { router.push('/official/login'); return; }
    if (u.role === 'TALUK_OFFICER') { router.push('/official/taluk'); return; }
    setUser(u); void load(u, tab);
  }, [load, router, tab]);

  const run = async (fn: () => Promise<unknown>) => { setBusy(true); setErr(null); try { await fn(); if (user) await load(user, tab); } catch (e) { fail(e); } finally { setBusy(false); } };

  if (!user) return <p className="p-10 flex justify-center"><Loader2 className="w-8 h-8 animate-spin" role="img" aria-label="Loading" /></p>;

  return (
    <div className="min-h-screen bg-background text-ink">
      <OfficialHeader title="Appointments" />
      <main className="max-w-5xl mx-auto p-4 space-y-4">
        {err && <p role="alert" className="rounded-gs bg-surface border-2 border-danger p-3 text-danger font-semibold">{err}</p>}
        <div className="flex flex-wrap gap-2" role="group" aria-label="View">
          <button type="button" aria-pressed={tab === 'list'} onClick={() => setTab('list')} className={`min-h-12 px-4 rounded-gs font-semibold ${tab === 'list' ? 'bg-primary text-primary-ink' : 'bg-surface border-2 border-ink/30'}`}>{user.role === 'EMPLOYEE' ? 'My visits' : 'All visits'}</button>
          {senior && <button type="button" aria-pressed={tab === 'desk'} onClick={() => setTab('desk')} className={`min-h-12 px-4 rounded-gs font-semibold ${tab === 'desk' ? 'bg-primary text-primary-ink' : 'bg-surface border-2 border-ink/30'}`}>Desk: forwarded and unassigned</button>}
        </div>
        {tab === 'list' && (
          <div className="grid sm:grid-cols-2 gap-3">
            <label className="block text-base font-semibold">Date<input type="date" value={date} onChange={(e) => setDate(e.target.value)} className={`${input} mt-1`} /></label>
            <label className="block text-base font-semibold">Status<select value={status} onChange={(e) => setStatus(e.target.value)} className={`${input} mt-1`}>{STATUSES.map((s) => <option key={s} value={s}>{s ? label(s) : 'All'}</option>)}</select></label>
          </div>
        )}
        {busy && <Loader2 className="w-6 h-6 animate-spin" role="img" aria-label="Loading" />}
        {items.length === 0 && !busy && <p className="text-lg">No visits to show.</p>}
        <ul className="space-y-3">
          {items.map((a) => (
            <li key={a.id} className="rounded-gs bg-surface border-2 border-ink/20 p-4 space-y-2">
              <div className="flex flex-wrap justify-between gap-2"><p className="text-lg font-bold">{new Date(a.date).toLocaleDateString()} · token {a.serial_number}</p><span className="rounded-full border-2 border-primary px-3 py-0.5 font-semibold">{label(a.status)}</span></div>
              <p className="text-lg">{a.citizen_name}{a.citizen_phone ? ` · ${a.citizen_phone}` : ''}</p>
              <p className="text-base">{a.purpose}</p>
              {a.forwarded_reason && <p className="rounded-gs border-2 border-accent bg-accent/30 p-2 text-base"><b>Forwarded because:</b> {a.forwarded_reason}</p>}
              {a.admin_note && <p className="text-base"><b>Note:</b> {a.admin_note}</p>}
              <div className="flex flex-wrap gap-2 items-end">
                {a.status === 'REQUESTED' && <button type="button" disabled={busy} className={btn} onClick={() => run(() => appointmentAction(a.id, 'confirm'))}>Confirm</button>}
                {a.status === 'CONFIRMED' && <button type="button" disabled={busy} className={btn} onClick={() => run(() => appointmentAction(a.id, 'complete'))}>Mark completed</button>}
                {['REQUESTED', 'CONFIRMED', 'FORWARDED'].includes(a.status) && <button type="button" disabled={busy} className="min-h-12 px-4 rounded-gs font-semibold border-2 border-danger text-danger bg-surface" onClick={() => run(() => appointmentAction(a.id, 'cancel', note[a.id] || undefined))}>Cancel</button>}
              </div>
              {['REQUESTED', 'CONFIRMED', 'FORWARDED'].includes(a.status) && (
                <label className="block text-sm font-semibold">{user.role === 'EMPLOYEE' ? 'Reason (needed to forward, 5 or more characters) or cancel note' : 'Note (optional)'}
                  <input value={note[a.id] ?? ''} onChange={(e) => setNote({ ...note, [a.id]: e.target.value })} maxLength={500} className={`${input} mt-1`} /></label>
              )}
              {user.role === 'EMPLOYEE' && ['REQUESTED', 'CONFIRMED'].includes(a.status) && (
                <button type="button" disabled={busy || (note[a.id] ?? '').trim().length < 5} className={btn} onClick={() => run(() => forwardAppointment(a.id, (note[a.id] ?? '').trim()))}>Forward to the office manager</button>
              )}
              {senior && ['REQUESTED', 'FORWARDED'].includes(a.status) && (
                <div className="flex flex-wrap gap-2">
                  <select value={pick[a.id] ?? ''} onChange={(e) => setPick({ ...pick, [a.id]: e.target.value })} aria-label="Assign to officer" className={`${input} sm:w-72`}><option value="">Assign to officer…</option>{employees.map((e) => <option key={e.id} value={e.id}>{e.full_name} ({e.department_name})</option>)}</select>
                  <button type="button" disabled={busy || !pick[a.id]} className={btn} onClick={() => run(() => assignAppointment(a.id, pick[a.id], note[a.id] || undefined))}>Assign</button>
                </div>
              )}
            </li>
          ))}
        </ul>
      </main>
    </div>
  );
}
