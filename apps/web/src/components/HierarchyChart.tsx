'use client';

import React, { useEffect, useState } from 'react';
import { ChevronDown } from 'lucide-react';
import { getHierarchy } from '../lib/api';
import type { HierarchyLevel } from '../lib/types';
import { UI } from '../lib/ui';
import type { Lang } from '../lib/useLang';

/** Who is responsible: State > District > Taluk > Gram Panchayat > GramSetu, with names in the citizen's language. */
export function HierarchyChart({ lang }: { lang: Lang }) {
  const t = UI[lang] as unknown as Record<string, string>;
  const [levels, setLevels] = useState<HierarchyLevel[]>([]);
  useEffect(() => { getHierarchy().then(setLevels).catch(() => setLevels([])); }, []);
  if (levels.length === 0) return null;
  const name = (l: HierarchyLevel) => (lang === 'kn' ? l.name_kn : lang === 'hi' ? l.name_hi : undefined) || l.name;
  return (
    <section aria-label={t.hierarchyTitle} className="rounded-gs bg-surface border-2 border-ink/20 p-4">
      <h2 className="text-xl font-bold text-primary text-center mb-3">{t.hierarchyTitle}</h2>
      <ol className="flex flex-col items-center gap-1">
        {levels.map((l, i) => (
          <li key={`${l.level}-${i}`} className="w-full max-w-sm flex flex-col items-center">
            <div className={`w-full text-center rounded-gs border-2 p-3 ${l.level === 'GRAM_PANCHAYAT' ? 'bg-primary text-primary-ink border-primary' : 'bg-background border-ink/30'}`}>
              <p className="text-sm font-semibold">{t[`hl${l.level}`] || l.level}</p>
              <p lang={lang} className="text-lg font-bold">{name(l)}</p>
            </div>
            {i < levels.length - 1 && <ChevronDown className="w-6 h-6 text-primary" aria-hidden="true" />}
          </li>
        ))}
      </ol>
    </section>
  );
}
