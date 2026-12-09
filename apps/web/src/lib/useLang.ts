'use client';
import { useCallback, useEffect, useState } from 'react';

export type Lang = 'kn' | 'hi' | 'en';

/** [language, setLanguage, manual]. The language is detected automatically from speech by default.
 *  setLang(l) is an explicit choice (manual = true); setLang(l, false) follows automatic detection. */
export function useLang(): [Lang, (l: Lang, manual?: boolean) => void, boolean] {
  const [lang, setLangState] = useState<Lang>('en');
  const [manual, setManual] = useState(false);
  useEffect(() => {
    const saved = localStorage.getItem('gramsetu_lang');
    const chose = localStorage.getItem('gramsetu_lang_manual') === '1';
    if ((saved === 'kn' || saved === 'hi' || saved === 'en') && chose) { setLangState(saved); setManual(true); return; }
    // no explicit choice: the phone's language is only a hint until speech is identified
    if (navigator.language?.startsWith('kn')) setLangState('kn');
    else if (navigator.language?.startsWith('hi')) setLangState('hi');
  }, []);
  const setLang = useCallback((l: Lang, isManual = true) => {
    setLangState(l);
    document.documentElement.lang = l;
    if (isManual) { localStorage.setItem('gramsetu_lang', l); localStorage.setItem('gramsetu_lang_manual', '1'); setManual(true); }
  }, []);
  return [lang, setLang, manual];
}
