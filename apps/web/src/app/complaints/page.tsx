'use client';

import React, { useEffect, useState } from 'react';
import Link from 'next/link';
import { Navbar } from '../../components/Navbar';
import { StatusBadge } from '../../components/StatusBadge';
import { getPanchayat, getRegistry } from '../../lib/api';
import { PublicPanchayat, RegistryRow } from '../../lib/types';
import { UI, categoryName, villageName } from '../../lib/ui';
import { useLang } from '../../lib/useLang';

export default function PublicRegistryPage() {
  const [lang, setLang] = useLang();
  const t = UI[lang];
  const [gp, setGp] = useState<PublicPanchayat | null>(null);
  const [rows, setRows] = useState<RegistryRow[]>([]);
  const [village, setVillage] = useState('');
  const [err, setErr] = useState(false);

  useEffect(() => { getPanchayat().then(setGp).catch(() => setErr(true)); }, []);
  useEffect(() => { getRegistry(village || undefined).then((r) => { setRows(r); setErr(false); }).catch(() => setErr(true)); }, [village]);

  return (
    <div className="min-h-screen flex flex-col">
      <Navbar currentLang={lang} onLanguageChange={(l) => setLang(l as 'kn' | 'hi' | 'en')} />
      <main className="flex-1 max-w-4xl w-full mx-auto px-4 py-6 space-y-4">
        <h1 className="text-3xl font-extrabold text-emerald-950">{t.registryTitle}</h1>
        <p className="text-gray-600">{t.registryNote}</p>
        <select value={village} onChange={(e) => setVillage(e.target.value)} aria-label={t.village} className="rounded-xl border-2 border-gray-300 p-3 text-lg">
          <option value="">{t.village}: all</option>
          {gp?.villages.map((v) => <option key={v.id} value={v.id}>{villageName(v, lang)}</option>)}
        </select>
        {err && <p role="alert" className="text-red-800">{t.network}</p>}
        <div className="overflow-x-auto rounded-xl border border-gray-200 bg-white">
          <table className="w-full text-left">
            <thead className="bg-gray-50 text-sm"><tr><th className="p-3">#</th><th className="p-3">{t.category}</th><th className="p-3">{t.village}</th><th className="p-3">{t.status}</th></tr></thead>
            <tbody>
              {rows.map((r) => (
                <tr key={r.ticket_id} className="border-t">
                  <td className="p-3 font-mono"><Link href={`/track?ticket=${r.ticket_id}`} className="underline text-emerald-900">{r.ticket_id}</Link></td>
                  <td className="p-3">{categoryName(gp?.categories.find((c) => c.code === r.category) ?? { name_en: r.category }, lang)}</td>
                  <td className="p-3">{r.village_name}</td>
                  <td className="p-3"><StatusBadge status={r.status as never} lang={lang} size="sm" /></td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </main>
    </div>
  );
}
