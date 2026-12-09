'use client';

import React, { useCallback, useEffect, useState } from 'react';
import { useRouter } from 'next/navigation';
import { Loader2 } from 'lucide-react';
import { OfficialHeader } from '../../../components/OfficialHeader';
import { ApiError, getStoredUser, getTalukNames, getTalukSummary, getTalukTree } from '../../../lib/api';
import type { AuthSession, TalukSummary, TalukTree } from '../../../lib/types';

const label = (s: string) => s.replace(/_/g, ' ').toLowerCase().replace(/^\w/, (c) => c.toUpperCase());

export default function TalukPage() {
  const router = useRouter();
  const [user, setUser] = useState<AuthSession | null>(null);
  const [names, setNames] = useState<string[]>([]);
  const [taluk, setTaluk] = useState('');
  const [sum, setSum] = useState<TalukSummary | null>(null);
  const [tree, setTree] = useState<TalukTree | null>(null);
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState<string | null>(null);

  const fail = useCallback((e: unknown) => {
    if (e instanceof ApiError && e.status === 401) { router.push('/official/login'); return; }
    setErr(e instanceof ApiError ? (e.status === 0 ? 'No internet connection' : e.message) : 'Something went wrong');
  }, [router]);

  const load = useCallback(async (u: AuthSession, t: string) => {
    const isAdmin = u.role === 'PANCHAYAT_ADMIN' || u.role === 'SYSTEM_ADMIN';
    if (isAdmin && !t) return;   // an administrator picks the taluk first
    setBusy(true); setErr(null);
    try { const [s, tr] = await Promise.all([getTalukSummary(isAdmin ? t : undefined), getTalukTree(isAdmin ? t : undefined)]); setSum(s); setTree(tr); }
    catch (e) { fail(e); } finally { setBusy(false); }
  }, [fail]);

  useEffect(() => {
    const u = getStoredUser();
    if (!u) { router.push('/official/login'); return; }
    const isAdmin = u.role === 'PANCHAYAT_ADMIN' || u.role === 'SYSTEM_ADMIN';
    if (u.role !== 'TALUK_OFFICER' && !isAdmin) { router.push('/official/dashboard'); return; }
    setUser(u);
    if (isAdmin) getTalukNames().then((n) => { setNames(n); if (n[0]) setTaluk(n[0]); }).catch(fail);
    else void load(u, '');
  }, [router, load, fail]);
  useEffect(() => { if (user && taluk) void load(user, taluk); }, [user, taluk, load]);

  if (!user) return <p className="p-10 flex justify-center"><Loader2 className="w-8 h-8 animate-spin" role="img" aria-label="Loading" /></p>;
  const stat = (k: string, v: number, warn = false) => <div key={k} className={`rounded-gs border-2 p-4 bg-surface ${warn && v > 0 ? 'border-danger' : 'border-ink/20'}`}><p className="text-base">{k}</p><p className="text-3xl font-bold">{v}{warn && v > 0 ? ' ⚠' : ''}</p></div>;

  return (
    <div className="min-h-screen bg-background text-ink">
      <OfficialHeader title={`Taluk view${sum ? `: ${sum.taluk}` : ''}`} />
      <main className="max-w-6xl mx-auto p-4 space-y-4">
        <p className="text-base">Read only. You can see the status of complaints in this taluk but cannot change them.</p>
        {err && <p role="alert" className="rounded-gs border-2 border-danger bg-surface p-3 text-danger font-semibold">{err}</p>}
        {user.role !== 'TALUK_OFFICER' && <label className="block text-base font-semibold sm:w-72">Taluk<select value={taluk} onChange={(e) => setTaluk(e.target.value)} className="w-full min-h-12 rounded-gs border-2 border-ink/40 bg-surface p-2 mt-1">{names.map((n) => <option key={n} value={n}>{n}</option>)}</select></label>}
        {busy && <Loader2 className="w-6 h-6 animate-spin" role="img" aria-label="Loading" />}
        {sum && (
          <>
            <div className="grid grid-cols-2 md:grid-cols-5 gap-3">{stat('Total', sum.total)}{stat('Open', sum.open)}{stat('Resolved or closed', sum.resolved_or_closed)}{stat('Overdue', sum.overdue, true)}{stat('Needs review', sum.needs_review, true)}</div>
            <div className="grid md:grid-cols-2 gap-4">
              <section className="rounded-gs bg-surface border-2 border-ink/20 p-4" aria-label="By status"><h2 className="font-bold text-lg mb-2">By status</h2>{Object.entries(sum.by_status).map(([k, v]) => <p key={k} className="flex justify-between"><span>{label(k)}</span><b>{v}</b></p>)}</section>
              <section className="rounded-gs bg-surface border-2 border-ink/20 p-4" aria-label="By category"><h2 className="font-bold text-lg mb-2">By category</h2>{Object.entries(sum.by_category).map(([k, v]) => <p key={k} className="flex justify-between"><span>{label(k)}</span><b>{v}</b></p>)}</section>
              <section className="rounded-gs bg-surface border-2 border-ink/20 p-4 overflow-x-auto" aria-label="By department"><h2 className="font-bold text-lg mb-2">By department</h2><table className="w-full text-left"><thead><tr><th scope="col">Department</th><th scope="col">Total</th><th scope="col">Resolved</th></tr></thead><tbody>{Object.entries(sum.by_department).map(([k, v]) => <tr key={k} className="border-t-2 border-ink/10"><td>{k}</td><td>{v.total}</td><td>{v.resolved}</td></tr>)}</tbody></table></section>
              <section className="rounded-gs bg-surface border-2 border-ink/20 p-4" aria-label="By village"><h2 className="font-bold text-lg mb-2">By village</h2>{Object.entries(sum.by_village).map(([k, v]) => <p key={k} className="flex justify-between"><span>{k}</span><b>{v}</b></p>)}</section>
            </div>
          </>
        )}
        {tree && (
          <section className="space-y-3" aria-label="Panchayats and villages">
            <h2 className="text-xl font-bold">Gram Panchayats and villages</h2>
            {tree.panchayats.map((g, i) => (
              <details key={g.gram_panchayat_id ?? i} open className="rounded-gs bg-surface border-2 border-ink/20 p-3">
                <summary className="cursor-pointer min-h-12 flex flex-wrap items-center gap-x-4 font-bold text-lg">{g.name}<span className="font-normal text-base">Total {g.total} · Open {g.open} · Overdue {g.overdue}{g.overdue > 0 ? ' ⚠' : ''}</span></summary>
                <ul className="pt-2 space-y-1">{g.villages.map((v) => <li key={v.id} className="flex flex-wrap justify-between gap-2 border-t-2 border-ink/10 py-2"><span>{v.name}</span><span>Total {v.total} · Open {v.open} · Overdue {v.overdue}{v.overdue > 0 ? ' ⚠' : ''}</span></li>)}</ul>
              </details>))}
          </section>
        )}
      </main>
    </div>
  );
}
