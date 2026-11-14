'use client';

import React from 'react';
import { ComplaintStatus } from '../lib/types';
import { translations } from '../lib/translations';
import {
  Clock,
  CheckCircle2,
  AlertCircle,
  PlayCircle,
  HelpCircle,
  Archive,
  RefreshCw,
  UserCheck,
} from 'lucide-react';

interface StatusBadgeProps {
  status: ComplaintStatus;
  lang?: string;
  size?: 'sm' | 'md' | 'lg';
}

export const StatusBadge: React.FC<StatusBadgeProps> = ({ status, lang = 'en', size = 'md' }) => {
  const t = translations[lang] || translations.en;
  const label = t.statuses[status] || status;

  const configMap: Record<ComplaintStatus, { bg: string; text: string; border: string; icon: React.ElementType }> = {
    SUBMITTED: {
      bg: 'bg-blue-50',
      text: 'text-blue-800',
      border: 'border-blue-300',
      icon: Clock,
    },
    PENDING_VERIFICATION: {
      bg: 'bg-rose-50',
      text: 'text-rose-800',
      border: 'border-rose-300',
      icon: HelpCircle,
    },
    REGISTERED: {
      bg: 'bg-sky-50',
      text: 'text-sky-800',
      border: 'border-sky-300',
      icon: CheckCircle2,
    },
    ACKNOWLEDGED: {
      bg: 'bg-indigo-50',
      text: 'text-indigo-800',
      border: 'border-indigo-300',
      icon: CheckCircle2,
    },
    ASSIGNED: {
      bg: 'bg-purple-50',
      text: 'text-purple-800',
      border: 'border-purple-300',
      icon: UserCheck,
    },
    IN_PROGRESS: {
      bg: 'bg-amber-50',
      text: 'text-amber-900',
      border: 'border-amber-400',
      icon: PlayCircle,
    },
    WAITING_FOR_CITIZEN: {
      bg: 'bg-orange-50',
      text: 'text-orange-900',
      border: 'border-orange-300',
      icon: HelpCircle,
    },
    RESOLVED: {
      bg: 'bg-emerald-50',
      text: 'text-emerald-800',
      border: 'border-emerald-400',
      icon: CheckCircle2,
    },
    CLOSED: {
      bg: 'bg-gray-100',
      text: 'text-gray-800',
      border: 'border-gray-300',
      icon: Archive,
    },
    REOPENED: {
      bg: 'bg-rose-50',
      text: 'text-rose-900',
      border: 'border-rose-400',
      icon: RefreshCw,
    },
  };

  const current = configMap[status] || configMap.SUBMITTED;
  const Icon = current.icon;

  const sizeClass =
    size === 'sm'
      ? 'px-2 py-0.5 text-xs gap-1'
      : size === 'lg'
      ? 'px-3.5 py-1.5 text-sm gap-2 font-bold'
      : 'px-2.5 py-1 text-xs gap-1.5 font-semibold';

  return (
    <span
      className={`inline-flex items-center rounded-full border shadow-2xs ${current.bg} ${current.text} ${current.border} ${sizeClass}`}
    >
      <Icon className={size === 'lg' ? 'w-4 h-4' : 'w-3.5 h-3.5'} />
      <span>{label}</span>
    </span>
  );
};
