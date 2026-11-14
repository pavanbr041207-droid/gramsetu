'use client';

import type { ComplaintStatus } from '../lib/types';

import React from 'react';
import { ComplaintEvent } from '../lib/types';
import { StatusBadge } from './StatusBadge';
import {
  FilePlus,
  ArrowRight,
  UserCheck,
  FileCheck2,
  AlertCircle,
  MessageSquareText,
  Clock,
} from 'lucide-react';

interface TimelineViewProps {
  events: ComplaintEvent[];
  lang?: string;
}

export const TimelineView: React.FC<TimelineViewProps> = ({ events, lang = 'en' }) => {
  if (!events || events.length === 0) {
    return <p className="text-xs text-gray-500 italic">No timeline events recorded yet.</p>;
  }

  const getEventIcon = (eventType: string) => {
    switch (eventType) {
      case 'CREATED':
        return <FilePlus className="w-4 h-4 text-blue-600" />;
      case 'ASSIGNED':
        return <UserCheck className="w-4 h-4 text-purple-600" />;
      case 'RESOLUTION_SUBMITTED':
      case 'STATUS_CHANGE':
        return <ArrowRight className="w-4 h-4 text-emerald-600" />;
      case 'REOPENED':
      case 'ESCALATED':
        return <AlertCircle className="w-4 h-4 text-rose-600" />;
      case 'WORK_NOTE_ADDED':
        return <MessageSquareText className="w-4 h-4 text-amber-600" />;
      default:
        return <Clock className="w-4 h-4 text-gray-500" />;
    }
  };

  return (
    <div className="relative pl-6 space-y-6 before:absolute before:left-2.5 before:top-2 before:bottom-2 before:w-0.5 before:bg-gray-200">
      {events.map((ev) => {
        const dateStr = new Date(ev.created_at).toLocaleString('en-IN', {
          dateStyle: 'medium',
          timeStyle: 'short',
        });

        return (
          <div key={ev.id} className="relative group">
            {/* Dot */}
            <div className="absolute -left-6 top-1 w-5 h-5 rounded-full bg-white border-2 border-emerald-700 flex items-center justify-center shadow-2xs">
              <div className="w-2 h-2 rounded-full bg-emerald-700" />
            </div>

            <div className="bg-gray-50 border border-gray-200 rounded-lg p-3 space-y-1.5 transition-all hover:bg-white hover:border-emerald-300 hover:shadow-xs">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div className="flex items-center gap-2">
                  <span className="p-1 rounded-md bg-white border border-gray-200 shadow-2xs">
                    {getEventIcon(ev.event_type)}
                  </span>
                  <span className="text-xs font-bold text-gray-900">{ev.event_type.replace('_', ' ')}</span>
                  <span className="text-[11px] px-1.5 py-0.5 rounded-sm bg-gray-200 text-gray-700 font-medium">
                    {ev.actor_role} ({ev.actor_name})
                  </span>
                </div>
                <span className="text-[11px] font-mono text-gray-500">{dateStr}</span>
              </div>

              {ev.new_status && (
                <div className="flex items-center gap-2 text-xs">
                  <span className="text-gray-500">Status:</span>
                  {ev.old_status && (
                    <>
                      <span className="line-through text-gray-400">{ev.old_status}</span>
                      <ArrowRight className="w-3 h-3 text-gray-400" />
                    </>
                  )}
                  <StatusBadge status={ev.new_status as ComplaintStatus} lang={lang} size="sm" />
                </div>
              )}

              {ev.notes && (
                <p className="text-xs text-gray-700 bg-white p-2 rounded-md border border-gray-100 font-sans">
                  {ev.notes}
                </p>
              )}
            </div>
          </div>
        );
      })}
    </div>
  );
};
