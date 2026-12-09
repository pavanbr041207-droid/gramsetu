'use client';

import React, { useEffect, useState } from 'react';
import Link from 'next/link';
import { usePathname } from 'next/navigation';
import { Mic, Search, PhoneCall, Shield, Globe, Landmark, ListFilter } from 'lucide-react';
import { translations } from '../lib/translations';
import { UI } from '../lib/ui';
import { getStoredUser } from '../lib/api';
import { useTheme } from './ThemeProvider';
import type { Lang } from '../lib/useLang';

interface NavbarProps {
  currentLang: string;
  onLanguageChange: (lang: string) => void;
}

const LANGS: { code: Lang; label: string }[] = [
  { code: 'kn', label: 'ಕನ್ನಡ' },
  { code: 'hi', label: 'हिंदी' },
  { code: 'en', label: 'English' },
];

export const Navbar: React.FC<NavbarProps> = ({ currentLang, onLanguageChange }) => {
  const pathname = usePathname();
  const { theme } = useTheme();
  const t = translations[currentLang] || translations.en;
  const u = UI[(currentLang as Lang) in UI ? (currentLang as Lang) : 'en'];
  const [signedIn, setSignedIn] = useState(false);
  useEffect(() => { setSignedIn(!!getStoredUser()); }, [pathname]);

  const navLinks = [
    { href: '/', label: t.speakComplaint, icon: Mic, show: true },
    { href: '/track', label: t.trackComplaint, icon: Search, show: theme?.show_track_link !== false },
    { href: '/complaints', label: t.myComplaints, icon: ListFilter, show: theme?.show_registry_link !== false },
    { href: '/ivr', label: t.ivrHelpline, icon: PhoneCall, show: theme?.show_ivr_link !== false },
    // A signed-in official goes straight to the dashboard; everyone else to the login page.
    { href: signedIn ? '/official/dashboard' : '/official/login', label: signedIn ? u.navDashboard : t.officialLogin, icon: Shield, show: true },
  ].filter((l) => l.show);
  const isActive = (href: string) => (href === '/' ? pathname === '/' : href.startsWith('/official') ? pathname.startsWith('/official') : pathname.startsWith(href));

  return (
    <header className="md:sticky md:top-0 z-50 bg-surface border-b-2 border-primary/20 shadow-xs">
      {/* saffron | white | green stripe */}
      <div className="flex h-2" aria-hidden="true"><div className="flex-1 bg-accent" /><div className="flex-1 bg-surface" /><div className="flex-1 bg-primary" /></div>

      <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8">
        <div className="flex flex-wrap items-center justify-between gap-x-4 gap-y-2 py-3">
          <Link href="/" className="flex items-center gap-3 min-h-12">
            <span className="w-12 h-12 rounded-gs bg-primary text-primary-ink flex items-center justify-center shrink-0">
              <Landmark className="w-7 h-7" aria-hidden="true" />
            </span>
            <span className="block">
              <span className="flex flex-wrap items-center gap-2">
                <span className="font-extrabold text-2xl tracking-tight text-primary">{t.portalTitle}</span>
                <span className="text-xs font-bold px-2 py-0.5 rounded-full bg-accent text-ink border border-ink/30">{u.gpLabel}</span>
              </span>
              <span className="text-sm text-ink/80 hidden sm:block max-w-sm truncate">{t.portalSubtitle}</span>
            </span>
          </Link>

          <nav aria-label="Main" className="hidden md:flex items-center gap-1">
            {navLinks.map((item) => {
              const Icon = item.icon;
              const active = isActive(item.href);
              return (
                <Link key={item.href} href={item.href} aria-current={active ? 'page' : undefined}
                  className={`flex items-center gap-2 min-h-12 px-3 rounded-gs text-base font-semibold ${active ? 'bg-primary text-primary-ink' : 'text-ink hover:bg-accent/40'}`}>
                  <Icon className="w-5 h-5" aria-hidden="true" />{item.label}
                </Link>
              );
            })}
          </nav>

          <div role="group" aria-label={u.chooseLanguage} className="flex items-center w-full sm:w-auto rounded-gs border-2 border-primary overflow-hidden">
            <Globe className="w-5 h-5 mx-2 text-primary shrink-0" aria-hidden="true" />
            {LANGS.map((l) => (
              <button key={l.code} type="button" lang={l.code} onClick={() => onLanguageChange(l.code)} aria-pressed={currentLang === l.code}
                className={`flex-1 sm:flex-none min-h-12 min-w-12 px-3 text-base font-bold ${currentLang === l.code ? 'bg-primary text-primary-ink' : 'bg-surface text-primary'}`}>
                {currentLang === l.code && <span aria-hidden="true">✓ </span>}{l.label}
              </button>
            ))}
          </div>
        </div>
      </div>

      {/* phone: icon bar */}
      <nav aria-label="Main" className="md:hidden border-t border-ink/10 bg-background grid" style={{ gridTemplateColumns: `repeat(${navLinks.length}, minmax(0, 1fr))` }}>
        {navLinks.map((item) => {
          const Icon = item.icon;
          const active = isActive(item.href);
          return (
            <Link key={item.href} href={item.href} aria-current={active ? 'page' : undefined}
              className={`flex flex-col items-center justify-center gap-1 min-h-14 px-1 py-1 text-[13px] leading-tight text-center ${active ? 'text-primary font-bold border-t-4 border-primary' : 'text-ink border-t-4 border-transparent'}`}>
              <Icon className="w-6 h-6" aria-hidden="true" />
              <span className="break-words">{item.label}</span>
            </Link>
          );
        })}
      </nav>
    </header>
  );
};
