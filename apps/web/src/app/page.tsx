'use client';

import React, { useEffect, useState } from 'react';
import Link from 'next/link';
import { Info, Loader2, Search } from 'lucide-react';
import { Navbar } from '../components/Navbar';
import { PanchayatHeader } from '../components/PanchayatHeader';
import { LanguageButtons } from '../components/LanguageButtons';
import { HierarchyChart } from '../components/HierarchyChart';
import { VoiceComplaintFlow } from '../components/VoiceComplaintFlow';
import { useTheme } from '../components/ThemeProvider';
import { getPanchayat } from '../lib/api';
import { PublicPanchayat } from '../lib/types';
import { UI } from '../lib/ui';
import { useLang } from '../lib/useLang';

export default function CitizenHomePage() {
  const [lang, setLang, manual] = useLang();
  const t = UI[lang];
  const { theme, text } = useTheme();
  const [gp, setGp] = useState<PublicPanchayat | null>(null);
  const [failed, setFailed] = useState(false);
  const [villageCode, setVillageCode] = useState<string | undefined>();

  useEffect(() => {
    const v = new URLSearchParams(window.location.search).get('v') || undefined;
    setVillageCode(v);
    getPanchayat(v).then(setGp).catch(() => setFailed(true));
  }, []);

  // Text set by the administrator (plain text only). Empty means: use the built-in wording.
  const banner = text('banner', lang);
  const headline = text('headline', lang) || t.headline;
  const subheadline = text('subheadline', lang);
  const footerText = text('footer', lang);
  const showTrack = theme?.show_track_link !== false;
  const showRegistry = theme?.show_registry_link !== false;
  const withLeader = theme?.home_layout === 'mic_with_leader';

  return (
    <div className="min-h-screen flex flex-col bg-background text-ink">
      <a href="#main" className="sr-only focus:not-sr-only focus:absolute focus:z-50 focus:m-2 focus:p-3 focus:rounded-gs focus:bg-surface focus:text-primary focus:font-bold">{t.skipToContent}</a>
      <Navbar currentLang={lang} onLanguageChange={(l) => setLang(l as 'kn' | 'hi' | 'en')} />
      {banner && (
        <div role="note" aria-label={t.noticeLabel} className="bg-accent text-ink border-b-2 border-ink/30">
          <p className="max-w-4xl mx-auto px-4 py-3 flex gap-2 items-start text-lg font-semibold"><Info className="w-6 h-6 shrink-0 mt-0.5" aria-hidden="true" /><span>{banner}</span></p>
        </div>
      )}
      <main id="main" className="flex-1 w-full max-w-4xl mx-auto px-4 py-6 space-y-6">
        {!gp && !failed && <p className="flex justify-center py-20"><Loader2 className="w-10 h-10 animate-spin text-primary" role="img" aria-label={t.loadingLabel} /></p>}
        {failed && <p role="alert" className="rounded-gs bg-surface border-2 border-danger p-4 text-lg text-danger font-semibold">{t.network}</p>}
        {gp && (
          <>
            <PanchayatHeader gp={gp} lang={lang} compact={!withLeader} />
            {gp.configured && (
              <>
                <div className="text-center space-y-2">
                  <h2 className="text-3xl font-extrabold text-primary">{headline}</h2>
                  {subheadline && <p className="text-xl">{subheadline}</p>}
                </div>
                <VoiceComplaintFlow key={`${gp.id}-${villageCode ?? ''}`} lang={lang} panchayat={gp} villageCode={villageCode} autoLanguage={!manual} onLanguageDetected={(l) => setLang(l, false)} />
                <details className="rounded-gs border-2 border-ink/30 bg-surface p-3 text-center">
                  <summary className="cursor-pointer min-h-12 flex items-center justify-center text-primary font-semibold text-lg">{t.changeLanguage}{manual ? '' : ` · ${t.autoLanguage}`}</summary>
                  <div className="pt-3 space-y-2">
                    <p className="text-base">{t.autoLanguageHelp}</p>
                    <LanguageButtons lang={lang} onChange={(l) => setLang(l)} allowed={gp.languages} />
                  </div>
                </details>
                <HierarchyChart lang={lang} />
                {showTrack && (
                  <div className="text-center pt-2">
                    <Link href="/track" className="inline-flex items-center gap-2 min-h-14 px-6 rounded-gs border-2 border-primary text-primary font-bold text-lg bg-surface"><Search className="w-5 h-5" aria-hidden="true" />{t.trackTitle}</Link>
                  </div>
                )}
              </>
            )}
          </>
        )}
      </main>
      <footer className="bg-surface border-t-2 border-primary/20 py-5 px-4 text-center text-base space-y-2">
        {footerText && <p>{footerText}</p>}
        <p className="flex flex-wrap justify-center gap-x-6 gap-y-1">
          {showTrack && <Link href="/track" className="inline-flex items-center min-h-12 underline text-primary">{t.track}</Link>}
          {showRegistry && <Link href="/complaints" className="inline-flex items-center min-h-12 underline text-primary">{t.registryTitle}</Link>}
          <Link href="/official/login" className="inline-flex items-center min-h-12 underline text-primary">{t.officialLogin}</Link>
        </p>
      </footer>
    </div>
  );
}
