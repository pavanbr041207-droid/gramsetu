'use client';

import React, { useCallback, useEffect, useMemo, useState } from 'react';
import { AlertCircle, Check, History, Loader2, RotateCcw, Save, X } from 'lucide-react';
import { ApiError, getAdminTheme, getThemeHistory, resetTheme, saveTheme } from '../lib/api';
import { errorCode } from '../lib/errors';
import type { AdminTheme, ThemeHistoryItem, ThemePreset, ThemeSave } from '../lib/types';
import { applyTheme } from './ThemeProvider';

/** Admin editor for the citizen site's look. The server validates everything again (colours, contrast, plain text, 3 languages together). */

const PRESETS: Record<Exclude<ThemePreset, 'custom'>, { label: string; colors: Record<string, string> }> = {
  govt_saffron_green: { label: 'Saffron and green (default)', colors: { color_primary: '#166534', color_accent: '#FDBA74', color_background: '#FFF8F0', color_surface: '#FFFFFF', color_text: '#1F2937', color_danger: '#B91C1C' } },
  govt_blue: { label: 'Government blue', colors: { color_primary: '#1E3A8A', color_accent: '#BFDBFE', color_background: '#F5F8FF', color_surface: '#FFFFFF', color_text: '#111827', color_danger: '#B91C1C' } },
  earth: { label: 'Earth brown and gold', colors: { color_primary: '#7C2D12', color_accent: '#FCD34D', color_background: '#FBF7F0', color_surface: '#FFFFFF', color_text: '#292524', color_danger: '#B91C1C' } },
  high_contrast: { label: 'High contrast (black on white)', colors: { color_primary: '#000000', color_accent: '#FFFF00', color_background: '#FFFFFF', color_surface: '#FFFFFF', color_text: '#000000', color_danger: '#B00020' } },
};
const PRESET_ORDER: ThemePreset[] = [...(Object.keys(PRESETS) as ThemePreset[]), 'custom'];
const COLOR_KEYS = ['color_primary', 'color_accent', 'color_background', 'color_surface', 'color_text', 'color_danger'] as const;
const COLOR_LABEL: Record<(typeof COLOR_KEYS)[number], string> = { color_primary: 'Main colour (buttons, header)', color_accent: 'Accent (highlights)', color_background: 'Page background', color_surface: 'Cards', color_text: 'Text', color_danger: 'Error text' };
const HEX = /^#[0-9a-fA-F]{6}$/;
const BLOCKS = [['headline', 'Headline', 80], ['subheadline', 'Sub-headline', 160], ['banner', 'Notice banner (empty = none)', 200], ['footer', 'Footer text', 160]] as const;
const LANGS = [['kn', 'ಕನ್ನಡ'], ['en', 'English'], ['hi', 'हिंदी']] as const;

function lum(hex: string) {
  const f = (c: number) => (c <= 0.03928 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4);
  const [r, g, b] = [1, 3, 5].map((i) => f(parseInt(hex.slice(i, i + 2), 16) / 255));
  return 0.2126 * r + 0.7152 * g + 0.0722 * b;
}
const ratio = (a: string, b: string) => { const [x, y] = [lum(a), lum(b)].sort((p, q) => q - p); return (x + 0.05) / (y + 0.05); };

const toSave = (t: AdminTheme): ThemeSave => { const { updated_at: _a, updated_by: _b, ...rest } = t; void _a; void _b; return rest; };

