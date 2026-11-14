'use client';
import React from 'react';
import { Landmark, MapPin, Phone } from 'lucide-react';
import { PublicPanchayat } from '../lib/types';
import { leaderPhotoUrl, logoUrl } from '../lib/api';
import { UI, villageName } from '../lib/ui';
import type { Lang } from '../lib/useLang';

export function PanchayatHeader({ gp, lang }: { gp: PublicPanchayat; lang: Lang }) {
  const t = UI[lang];
  if (!gp.configured) {
    return (
      <div className="rounded-2xl border-2 border-dashed border-amber-400 bg-amber-50 p-5 text-amber-900" role="alert">
        Gram Panchayat is not configured yet. An administrator must sign in and add the Panchayat details.
      </div>
    );
  }
  const name = (lang === 'kn' ? gp.name_kn : lang === 'hi' ? gp.name_hi : undefined) || gp.name;
  const village = gp.selected_village;
  return (
    <section className="rounded-2xl bg-emerald-900 text-white p-5 sm:p-6 shadow-sm" aria-label="Gram Panchayat">
      <div className="flex flex-col sm:flex-row sm:items-center gap-5">
        <div className="flex items-center gap-4">
          {gp.has_leader_photo ? (
            // eslint-disable-next-line @next/next/no-img-element
            <img src={leaderPhotoUrl(gp.id!)} alt={gp.leader_name || t.leader} className="w-24 h-24 sm:w-28 sm:h-28 rounded-full object-cover border-4 border-amber-300 bg-emerald-800" />
          ) : (
            <div className="w-24 h-24 sm:w-28 sm:h-28 rounded-full border-4 border-emerald-700 bg-emerald-800 flex items-center justify-center" aria-hidden>
              <Landmark className="w-10 h-10 text-amber-300" />
            </div>
          )}
          <div>
            <p className="text-xs uppercase tracking-wider text-emerald-200">{t.leader}</p>
            {gp.leader_name ? (
              <>
                <p className="text-xl font-bold text-amber-100">{gp.leader_name}</p>
                {gp.leader_designation && <p className="text-sm text-emerald-100">{gp.leader_designation}</p>}
              </>
            ) : (
              <p className="text-sm text-emerald-200">{t.leaderNotSet}</p>
            )}
          </div>
        </div>
        <div className="sm:ml-auto sm:text-right space-y-1">
          <div className="flex sm:justify-end items-center gap-2">
            {gp.has_logo && /* eslint-disable-next-line @next/next/no-img-element */ <img src={logoUrl(gp.id!)} alt="" className="w-9 h-9 rounded bg-white p-0.5 object-contain" />}
            <h1 className="text-2xl sm:text-3xl font-extrabold text-amber-100">{name}</h1>
          </div>
          {village && <p className="flex sm:justify-end items-center gap-1 text-lg font-semibold"><MapPin className="w-4 h-4 text-amber-300" />{villageName(village, lang)}</p>}
          <p className="text-sm text-emerald-100">{[gp.taluk, gp.district, gp.state].filter(Boolean).join(', ')}</p>
          {gp.contact_phone && <p className="flex sm:justify-end items-center gap-1 text-sm text-emerald-100"><Phone className="w-3.5 h-3.5" />{gp.contact_phone}</p>}
        </div>
      </div>
    </section>
  );
}
