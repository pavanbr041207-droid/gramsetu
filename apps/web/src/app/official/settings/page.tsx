'use client';

import React, { useCallback, useEffect, useState } from 'react';
import Link from 'next/link';
import { useRouter } from 'next/navigation';
import { ArrowLeft, Loader2 } from 'lucide-react';
import {
  ApiError, addWard, createCategory, createPanchayat, createVillage, getStoredUser, leaderPhotoUrl, listAdminCategories, listAdminPanchayats,
  listDepartments, listRoutingRules, listVillages, updateCategory, updatePanchayat, updateRoutingRule, uploadPanchayatImage,
} from '../../../lib/api';
import { AdminCategory, AdminPanchayat, Department, RoutingRule, Village } from '../../../lib/types';

const input = 'w-full rounded-lg border p-2';
const card = 'rounded-xl bg-white border p-5 space-y-3';
const btn = 'px-4 min-h-10 rounded-lg bg-emerald-800 text-white font-semibold disabled:opacity-50';

export default function SettingsPage() {
  const router = useRouter();
  const [gps, setGps] = useState<AdminPanchayat[]>([]);
  const [villages, setVillages] = useState<Village[]>([]);
  const [cats, setCats] = useState<AdminCategory[]>([]);
  const [rules, setRules] = useState<RoutingRule[]>([]);
  const [deps, setDeps] = useState<Department[]>([]);
  const [msg, setMsg] = useState<string | null>(null);
  const [err, setErr] = useState<string | null>(null);
  const [ready, setReady] = useState(false);
  const [photoKey, setPhotoKey] = useState(0);
  const [form, setForm] = useState<Partial<AdminPanchayat>>({});
  const [newVillage, setNewVillage] = useState({ name: '', code: '', name_kn: '', name_hi: '' });
  const [newCat, setNewCat] = useState({ code: '', name_en: '', name_kn: '', name_hi: '', description: '' });
  const [ward, setWard] = useState({ villageId: '', number: '', name: '' });

  const fail = useCallback((e: unknown) => {
    if (e instanceof ApiError && e.status === 401) { router.push('/official/login'); return; }
    setErr(e instanceof ApiError ? e.message : 'Something went wrong');
  }, [router]);

  const load = useCallback(async () => {
    try {
      const [g, v, c, r, d] = await Promise.all([listAdminPanchayats(), listVillages(), listAdminCategories(), listRoutingRules(), listDepartments()]);
      setGps(g); setVillages(v); setCats(c); setRules(r); setDeps(d);
      setForm((f) => (f.id ? f : g[0] ?? {}));
      setReady(true);
    } catch (e) { fail(e); }
  }, [fail]);

  useEffect(() => {
    const u = getStoredUser();
    if (!u) { router.push('/official/login'); return; }
    if (u.role !== 'PANCHAYAT_ADMIN' && u.role !== 'SYSTEM_ADMIN') { router.push('/official/dashboard'); return; }
    void load();
  }, [load, router]);

  const act = async (fn: () => Promise<unknown>, ok: string) => { setErr(null); setMsg(null); try { await fn(); setMsg(ok); await load(); } catch (e) { fail(e); } };
  const gp = form as AdminPanchayat;

  if (!ready) return <p className="p-10 flex justify-center"><Loader2 className="w-8 h-8 animate-spin" /></p>;
  return (
    <div className="min-h-screen bg-slate-50">
      <header className="bg-emerald-900 text-white px-4 py-3 flex items-center gap-3"><Link href="/official/dashboard" className="inline-flex items-center gap-1 underline"><ArrowLeft className="w-4 h-4" />Dashboard</Link><h1 className="text-xl font-bold">Panchayat configuration</h1></header>
      <main className="max-w-4xl mx-auto p-4 space-y-5">
        {msg && <p role="status" className="rounded-lg bg-emerald-50 border border-emerald-300 p-3">{msg}</p>}
        {err && <p role="alert" className="rounded-lg bg-red-50 border border-red-300 p-3 text-red-900">{err}</p>}

        <section className={card}>
          <h2 className="text-lg font-bold">Gram Panchayat identity (shown on the citizen homepage)</h2>
          {gps.length === 0 && <p className="text-amber-900">No Panchayat exists yet. Create one below.</p>}
          <div className="grid sm:grid-cols-2 gap-3">
            {([['code', 'Code (e.g. HEBBAL-GP)'], ['name', 'Name (English)'], ['name_kn', 'Name (ಕನ್ನಡ)'], ['name_hi', 'Name (हिंदी)'], ['district', 'District'], ['taluk', 'Taluk'], ['leader_name', 'Leader name'], ['leader_designation', 'Leader designation'], ['contact_phone', 'Contact phone'], ['contact_email', 'Contact email'], ['office_address', 'Office address']] as const).map(([k, l]) => (
              <label key={k} className="text-sm block">{l}<input value={(form[k] as string) || ''} onChange={(e) => setForm({ ...form, [k]: e.target.value })} className={input} disabled={k === 'code' && !!gp.id} /></label>
            ))}
          </div>
          <fieldset className="flex gap-4 text-sm"><legend className="font-semibold">Languages offered</legend>
            {(['kn', 'hi', 'en'] as const).map((l) => { const cur = form.available_languages ?? ['kn', 'hi', 'en']; return <label key={l} className="flex items-center gap-1"><input type="checkbox" checked={cur.includes(l)} onChange={(e) => setForm({ ...form, available_languages: e.target.checked ? [...cur, l] : cur.filter((x) => x !== l) })} />{l.toUpperCase()}</label>; })}
          </fieldset>
          <button type="button" className={btn} disabled={!form.name || !form.code} onClick={() => act(() => gp.id ? updatePanchayat(gp.id, form) : createPanchayat(form), 'Saved')}>{gp.id ? 'Save identity' : 'Create Panchayat'}</button>
          {gp.id && (
            <div className="grid sm:grid-cols-2 gap-4 pt-2">
              <div className="space-y-2"><p className="font-semibold text-sm">Approved leader photograph</p>
                {gp.has_leader_photo && /* eslint-disable-next-line @next/next/no-img-element */ <img key={photoKey} src={`${leaderPhotoUrl(gp.id)}?v=${photoKey}`} alt="Leader" className="w-24 h-24 rounded-full object-cover border" />}
                <input type="file" accept="image/jpeg,image/png,image/webp" onChange={(e) => { const f = e.target.files?.[0]; if (f) void act(async () => { await uploadPanchayatImage(gp.id, 'leader-photo', f); setPhotoKey((k) => k + 1); }, 'Photo uploaded'); }} />
                <p className="text-xs text-gray-600">Upload only a photograph the leader has approved. Nothing is shown until you add one.</p></div>
              <div className="space-y-2"><p className="font-semibold text-sm">Official logo (optional)</p>
                <input type="file" accept="image/jpeg,image/png,image/webp" onChange={(e) => { const f = e.target.files?.[0]; if (f) void act(() => uploadPanchayatImage(gp.id, 'logo', f), 'Logo uploaded'); }} /></div>
            </div>
          )}
        </section>

        <section className={card}>
          <h2 className="text-lg font-bold">Villages and wards</h2>
          {villages.map((v) => <p key={v.id} className="text-sm"><b>{v.name}</b> ({v.code}) · wards: {v.wards.map((w) => w.ward_number).join(', ') || 'none'}</p>)}
          <div className="grid sm:grid-cols-4 gap-2">{(['name', 'code', 'name_kn', 'name_hi'] as const).map((k) => <input key={k} placeholder={k} value={newVillage[k]} onChange={(e) => setNewVillage({ ...newVillage, [k]: e.target.value })} className={input} />)}</div>
          <button type="button" className={btn} disabled={!newVillage.name || !newVillage.code} onClick={() => act(() => createVillage({ ...newVillage, gram_panchayat_id: gp.id }), 'Village added')}>Add village</button>
          <div className="grid sm:grid-cols-3 gap-2 pt-2">
            <select value={ward.villageId} onChange={(e) => setWard({ ...ward, villageId: e.target.value })} className={input}><option value="">Village</option>{villages.map((v) => <option key={v.id} value={v.id}>{v.name}</option>)}</select>
            <input placeholder="Ward number" inputMode="numeric" value={ward.number} onChange={(e) => setWard({ ...ward, number: e.target.value })} className={input} />
            <input placeholder="Ward name" value={ward.name} onChange={(e) => setWard({ ...ward, name: e.target.value })} className={input} />
          </div>
          <button type="button" className={btn} disabled={!ward.villageId || !ward.number || !ward.name} onClick={() => act(() => addWard(ward.villageId, Number(ward.number), ward.name), 'Ward added')}>Add ward</button>
        </section>

        <section className={card}>
          <h2 className="text-lg font-bold">Complaint categories</h2>
          {cats.map((c) => (
            <div key={c.id} className="flex items-center gap-3 text-sm border-b pb-2">
              <span className="flex-1"><b>{c.name_en}</b> <span className="text-gray-500">{c.code}</span></span>
              <label className="flex items-center gap-1"><input type="checkbox" checked={c.is_active} onChange={(e) => act(() => updateCategory(c.id, { is_active: e.target.checked }), 'Category updated')} />Active</label>
            </div>
          ))}
          <div className="grid sm:grid-cols-2 gap-2">{(['code', 'name_en', 'name_kn', 'name_hi', 'description'] as const).map((k) => <input key={k} placeholder={k === 'code' ? 'CODE_IN_CAPITALS' : k} value={newCat[k]} onChange={(e) => setNewCat({ ...newCat, [k]: k === 'code' ? e.target.value.toUpperCase() : e.target.value })} className={input} />)}</div>
          <button type="button" className={btn} disabled={!newCat.code || !newCat.name_en} onClick={() => act(() => createCategory(newCat), 'Category added')}>Add category</button>
        </section>

        <section className={card}>
          <h2 className="text-lg font-bold">Routing rules (category → department, deadline)</h2>
          {rules.map((r) => (
            <div key={r.id} className="grid sm:grid-cols-4 gap-2 items-center text-sm border-b pb-2">
              <b>{r.category}</b>
              <select value={r.department_id} onChange={(e) => act(() => updateRoutingRule(r.id, { department_id: e.target.value }), 'Rule updated')} className={input}>{deps.map((d) => <option key={d.id} value={d.id}>{d.name}</option>)}</select>
              <label className="flex items-center gap-1">SLA hours<input type="number" min={1} defaultValue={r.default_sla_hours} onBlur={(e) => { const n = Number(e.target.value); if (n > 0 && n !== r.default_sla_hours) void act(() => updateRoutingRule(r.id, { default_sla_hours: n }), 'Rule updated'); }} className="w-20 rounded border p-1" /></label>
              <label className="flex items-center gap-1"><input type="checkbox" checked={r.is_active} onChange={(e) => act(() => updateRoutingRule(r.id, { is_active: e.target.checked }), 'Rule updated')} />Active</label>
            </div>
          ))}
          <p className="text-xs text-gray-600">A category with no active rule sends the complaint to manual review instead of guessing a department.</p>
        </section>
      </main>
    </div>
  );
}