export function AppearanceEditor() {
  const [saved, setSaved] = useState<AdminTheme | null>(null);
  const [draft, setDraft] = useState<ThemeSave | null>(null);
  const [history, setHistory] = useState<ThemeHistoryItem[]>([]);
  const [busy, setBusy] = useState(false);
  const [msg, setMsg] = useState<string | null>(null);
  const [err, setErr] = useState<string | null>(null);

  const load = useCallback(async () => {
    try {
      const [t, h] = await Promise.all([getAdminTheme(), getThemeHistory()]);
      setSaved(t); setDraft(toSave(t)); setHistory(h);
    } catch (e) { setErr(e instanceof ApiError ? e.message : 'Could not load the appearance settings'); }
  }, []);
  useEffect(() => { void load(); }, [load]);

  const colors = useMemo(() => {
    if (!draft) return null;
    if (draft.preset !== 'custom') return PRESETS[draft.preset].colors;
    return Object.fromEntries(COLOR_KEYS.map((k) => [k, draft[k]])) as Record<string, string>;
  }, [draft]);

  const checks = useMemo(() => {
    if (!colors || !COLOR_KEYS.every((k) => HEX.test(colors[k] ?? ''))) return null;
    const c = colors;
    return [
      ['Text on page background', ratio(c.color_text, c.color_background)], ['Text on cards', ratio(c.color_text, c.color_surface)],
      ['White text on main colour', ratio('#FFFFFF', c.color_primary)], ['Text on accent', ratio(c.color_text, c.color_accent)],
      ['Error text on page background', ratio(c.color_danger, c.color_background)], ['Error text on cards', ratio(c.color_danger, c.color_surface)],
    ] as [string, number][];
  }, [colors]);
  const contrastOk = !!checks && checks.every(([, r]) => r >= 4.5);

  if (!draft || !saved) return <section className="rounded-gs bg-surface border-2 border-ink/20 p-5">{err ? <p role="alert" className="text-danger font-semibold">{err}</p> : <Loader2 className="w-6 h-6 animate-spin" aria-label="Loading" />}</section>;

  const set = <K extends keyof ThemeSave>(k: K, v: ThemeSave[K]) => setDraft({ ...draft, [k]: v });
  const locked = draft.preset === 'high_contrast';   // the server fixes corners, layout and links on this preset
  const textIncomplete = BLOCKS.filter(([b]) => { const filled = LANGS.filter(([l]) => ((draft as unknown as Record<string, string>)[`${b}_${l}`] ?? '').trim()).length; return filled !== 0 && filled !== 3; }).map(([, label]) => label);
  const dirty = JSON.stringify(draft) !== JSON.stringify(toSave(saved));
  const canSave = dirty && contrastOk && textIncomplete.length === 0 && !busy;

  const explain = (e: unknown) => {
    const c = errorCode(e);
    if (c === 'THEME_VERSION_CONFLICT') return 'Another administrator saved a newer version. Your screen has been refreshed with it; please make your change again.';
    if (c === 'THEME_LOW_CONTRAST') return 'These colours are too hard to read. Pick colours with more contrast (see the table).';
    if (c === 'THEME_LANG_INCOMPLETE') return 'Each text must be filled in Kannada, English and Hindi together, or left empty in all three.';
    return e instanceof ApiError ? e.message : 'Something went wrong';
  };
  const run = async (fn: () => Promise<AdminTheme>, ok: string) => {
    setBusy(true); setErr(null); setMsg(null);
    try { const t = await fn(); setSaved(t); setDraft(toSave(t)); applyTheme(t); setHistory(await getThemeHistory()); setMsg(ok); }
    catch (e) { setErr(explain(e)); if (errorCode(e) === 'THEME_VERSION_CONFLICT') await load(); }
    finally { setBusy(false); }
  };

  const previewVars = colors ? ({ '--gs-primary': colors.color_primary, '--gs-accent': colors.color_accent, '--gs-background': colors.color_background, '--gs-surface': colors.color_surface, '--gs-text': colors.color_text, '--gs-danger': colors.color_danger, '--gs-radius': draft.corner_style === 'soft' ? '1.5rem' : draft.corner_style === 'sharp' ? '0.375rem' : '1rem' } as React.CSSProperties) : undefined;
  const input = 'w-full min-h-12 rounded-gs border-2 border-ink/40 bg-surface p-2 text-base text-ink';

  return (
    <section className="rounded-gs bg-surface border-2 border-ink/20 p-5 space-y-5" aria-labelledby="appearance-h">
      <h2 id="appearance-h" className="text-xl font-bold">Appearance of the citizen site</h2>
      <p className="text-base">Changes apply to everyone after you press Save. Colours must stay easy to read; the server checks this.</p>
      {msg && <p role="status" className="rounded-gs border-2 border-primary bg-background p-3 font-semibold flex gap-2"><Check className="w-5 h-5 shrink-0" aria-hidden="true" />{msg}</p>}
      {err && <p role="alert" className="rounded-gs border-2 border-danger p-3 text-danger font-semibold flex gap-2"><AlertCircle className="w-5 h-5 shrink-0" aria-hidden="true" />{err}</p>}

      <fieldset className="space-y-2"><legend className="font-semibold text-lg">Colour set</legend>
        <div className="grid sm:grid-cols-2 gap-2">
          {PRESET_ORDER.map((p) => (
            <label key={p} className={`flex items-center gap-3 min-h-12 rounded-gs border-2 p-3 ${draft.preset === p ? 'border-primary bg-background font-bold' : 'border-ink/30'}`}>
              <input type="radio" name="preset" checked={draft.preset === p} onChange={() => set('preset', p as ThemePreset)} className="w-5 h-5 accent-[var(--gs-primary)]" />
              <span>{p === 'custom' ? 'Custom colours' : PRESETS[p].label}</span>
              {p !== 'custom' && <span className="ml-auto flex gap-1" aria-hidden="true">{[PRESETS[p].colors.color_primary, PRESETS[p].colors.color_accent, PRESETS[p].colors.color_background].map((c) => <span key={c} className="w-5 h-5 rounded-full border border-ink/40" style={{ background: c }} />)}</span>}
            </label>
          ))}
        </div>
      </fieldset>

      {draft.preset === 'custom' && (
        <div className="grid sm:grid-cols-2 gap-3">
          {COLOR_KEYS.map((k) => (
            <label key={k} className="block text-base font-semibold">{COLOR_LABEL[k]}
              <span className="flex gap-2 mt-1">
                <input type="color" value={HEX.test(draft[k]) ? draft[k] : '#000000'} onChange={(e) => set(k, e.target.value.toUpperCase())} className="w-14 min-h-12 rounded-gs border-2 border-ink/40 bg-surface p-1" aria-label={COLOR_LABEL[k]} />
                <input value={draft[k]} onChange={(e) => set(k, e.target.value.toUpperCase())} maxLength={7} className={`${input} font-mono`} aria-invalid={!HEX.test(draft[k])} aria-label={`${COLOR_LABEL[k]} hex`} />
              </span>
            </label>
          ))}
        </div>
      )}

      {checks && (
        <div className="overflow-x-auto"><table className="w-full text-base border-2 border-ink/20"><caption className="text-left font-semibold pb-1">Readability check (needs 4.5 or more)</caption>
          <tbody>{checks.map(([name, r]) => (
            <tr key={name} className="border-t border-ink/15"><th scope="row" className="text-left p-2 font-normal">{name}</th><td className="p-2 font-mono">{r.toFixed(2)}:1</td>
              <td className={`p-2 font-bold ${r >= 4.5 ? '' : 'text-danger'}`}>{r >= 4.5 ? <span className="inline-flex items-center gap-1"><Check className="w-4 h-4" aria-hidden="true" />Good</span> : <span className="inline-flex items-center gap-1"><X className="w-4 h-4" aria-hidden="true" />Too low</span>}</td></tr>
          ))}</tbody></table></div>
      )}
      {!checks && draft.preset === 'custom' && <p role="alert" className="text-danger font-semibold">Enter every colour as # and six letters or digits, for example #166534.</p>}

      <div className="grid sm:grid-cols-3 gap-3">
        <label className="block font-semibold">Text size<select value={draft.font_scale} onChange={(e) => set('font_scale', Number(e.target.value) as 100 | 112 | 125)} className={`${input} mt-1`}><option value={100}>Normal (100%)</option><option value={112}>Large (112%)</option><option value={125}>Extra large (125%)</option></select></label>
        <label className="block font-semibold">Corners<select value={draft.corner_style} disabled={locked} onChange={(e) => set('corner_style', e.target.value as ThemeSave['corner_style'])} className={`${input} mt-1`}><option value="soft">Very round</option><option value="rounded">Round</option><option value="sharp">Square</option></select></label>
        <label className="block font-semibold">Home page layout<select value={draft.home_layout} disabled={locked} onChange={(e) => set('home_layout', e.target.value as ThemeSave['home_layout'])} className={`${input} mt-1`}><option value="mic_center">Big microphone, slim header</option><option value="mic_with_leader">Microphone with leader card</option></select></label>
      </div>
      {locked && <p className="text-base">High contrast fixes the colours, corners, layout and links. Only the text size and the texts below can change.</p>}

      <fieldset className="grid sm:grid-cols-3 gap-2" disabled={locked}><legend className="font-semibold text-lg">Links shown to citizens</legend>
        {([['show_track_link', 'Track a complaint'], ['show_registry_link', 'Public complaint list'], ['show_ivr_link', 'Phone helpline page']] as const).map(([k, l]) => (
          <label key={k} className="flex items-center gap-3 min-h-12"><input type="checkbox" checked={draft[k]} onChange={(e) => set(k, e.target.checked)} className="w-6 h-6 accent-[var(--gs-primary)]" />{l}</label>
        ))}
      </fieldset>

      <div className="space-y-4">
        <h3 className="font-semibold text-lg">Texts (plain text only; fill all three languages or none)</h3>
        {BLOCKS.map(([b, label, max]) => (
          <fieldset key={b} className="grid sm:grid-cols-3 gap-2"><legend className="font-semibold">{label}</legend>
            {LANGS.map(([l, name]) => {
              const k = `${b}_${l}` as keyof ThemeSave;
              return <label key={l} className="block text-sm">{name}<input lang={l} maxLength={max} value={draft[k] as string} onChange={(e) => set(k, e.target.value as never)} className={`${input} mt-1`} /></label>;
            })}
          </fieldset>
        ))}
        {textIncomplete.length > 0 && <p role="alert" className="text-danger font-semibold">Fill all three languages for: {textIncomplete.join(', ')}.</p>}
      </div>

      {previewVars && (
        <div style={previewVars} className="rounded-gs border-2 border-ink/20 overflow-hidden" aria-label="Preview">
          <div style={{ background: 'var(--gs-background)', color: 'var(--gs-text)', fontSize: `${draft.font_scale}%` }}>
            <div className="bg-primary text-primary-ink p-3 font-bold">GramSetu</div>
            <div className="p-4 text-center space-y-3">
              {(draft.banner_en || '').trim() && <p className="bg-accent text-ink p-2 rounded-gs font-semibold">{draft.banner_en}</p>}
              <p className="text-xl font-extrabold text-primary">{draft.headline_en.trim() || 'Speak your problem. We will listen.'}</p>
              <span className="mx-auto w-20 h-20 rounded-full bg-primary text-primary-ink flex items-center justify-center text-3xl border-4 border-accent" aria-hidden="true">●</span>
              <p className="text-danger font-semibold">Error text looks like this</p>
              <p className="text-base">{draft.footer_en}</p>
            </div>
          </div>
        </div>
      )}

      <div className="flex flex-wrap gap-3">
        <button type="button" disabled={!canSave} onClick={() => run(() => saveTheme(draft), 'Appearance saved. Citizens see it on their next page load.')} className="min-h-12 px-5 rounded-gs bg-primary text-primary-ink font-bold inline-flex items-center gap-2 disabled:opacity-50"><Save className="w-5 h-5" aria-hidden="true" />Save appearance</button>
        <button type="button" disabled={busy || !dirty} onClick={() => setDraft(toSave(saved))} className="min-h-12 px-5 rounded-gs border-2 border-ink/40 font-bold">Undo changes</button>
        <button type="button" disabled={busy} onClick={() => { if (window.confirm('Go back to the built-in look and texts?')) void run(() => resetTheme(), 'Back to the default look.'); }} className="min-h-12 px-5 rounded-gs border-2 border-danger text-danger font-bold inline-flex items-center gap-2"><RotateCcw className="w-5 h-5" aria-hidden="true" />Reset to default</button>
      </div>

      {history.length > 0 && (
        <details className="rounded-gs border-2 border-ink/20 p-3"><summary className="cursor-pointer min-h-12 flex items-center gap-2 font-semibold"><History className="w-5 h-5" aria-hidden="true" />Last changes ({history.length})</summary>
          <ul className="space-y-1 pt-2 text-base">{history.map((h) => <li key={h.version}>v{h.version} · {new Date(h.updated_at).toLocaleString()} · {h.updated_by ?? 'system'} · {h.action === 'RESET' ? 'reset to default' : h.changed_fields.join(', ') || 'saved'}</li>)}</ul></details>
      )}
    </section>
  );
}
