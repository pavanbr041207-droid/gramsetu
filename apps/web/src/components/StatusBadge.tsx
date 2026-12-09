'use client';

import React from 'react';
import { ComplaintStatus } from '../lib/types';
import { translations } from '../lib/translations';
import { Clock, CheckCircle2, PlayCircle, HelpCircle, Archive, RefreshCw, UserCheck } from 'lucide-react';

interface StatusBadgeProps {
  status: ComplaintStatus;
  lang?: string;
  size?: 'sm' | 'md' | 'lg';
}

// Every status has its own icon AND its words, so colour is never the only signal.
const CONFIG: Record<ComplaintStatus, { cls: string; icon: React.ElementType }> = {
  SUBMITTED: { cls: 'bg-blue-50 text-blue-900 border-blue-500', icon: Clock },
  PENDING_VERIFICATION: { cls: 'bg-rose-50 text-rose-900 border-rose-500', icon: HelpCircle },
  REGISTERED: { cls: 'bg-sky-50 text-sky-900 border-sky-600', icon: CheckCircle2 },
  ACKNOWLEDGED: { cls: 'bg-indigo-50 text-indigo-900 border-indigo-500', icon: CheckCircle2 },
  ASSIGNED: { cls: 'bg-purple-50 text-purple-900 border-purple-500', icon: UserCheck },
  IN_PROGRESS: { cls: 'bg-amber-50 text-amber-950 border-amber-600', icon: PlayCircle },
  WAITING_FOR_CITIZEN: { cls: 'bg-orange-50 text-orange-950 border-orange-600', icon: HelpCircle },
  RESOLVED: { cls: 'bg-emerald-50 text-emerald-950 border-emerald-700', icon: CheckCircle2 },
  CLOSED: { cls: 'bg-gray-100 text-gray-900 border-gray-500', icon: Archive },
  REOPENED: { cls: 'bg-rose-50 text-rose-950 border-rose-600', icon: RefreshCw },
};

export const StatusBadge: React.FC<StatusBadgeProps> = ({ status, lang = 'en', size = 'md' }) => {
  const t = translations[lang] || translations.en;
  const label = t.statuses[status] || status;
  const current = CONFIG[status] || CONFIG.SUBMITTED;
  const Icon = current.icon;
  const sizeClass = size === 'sm' ? 'px-2.5 py-1 text-sm gap-1.5 font-semibold' : size === 'lg' ? 'px-4 py-2 text-lg gap-2 font-bold' : 'px-3 py-1.5 text-base gap-2 font-semibold';
  return (
    <span lang={lang} className={`inline-flex items-center rounded-full border-2 ${current.cls} ${sizeClass}`}>
      <Icon className={size === 'lg' ? 'w-5 h-5' : 'w-4 h-4'} aria-hidden="true" />
      <span>{label}</span>
    </span>
  );
};
