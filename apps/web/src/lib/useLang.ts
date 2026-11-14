'use client';
import { useCallback, useEffect, useState } from 'react';

export type Lang = 'kn' | 'hi' | 'en';

export function useLang(): [Lang, (l: Lang) => void] {
  const [lang, setLangState] = useState<Lang>('en');
  useEffect(() => {
    const saved = localStorage.getItem('gramsetu_lang');
    if (saved === 'kn' || saved === 'hi' || saved === 'en') setLangState(saved);
    else if (navigator.language?.startsWith('kn')) setLangState('kn');
    else if (navigator.language?.startsWith('hi')) setLangState('hi');
  }, []);
  const setLang = useCallback((l: Lang) => {
    setLangState(l);
    localStorage.setItem('gramsetu_lang', l);
    document.documentElement.lang = l;
  }, []);
  return [lang, setLang];
}
