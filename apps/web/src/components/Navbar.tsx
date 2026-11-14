'use client';

import React from 'react';
import Link from 'next/link';
import { usePathname } from 'next/navigation';
import { Mic, Search, PhoneCall, Shield, Globe, Landmark, ListFilter } from 'lucide-react';
import { translations } from '../lib/translations';

interface NavbarProps {
  currentLang: string;
  onLanguageChange: (lang: string) => void;
}

export const Navbar: React.FC<NavbarProps> = ({ currentLang, onLanguageChange }) => {
  const pathname = usePathname();
  const t = translations[currentLang] || translations.en;

  const navLinks = [
    { href: '/', label: t.speakComplaint, icon: Mic },
    { href: '/track', label: t.trackComplaint, icon: Search },
    { href: '/complaints', label: t.myComplaints, icon: ListFilter },
    { href: '/ivr', label: t.ivrHelpline, icon: PhoneCall },
    { href: '/official/dashboard', label: t.officialLogin, icon: Shield },
  ];

  return (
    <header className="sticky top-0 z-50 bg-white border-b border-emerald-900/10 shadow-xs">
      {/* Tricolor subtle national bar */}
      <div className="h-1.5 w-full bg-linear-to-r from-amber-500 via-white to-emerald-600" />

      <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8">
        <div className="flex items-center justify-between h-18">
          {/* Logo & Panchayat Identification */}
          <Link href="/" className="flex items-center gap-3 group">
            <div className="w-11 h-11 rounded-xl bg-emerald-800 text-amber-400 flex items-center justify-center font-bold text-xl shadow-xs group-hover:scale-105 transition-transform">
              <Landmark className="w-6 h-6 text-amber-300" />
            </div>
            <div>
              <div className="flex items-center gap-2">
                <span className="font-extrabold text-2xl tracking-tight text-emerald-950 font-serif">
                  {t.portalTitle}
                </span>
                <span className="text-[10px] font-bold px-2 py-0.5 rounded-full bg-emerald-100 text-emerald-800 border border-emerald-300 uppercase tracking-wider">
                  Gram Panchayat
                </span>
              </div>
              <p className="text-xs text-gray-500 hidden sm:block max-w-sm truncate">
                {t.portalSubtitle}
              </p>
            </div>
          </Link>

          {/* Navigation items */}
          <nav className="hidden md:flex items-center gap-1">
            {navLinks.map((item) => {
              const Icon = item.icon;
              const isActive = pathname === item.href;
              return (
                <Link
                  key={item.href}
                  href={item.href}
                  className={`flex items-center gap-2 px-3.5 py-2 rounded-lg text-sm font-medium transition-all ${
                    isActive
                      ? 'bg-emerald-800 text-white shadow-xs'
                      : 'text-gray-700 hover:text-emerald-900 hover:bg-emerald-50'
                  }`}
                >
                  <Icon className={`w-4 h-4 ${isActive ? 'text-amber-300' : 'text-gray-500'}`} />
                  {item.label}
                </Link>
              );
            })}
          </nav>

          {/* Language Selector */}
          <div className="flex items-center gap-2">
            <div className="flex items-center bg-gray-100 border border-gray-300 rounded-lg p-0.5 shadow-2xs">
              <Globe className="w-4 h-4 text-gray-500 ml-2 mr-1" />
              <button
                type="button"
                onClick={() => onLanguageChange('en')}
                className={`px-2 py-1 text-xs font-semibold rounded-md transition-all ${
                  currentLang === 'en'
                    ? 'bg-emerald-800 text-white shadow-2xs'
                    : 'text-gray-700 hover:text-gray-900'
                }`}
              >
                English
              </button>
              <button
                type="button"
                onClick={() => onLanguageChange('hi')}
                className={`px-2 py-1 text-xs font-semibold rounded-md transition-all ${
                  currentLang === 'hi'
                    ? 'bg-emerald-800 text-white shadow-2xs'
                    : 'text-gray-700 hover:text-gray-900'
                }`}
              >
                हिंदी
              </button>
              <button
                type="button"
                onClick={() => onLanguageChange('kn')}
                className={`px-2 py-1 text-xs font-semibold rounded-md transition-all ${
                  currentLang === 'kn'
                    ? 'bg-emerald-800 text-white shadow-2xs'
                    : 'text-gray-700 hover:text-gray-900'
                }`}
              >
                ಕನ್ನಡ
              </button>
            </div>
          </div>
        </div>
      </div>

      {/* Mobile Bar */}
      <div className="md:hidden border-t border-gray-100 px-2 py-2 flex items-center justify-around bg-gray-50">
        {navLinks.map((item) => {
          const Icon = item.icon;
          const isActive = pathname === item.href;
          return (
            <Link
              key={item.href}
              href={item.href}
              className={`flex flex-col items-center gap-1 py-1 px-2 rounded-md text-[11px] font-medium ${
                isActive ? 'text-emerald-900 font-bold' : 'text-gray-600'
              }`}
            >
              <Icon className={`w-5 h-5 ${isActive ? 'text-emerald-800' : 'text-gray-500'}`} />
              <span className="truncate max-w-[65px]">{item.label}</span>
            </Link>
          );
        })}
      </div>
    </header>
  );
};
