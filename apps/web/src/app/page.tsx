'use client';

import React, { useEffect, useState } from 'react';
import Link from 'next/link';
import { Loader2, Search } from 'lucide-react';
import { Navbar } from '../components/Navbar';
import { PanchayatHeader } from '../components/PanchayatHeader';
import { LanguageButtons } from '../components/LanguageButtons';
import { VoiceComplaintFlow } from '../components/VoiceComplaintFlow';
import { getPanchayat } from '../lib/api';
import { PublicPanchayat } from '../lib/types';
import { UI } from '../lib/ui';
import { useLang } from '../lib/useLang';

export default function CitizenHomePage() {
  const [lang, setLang] = useLang();
  const t = UI[lang];
  const [gp, setGp] = useState<PublicPanchayat | null>(null);
  const [failed, setFailed] = useState(false);
  const [villageCode, setVillageCode] = useState<string | undefined>();

  useEffect(() => {
    const v = new URLSearchParams(window.location.search).get('v') || undefined;
    setVillageCode(v);
    getPanchayat(v).then(setGp).catch(() => setFailed(true));
  }, []);

  return (
    <div className="min-h-screen flex flex-col">
      <Navbar currentLang={lang} onLanguageChange={(l) => setLang(l as 'kn' | 'hi' | 'en')} />
      <main className="flex-1 w-full max-w-4xl mx-auto px-4 py-6 space-y-6">
        {!gp && !failed && <p className="flex justify-center py-20"><Loader2 className="w-10 h-10 animate-spin text-emerald-700" aria-label="Loading" /></p>}
        {failed && <p role="alert" className="rounded-xl bg-red-50 border border-red-300 p-4 text-lg text-red-900">{t.network}</p>}
        {gp && (
          <>
            <PanchayatHeader gp={gp} lang={lang} />
            {gp.configured && (
              <>
                <section aria-label={t.chooseLanguage} className="space-y-2">
                  <p className="text-lg font-semibold text-center">{t.chooseLanguage}</p>
                  <LanguageButtons lang={lang} onChange={setLang} allowed={gp.languages} />
                </section>
                <h2 className="text-3xl font-extrabold text-center text-emerald-950">{t.headline}</h2>
                <VoiceComplaintFlow key={`${gp.id}-${villageCode ?? ''}`} lang={lang} panchayat={gp} villageCode={villageCode} />
                <div className="text-center pt-4">
                  <Link href="/track" className="inline-flex items-center gap-2 min-h-12 px-5 rounded-xl border-2 border-emerald-800 text-emerald-900 font-bold text-lg bg-white"><Search className="w-5 h-5" />{t.trackTitle}</Link>
                </div>
              </>
            )}
          </>
        )}
      </main>
      <footer className="bg-white border-t border-gray-200 py-5 text-center text-sm text-gray-600 space-x-4">
        <Link href="/track" className="underline">{t.track}</Link>
        <Link href="/complaints" className="underline">{t.registryTitle}</Link>
        <Link href="/official/login" className="underline">{t.officialLogin}</Link>
      </footer>
    </div>
  );
}
