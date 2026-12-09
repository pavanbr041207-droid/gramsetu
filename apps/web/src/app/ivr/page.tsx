'use client';

import React from 'react';
import Link from 'next/link';
import { ArrowLeft } from 'lucide-react';
import { Navbar } from '../../components/Navbar';
import { IVRPhoneSimulator } from '../../components/IVRPhoneSimulator';
import { UI } from '../../lib/ui';
import { useLang } from '../../lib/useLang';

export default function IVRPage() {
  const [lang, setLang] = useLang();
  const t = UI[lang];
  return (
    <div className="min-h-screen bg-background text-ink flex flex-col">
      <Navbar currentLang={lang} onLanguageChange={(l) => setLang(l as 'kn' | 'hi' | 'en')} />
      <main className="flex-1 max-w-6xl w-full mx-auto px-4 py-6 space-y-6">
        <div className="space-y-2 border-b-2 border-ink/15 pb-4">
          <h1 className="text-3xl font-extrabold text-primary">{t.ivrTitle}</h1>
          <p className="text-lg max-w-3xl">{t.ivrIntro}</p>
          <Link href="/" className="inline-flex items-center gap-2 min-h-12 font-bold text-primary underline"><ArrowLeft className="w-5 h-5" aria-hidden="true" />{t.ivrBack}</Link>
        </div>
        <IVRPhoneSimulator lang={lang} />
      </main>
    </div>
  );
}
