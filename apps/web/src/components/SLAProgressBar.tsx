'use client';

import React from 'react';
import { AlertTriangle, Clock, CheckCircle } from 'lucide-react';

interface SLAProgressBarProps {
  slaHours: number;
  slaDeadline?: string;
  status: string;
}

export const SLAProgressBar: React.FC<SLAProgressBarProps> = ({
  slaHours,
  slaDeadline,
  status,
}) => {
  if (status === 'RESOLVED' || status === 'CLOSED') {
    return (
      <div className="flex items-center gap-1.5 text-xs font-semibold text-emerald-800 bg-emerald-50 px-2.5 py-1 rounded-md border border-emerald-200">
        <CheckCircle className="w-3.5 h-3.5" />
        <span>Resolved within SLA window</span>
      </div>
    );
  }

  if (!slaDeadline) {
    return (
      <div className="flex items-center gap-1.5 text-xs text-gray-500">
        <Clock className="w-3.5 h-3.5" />
        <span>Target: {slaHours} hours</span>
      </div>
    );
  }

  const deadlineDate = new Date(slaDeadline);
  const now = new Date();
  const diffHours = (deadlineDate.getTime() - now.getTime()) / (1000 * 60 * 60);
  const isBreached = diffHours < 0;
  const isNearBreach = diffHours >= 0 && diffHours < 6;

  // Percentage elapsed
  const totalMs = slaHours * 3600 * 1000;
  const elapsedMs = Math.max(0, totalMs - (deadlineDate.getTime() - now.getTime()));
  const percent = Math.min(100, Math.max(0, (elapsedMs / totalMs) * 100));

  return (
    <div className="w-full space-y-1.5">
      <div className="flex items-center justify-between text-xs">
        <div className="flex items-center gap-1 font-medium">
          {isBreached ? (
            <span className="flex items-center gap-1 text-rose-700 font-bold">
              <AlertTriangle className="w-3.5 h-3.5 text-rose-600" />
              SLA Breached ({Math.abs(Math.round(diffHours))}h overdue)
            </span>
          ) : isNearBreach ? (
            <span className="flex items-center gap-1 text-amber-700 font-bold">
              <AlertTriangle className="w-3.5 h-3.5 text-amber-600" />
              SLA Warning ({Math.round(diffHours)}h remaining)
            </span>
          ) : (
            <span className="flex items-center gap-1 text-gray-700">
              <Clock className="w-3.5 h-3.5 text-gray-500" />
              {Math.round(diffHours)} hours remaining
            </span>
          )}
        </div>
        <span className="text-gray-500 font-mono text-[11px]">
          Target: {deadlineDate.toLocaleDateString('en-IN', { month: 'short', day: 'numeric', hour: '2-digit', minute: '2-digit' })}
        </span>
      </div>

      {/* Bar */}
      <div className="w-full h-2 rounded-full bg-gray-200 overflow-hidden">
        <div
          className={`h-full transition-all duration-500 ${
            isBreached
              ? 'bg-rose-600'
              : isNearBreach
              ? 'bg-amber-500'
              : 'bg-emerald-600'
          }`}
          style={{ width: `${percent}%` }}
        />
      </div>
    </div>
  );
};
