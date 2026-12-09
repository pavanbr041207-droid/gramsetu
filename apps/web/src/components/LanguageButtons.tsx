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
  const shown = OPTIONS.filter((o) => !allowed || allowed.includes(o.code));
  return (
    <div role="group" aria-label={UI[lang].chooseLanguage} className="grid gap-3" style={{ gridTemplateColumns: `repeat(${Math.max(shown.length, 1)}, minmax(0, 1fr))` }}>
      {shown.map((o) => (
        <button key={o.code} type="button" onClick={() => onChange(o.code)} aria-pressed={lang === o.code} lang={o.code}
          className={`min-h-14 rounded-gs text-xl font-bold border-2 border-primary transition-colors ${lang === o.code ? 'bg-primary text-primary-ink' : 'bg-surface text-primary hover:bg-accent/40'}`}>
          {lang === o.code && <span aria-hidden="true">✓ </span>}{o.label}
        </button>
      ))}
    </div>
  );
}
