'use client';
import React from 'react';
import { Lang } from '../lib/useLang';
import { UI } from '../lib/ui';

const OPTIONS: { code: Lang; label: string }[] = [
  { code: 'kn', label: 'ಕನ್ನಡ' },
  { code: 'hi', label: 'हिंदी' },
  { code: 'en', label: 'English' },
];

export function LanguageButtons({ lang, onChange, allowed }: { lang: Lang; onChange: (l: Lang) => void; allowed?: string[] }) {
  return (
    <div role="group" aria-label={UI[lang].chooseLanguage} className="grid grid-cols-3 gap-3">
      {OPTIONS.filter((o) => !allowed || allowed.includes(o.code)).map((o) => (
        <button key={o.code} type="button" onClick={() => onChange(o.code)} aria-pressed={lang === o.code}
          className={`min-h-14 rounded-xl text-xl font-bold border-2 transition-colors ${lang === o.code ? 'bg-amber-400 border-amber-500 text-gray-950' : 'bg-white border-emerald-800 text-emerald-900 hover:bg-emerald-50'}`}>
          {o.label}
        </button>
      ))}
    </div>
  );
}
