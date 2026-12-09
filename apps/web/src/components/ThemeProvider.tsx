'use client';

import React, { createContext, useContext, useEffect, useMemo, useState } from 'react';
import { getThemePublic } from '../lib/api';
import type { Theme } from '../lib/types';
import type { Lang } from '../lib/useLang';

/** Reads the admin-controlled appearance from GET /theme/public and applies it as CSS variables.
 *  Colours are re-checked here (#RRGGBB only) and all theme text is rendered as plain text by React, never as HTML. */

const HEX = /^#[0-9a-fA-F]{6}$/;
const RADIUS: Record<Theme['corner_style'], string> = { soft: '1.5rem', rounded: '1rem', sharp: '0.375rem' };
const SCALES = [100, 112, 125];

type TextBlock = 'headline' | 'subheadline' | 'banner' | 'footer';
interface ThemeCtx { theme: Theme | null; text: (block: TextBlock, lang: Lang) => string }

const Ctx = createContext<ThemeCtx>({ theme: null, text: () => '' });
export const useTheme = () => useContext(Ctx);

export function applyTheme(theme: Theme, root: HTMLElement = document.documentElement) {
  const set = (name: string, value: string | undefined) => { if (value && HEX.test(value)) root.style.setProperty(name, value); };
  set('--gs-primary', theme.color_primary);
  set('--gs-accent', theme.color_accent);
  set('--gs-background', theme.color_background);
  set('--gs-surface', theme.color_surface);
  set('--gs-text', theme.color_text);
  set('--gs-danger', theme.color_danger);
  root.style.setProperty('--gs-primary-ink', '#ffffff');
  root.style.setProperty('--gs-radius', RADIUS[theme.corner_style] ?? RADIUS.rounded);
  root.style.setProperty('--gs-font-scale', `${SCALES.includes(theme.font_scale) ? theme.font_scale : 100}%`);
}

export function ThemeProvider({ children, initial }: { children: React.ReactNode; initial?: Theme | null }) {
  const [theme, setTheme] = useState<Theme | null>(initial ?? null);

  useEffect(() => {
    let cancelled = false;
    getThemePublic().then((t) => { if (!cancelled) setTheme(t); }).catch(() => undefined);   // keep the built-in defaults when the server is unreachable
    return () => { cancelled = true; };
  }, []);

  useEffect(() => { if (theme) applyTheme(theme); }, [theme]);

  const value = useMemo<ThemeCtx>(() => ({
    theme,
    text: (block, lang) => {
      const v = theme ? (theme as unknown as Record<string, string | undefined>)[`${block}_${lang}`] : '';
      return typeof v === 'string' ? v.trim() : '';
    },
  }), [theme]);

  return <Ctx.Provider value={value}>{children}</Ctx.Provider>;
}
