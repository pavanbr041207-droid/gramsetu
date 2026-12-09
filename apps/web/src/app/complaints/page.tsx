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
    <div className="min-h-screen flex flex-col bg-background text-ink">
      <Navbar currentLang={lang} onLanguageChange={(l) => setLang(l as 'kn' | 'hi' | 'en')} />
      <main className="flex-1 max-w-4xl w-full mx-auto px-4 py-6 space-y-4">
        <h1 className="text-3xl font-extrabold text-primary">{t.registryTitle}</h1>
        <p className="text-lg">{t.registryNote}</p>
        <select value={village} onChange={(e) => setVillage(e.target.value)} aria-label={t.village} className="min-h-12 w-full sm:w-auto rounded-gs border-2 border-ink/40 bg-surface p-3 text-lg">
          <option value="">{t.allVillages}</option>
          {gp?.villages.map((v) => <option key={v.id} value={v.id}>{villageName(v, lang)}</option>)}
        </select>
        {err && <p role="alert" className="text-danger font-semibold text-lg">{t.network}</p>}

        {/* phone: cards; larger screens: table */}
        <ul className="space-y-3 md:hidden">
          {rows.map((r) => (
            <li key={r.ticket_id} className="rounded-gs bg-surface border-2 border-ink/20 p-4 space-y-2">
              <Link href={`/track?ticket=${r.ticket_id}`} className="block min-h-12 font-mono text-xl font-bold underline text-primary break-all">{r.ticket_id}</Link>
              <p className="text-lg">{categoryName(gp?.categories.find((c) => c.code === r.category) ?? { name_en: r.category }, lang)} · {r.village_name}</p>
              <StatusBadge status={r.status as never} lang={lang} size="sm" />
            </li>
          ))}
        </ul>
        <div className="hidden md:block overflow-x-auto rounded-gs border-2 border-ink/20 bg-surface">
          <table className="w-full text-left text-lg">
            <thead className="bg-background"><tr><th scope="col" className="p-3">#</th><th scope="col" className="p-3">{t.category}</th><th scope="col" className="p-3">{t.village}</th><th scope="col" className="p-3">{t.status}</th></tr></thead>
            <tbody>
              {rows.map((r) => (
                <tr key={r.ticket_id} className="border-t-2 border-ink/10">
                  <td className="p-3 font-mono"><Link href={`/track?ticket=${r.ticket_id}`} className="underline text-primary">{r.ticket_id}</Link></td>
                  <td className="p-3">{categoryName(gp?.categories.find((c) => c.code === r.category) ?? { name_en: r.category }, lang)}</td>
                  <td className="p-3">{r.village_name}</td>
                  <td className="p-3"><StatusBadge status={r.status as never} lang={lang} size="sm" /></td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        {rows.length === 0 && !err && <p className="text-lg">{t.noRows}</p>}
      </main>
    </div>
  );
}
