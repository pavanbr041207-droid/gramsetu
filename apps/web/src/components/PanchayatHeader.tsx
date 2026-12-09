'use client';
import React from 'react';
import { Landmark, MapPin, Phone } from 'lucide-react';
import { PublicPanchayat } from '../lib/types';
import { leaderPhotoUrl, logoUrl } from '../lib/api';
import { UI, villageName } from '../lib/ui';
import type { Lang } from '../lib/useLang';

/** compact: a slim name strip (home layout "mic_center"). Otherwise the full card with the leader's photo ("mic_with_leader"). */
export function PanchayatHeader({ gp, lang, compact = false }: { gp: PublicPanchayat; lang: Lang; compact?: boolean }) {
  const t = UI[lang];
  if (!gp.configured) {
    return (
      <div className="rounded-gs border-2 border-dashed border-ink/60 bg-accent/30 p-5 text-ink text-lg" role="alert">
        {t.gpNotConfigured}
      </div>
    );
  }
  const name = (lang === 'kn' ? gp.name_kn : lang === 'hi' ? gp.name_hi : undefined) || gp.name;
  const village = gp.selected_village;
  const place = [gp.taluk, gp.district, gp.state].filter(Boolean).join(', ');

  if (compact) {
    return (
      <section className="rounded-gs bg-primary text-primary-ink p-4 flex items-center gap-3" aria-label={t.gpLabel}>
        {gp.has_logo
          // eslint-disable-next-line @next/next/no-img-element
          ? <img src={logoUrl(gp.id!)} alt="" className="w-12 h-12 rounded-gs bg-surface p-1 object-contain shrink-0" />
          : <Landmark className="w-10 h-10 shrink-0" aria-hidden="true" />}
        <div className="min-w-0">
          <h1 className="text-xl sm:text-2xl font-extrabold leading-tight">{name}</h1>
          <p className="text-base">
            {village && <span className="inline-flex items-center gap-1 font-semibold mr-2"><MapPin className="w-4 h-4" aria-hidden="true" />{villageName(village, lang)}</span>}
            {place}
          </p>
        </div>
      </section>
    );
  }

  return (
    <section className="rounded-gs bg-primary text-primary-ink p-5 sm:p-6 shadow-sm" aria-label={t.gpLabel}>
      <div className="flex flex-col sm:flex-row sm:items-center gap-5">
        <div className="flex items-center gap-4">
          {gp.has_leader_photo ? (
            // eslint-disable-next-line @next/next/no-img-element
            <img src={leaderPhotoUrl(gp.id!)} alt={gp.leader_name || t.leader} className="w-24 h-24 sm:w-28 sm:h-28 rounded-full object-cover border-4 border-accent bg-surface" />
          ) : (
            <div className="w-24 h-24 sm:w-28 sm:h-28 rounded-full border-4 border-accent flex items-center justify-center" aria-hidden="true">
              <Landmark className="w-10 h-10" />
            </div>
          )}
          <div>
            <p className="text-sm uppercase tracking-wider opacity-90">{t.leader}</p>
            {gp.leader_name ? (
              <>
                <p className="text-xl font-bold">{gp.leader_name}</p>
                {gp.leader_designation && <p className="text-base">{gp.leader_designation}</p>}
              </>
            ) : (
              <p className="text-base">{t.leaderNotSet}</p>
            )}
          </div>
        </div>
        <div className="sm:ml-auto sm:text-right space-y-1">
          <div className="flex sm:justify-end items-center gap-2">
            {gp.has_logo && /* eslint-disable-next-line @next/next/no-img-element */ <img src={logoUrl(gp.id!)} alt="" className="w-10 h-10 rounded-gs bg-surface p-0.5 object-contain" />}
            <h1 className="text-2xl sm:text-3xl font-extrabold">{name}</h1>
          </div>
          {village && <p className="flex sm:justify-end items-center gap-1 text-lg font-semibold"><MapPin className="w-5 h-5" aria-hidden="true" />{villageName(village, lang)}</p>}
          <p className="text-base">{place}</p>
          {gp.contact_phone && <p className="flex sm:justify-end items-center gap-1 text-base"><Phone className="w-4 h-4" aria-hidden="true" />{gp.contact_phone}</p>}
        </div>
      </div>
    </section>
  );
}
