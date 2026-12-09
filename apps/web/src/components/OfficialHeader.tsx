'use client';

import React, { useEffect, useState } from 'react';
import Link from 'next/link';
import { usePathname, useRouter } from 'next/navigation';
import { CalendarDays, LayoutDashboard, LogOut, Map, Settings, Wrench } from 'lucide-react';
import { getStoredUser, logoutOfficial } from '../lib/api';
import type { AuthSession } from '../lib/types';

/** Header for the officials' screens (English). Shows only the links the signed-in role may use. */
export function OfficialHeader({ title }: { title: string }) {
  const pathname = usePathname();
  const router = useRouter();
  const [user, setUser] = useState<AuthSession | null>(null);
  useEffect(() => { setUser(getStoredUser()); }, []);
  const role = user?.role;
  const admin = role === 'PANCHAYAT_ADMIN' || role === 'SYSTEM_ADMIN';
  const links = [
    { href: '/official/dashboard', label: 'Dashboard', icon: LayoutDashboard, show: !!user && role !== 'TALUK_OFFICER' },
    { href: '/official/appointments', label: 'Appointments', icon: CalendarDays, show: !!user && role !== 'TALUK_OFFICER' },
    { href: '/official/taluk', label: 'Taluk', icon: Map, show: role === 'TALUK_OFFICER' || admin },
    { href: '/official/admin', label: 'Admin tools', icon: Wrench, show: admin },
    { href: '/official/settings', label: 'Settings', icon: Settings, show: admin },
  ].filter((l) => l.show);
  return (
    <header className="bg-primary text-primary-ink px-4 py-3 flex flex-wrap items-center gap-2">
      <h1 className="text-xl font-bold mr-auto">{title}</h1>
      <nav aria-label="Officials" className="flex flex-wrap gap-2">
        {links.map((l) => { const Icon = l.icon; return (
          <Link key={l.href} href={l.href} aria-current={pathname === l.href ? 'page' : undefined}
            className={`min-h-12 px-3 inline-flex items-center gap-2 rounded-gs font-semibold ${pathname === l.href ? 'bg-primary-ink text-primary' : 'bg-primary-ink/20'}`}><Icon className="w-5 h-5" aria-hidden="true" />{l.label}</Link>); })}
        <button type="button" aria-label="Sign out" onClick={async () => { await logoutOfficial(); router.push('/official/login'); }} className="min-w-12 min-h-12 inline-flex items-center justify-center rounded-gs bg-primary-ink/20"><LogOut className="w-5 h-5" aria-hidden="true" /></button>
      </nav>
    </header>
  );
}
