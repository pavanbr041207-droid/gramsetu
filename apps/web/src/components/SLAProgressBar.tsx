'use client';

import React from 'react';
import { AlertTriangle, Clock, CheckCircle } from 'lucide-react';
import { UI, localeOf } from '../lib/ui';
import type { Lang } from '../lib/useLang';

interface SLAProgressBarProps {
  slaHours: number;
  slaDeadline?: string;
  status: string;
  lang?: string;   // officials' screens use English; the citizen side passes the chosen language
}

export const SLAProgressBar: React.FC<SLAProgressBarProps> = ({ slaHours, slaDeadline, status, lang = 'en' }) => {
  const l: Lang = lang === 'kn' || lang === 'hi' ? lang : 'en';
  const t = UI[l];
  const fill = (s: string, h: number) => s.replace('{h}', String(h));
  const [now, setNow] = React.useState(() => Date.now());   // clock read once, then ticks every minute
  React.useEffect(() => {
    const id = setInterval(() => setNow(Date.now()), 60_000);
    return () => clearInterval(id);
  }, []);

  if (status === 'RESOLVED' || status === 'CLOSED') {
    return (
      <div className="inline-flex items-center gap-2 text-base font-semibold text-emerald-950 bg-emerald-50 px-3 py-1.5 rounded-gs border-2 border-emerald-700">
        <CheckCircle className="w-5 h-5" aria-hidden="true" /><span>{t.slaResolved}</span>
      </div>
    );
  }
  if (!slaDeadline) {
    return <div className="flex items-center gap-2 text-base text-ink"><Clock className="w-5 h-5" aria-hidden="true" /><span>{fill(t.slaTarget, slaHours)}</span></div>;
  }

  const deadline = new Date(slaDeadline);
  const diffHours = (deadline.getTime() - now) / 3600000;
  const breached = diffHours < 0;
  const near = diffHours >= 0 && diffHours < 6;
  const totalMs = slaHours * 3600 * 1000;
  const elapsedMs = Math.max(0, totalMs - (deadline.getTime() - now));
  const percent = Math.min(100, Math.max(0, (elapsedMs / totalMs) * 100));
  const text = breached ? fill(t.slaBreached, Math.abs(Math.round(diffHours))) : near ? fill(t.slaWarning, Math.round(diffHours)) : fill(t.slaRemaining, Math.round(diffHours));
  const Icon = breached || near ? AlertTriangle : Clock;

  return (
    <div className="w-full space-y-1.5">
      <div className="flex flex-wrap items-center justify-between gap-x-3 text-base">
        <span className={`flex items-center gap-2 font-bold ${breached ? 'text-danger' : 'text-ink'}`}><Icon className="w-5 h-5" aria-hidden="true" />{text}</span>
        <span className="text-sm">{t.slaDue}: {deadline.toLocaleString(localeOf(l), { month: 'short', day: 'numeric', hour: '2-digit', minute: '2-digit' })}</span>
      </div>
      <div className="w-full h-3 rounded-full bg-ink/15 overflow-hidden" role="progressbar" aria-valuemin={0} aria-valuemax={100} aria-valuenow={Math.round(percent)} aria-label={text}>
        <div className={`h-full ${breached ? 'bg-danger' : near ? 'bg-accent border-r-2 border-ink' : 'bg-primary'}`} style={{ width: `${percent}%` }} />
      </div>
    </div>
  );
};
