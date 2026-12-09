'use client';

import React from 'react';
import type { ComplaintStatus, ComplaintEvent } from '../lib/types';
import { StatusBadge } from './StatusBadge';
import { UI, localeOf } from '../lib/ui';
import type { Lang } from '../lib/useLang';
import { FilePlus, ArrowRight, UserCheck, AlertCircle, MessageSquareText, Clock } from 'lucide-react';

interface TimelineViewProps {
  events: ComplaintEvent[];
  lang?: string;
}

const ICON: Record<string, React.ElementType> = {
  CREATED: FilePlus, ASSIGNED: UserCheck, RESOLUTION_SUBMITTED: ArrowRight, STATUS_CHANGE: ArrowRight,
  REOPENED: AlertCircle, ESCALATED: AlertCircle, WORK_NOTE_ADDED: MessageSquareText,
};

/** Officials' timeline (shows who acted). The public tracking page has its own person-free list. */
export const TimelineView: React.FC<TimelineViewProps> = ({ events, lang = 'en' }) => {
  const l: Lang = lang === 'kn' || lang === 'hi' ? lang : 'en';
  const t = UI[l] as unknown as Record<string, string>;
  if (!events || events.length === 0) return <p className="text-base italic">{t.tlEmpty}</p>;

  return (
    <ol className="relative pl-7 space-y-5 before:absolute before:left-2.5 before:top-2 before:bottom-2 before:w-0.5 before:bg-ink/25">
      {events.map((ev) => {
        const Icon = ICON[ev.event_type] || Clock;
        const label = t[`ev${ev.event_type}`] || t.evOTHER;
        return (
          <li key={ev.id} className="relative">
            <span className="absolute -left-7 top-2 w-6 h-6 rounded-full bg-surface border-2 border-primary flex items-center justify-center" aria-hidden="true"><span className="w-2.5 h-2.5 rounded-full bg-primary" /></span>
            <div className="bg-surface border-2 border-ink/20 rounded-gs p-3 space-y-2">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <span className="flex items-center gap-2 text-base font-bold"><Icon className="w-5 h-5 text-primary" aria-hidden="true" />{label}</span>
                <time dateTime={ev.created_at} className="text-sm">{new Date(ev.created_at).toLocaleString(localeOf(l), { dateStyle: 'medium', timeStyle: 'short' })}</time>
              </div>
              <p className="text-sm">{ev.actor_role} ({ev.actor_name})</p>
              {ev.new_status && (
                <div className="flex flex-wrap items-center gap-2">
                  {ev.old_status && <><span className="line-through text-sm">{ev.old_status.replace(/_/g, ' ')}</span><ArrowRight className="w-4 h-4" aria-hidden="true" /></>}
                  <StatusBadge status={ev.new_status as ComplaintStatus} lang={lang} size="sm" />
                </div>
              )}
              {ev.notes && <p className="text-base bg-background rounded-gs border border-ink/15 p-2">{ev.notes}</p>}
            </div>
          </li>
        );
      })}
    </ol>
  );
};
