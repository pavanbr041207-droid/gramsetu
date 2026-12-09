'use client';

import React, { useEffect, useState } from 'react';
import { useRouter } from 'next/navigation';
import Link from 'next/link';
import { AlertCircle, ArrowLeft, Check, Circle, Eye, EyeOff, KeyRound, Landmark, Loader2, User } from 'lucide-react';
import { ApiError, changePassword, loginOfficial } from '../../../lib/api';
import { useLang } from '../../../lib/useLang';
import { UI, type UIKey } from '../../../lib/ui';
import { LanguageButtons } from '../../../components/LanguageButtons';

// Quick-fill buttons exist only when the build sets NEXT_PUBLIC_DEMO_LOGIN=1 (never in production builds).
const DEMO = process.env.NEXT_PUBLIC_DEMO_LOGIN === '1';
const DEMO_USERS = ['admin', 'supervisor', 'emp_sanitation1', 'emp_water1'];
const MIN_PASSWORD = 10;

/** Backend error `code` (api.ts after the merge) with a status fallback, so this page works before and after the merge. */
function errorKey(err: unknown, fallback: UIKey): { key: UIKey; seconds?: number } {
  if (!(err instanceof ApiError)) return { key: fallback };
  const code = (err as { code?: string }).code;
  const params = (err as { params?: Record<string, unknown> }).params ?? {};
  const secs = typeof params.retry_after_seconds === 'number' ? Math.max(1, Math.ceil(params.retry_after_seconds)) : undefined;
  if (err.status === 0 || code === 'NETWORK') return { key: 'loginErrNetwork' };
  if (code === 'LOGIN_LOCKED' || (!code && err.status === 429)) return { key: secs ? 'loginErrLocked' : 'loginErrLockedNoTime', seconds: secs };
  if (code === 'RATE_LIMITED') return { key: secs ? 'loginErrLocked' : 'loginErrLockedNoTime', seconds: secs };
  if (code === 'LOGIN_INVALID' || (!code && err.status === 401)) return { key: 'loginErrInvalid' };
  if (code === 'PASSWORD_WEAK') return { key: 'pwErrWeak' };
  if (code === 'PASSWORD_SAME_AS_OLD') return { key: 'pwErrSame' };
  if (code === 'AUTH_EXPIRED') return { key: 'loginErrExpired' };
  if (code === 'FORBIDDEN_ROLE' || code === 'FORBIDDEN_TALUK' || (!code && err.status === 403)) return { key: 'loginErrForbidden' };
  if (err.status >= 500) return { key: 'loginErrServer' };
  return { key: fallback };
}

function Rule({ ok, text, okLabel, noLabel }: { ok: boolean; text: string; okLabel: string; noLabel: string }) {
  return (
    <li className="flex items-center gap-2 min-h-8">
      {ok ? <Check className="w-5 h-5 shrink-0 text-primary" aria-hidden="true" /> : <Circle className="w-5 h-5 shrink-0 text-ink/60" aria-hidden="true" />}
      <span className={ok ? 'font-semibold text-primary' : 'text-ink'}>{text}</span>
      <span className="sr-only">{ok ? okLabel : noLabel}</span>
    </li>
  );
}

export default function OfficialLoginPage() {
  const router = useRouter();
  const [lang, setLang] = useLang();
  const t = UI[lang];

  const [identifier, setIdentifier] = useState('');
  const [password, setPassword] = useState('');
  const [showPw, setShowPw] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<{ key: UIKey; seconds?: number } | null>(null);
  const [lockLeft, setLockLeft] = useState(0);
  const [mustChange, setMustChange] = useState(false);
  const [newPw, setNewPw] = useState('');
  const [showNewPw, setShowNewPw] = useState(false);

  // Lock-out countdown: the sign-in button stays off until the server's wait time is over.
  useEffect(() => {
    if (lockLeft <= 0) return;
    const id = window.setInterval(() => setLockLeft((s) => (s > 0 ? s - 1 : 0)), 1000);
    return () => window.clearInterval(id);
  }, [lockLeft > 0]); // eslint-disable-line react-hooks/exhaustive-deps

  // When the wait is over, remove the stale "wait N seconds" message.
  useEffect(() => {
    if (lockLeft === 0) setError((e) => (e && e.key === 'loginErrLocked' ? null : e));
  }, [lockLeft]);

  function fail(err: unknown, fallback: UIKey) {
    const e = errorKey(err, fallback);
    setError(e);
    if (e.seconds && e.key === 'loginErrLocked') setLockLeft(e.seconds);
  }

  async function submit(e: React.FormEvent) {
    e.preventDefault();
    if (lockLeft > 0) return;
    setBusy(true); setError(null);
    try {
      const s = await loginOfficial(identifier.trim(), password);
      if (s.must_change_password) setMustChange(true);
      else router.push(s.role === 'TALUK_OFFICER' ? '/official/taluk' : '/official/dashboard');
    } catch (err) { fail(err, 'loginErrGeneric'); } finally { setBusy(false); }
  }

  async function change(e: React.FormEvent) {
    e.preventDefault();
    setBusy(true); setError(null);
    try {
      await changePassword(password, newPw);
      const s = await loginOfficial(identifier.trim(), newPw);   // old token was revoked by the password change
      router.push(s.role === 'TALUK_OFFICER' ? '/official/taluk' : '/official/dashboard');
    } catch (err) { fail(err, 'pwErrGeneric'); } finally { setBusy(false); }
  }

  const rules = {
    length: newPw.length >= MIN_PASSWORD,
    upper: /[A-Z]/.test(newPw),
    lower: /[a-z]/.test(newPw),
    digit: /\d/.test(newPw),
  };
  const newPwOk = rules.length && rules.upper && rules.lower && rules.digit;

  const message = error ? t[error.key].replace('{s}', String(lockLeft > 0 ? lockLeft : error.seconds ?? '')) : null;
  const field = 'w-full min-h-12 rounded-gs border-2 border-ink/40 bg-surface px-3 py-2 text-lg text-ink placeholder:text-ink/60';
  const primaryBtn = 'w-full min-h-14 rounded-gs bg-primary text-primary-ink font-bold text-lg inline-flex items-center justify-center gap-2 disabled:opacity-60 disabled:cursor-not-allowed';
  const eyeBtn = 'absolute right-1 top-1/2 -translate-y-1/2 min-h-12 min-w-12 inline-flex items-center justify-center rounded-gs text-ink';

  return (
    <main className="min-h-screen bg-background text-ink flex flex-col">
      {/* saffron | white | green stripe */}
      <div className="flex h-2" aria-hidden="true"><div className="flex-1 bg-accent" /><div className="flex-1 bg-surface" /><div className="flex-1 bg-primary" /></div>

      <div className="flex-1 flex items-start sm:items-center justify-center p-4">
        <div className="w-full max-w-md space-y-4">
          <div className="flex items-center justify-between gap-3">
            <Link href="/" className="inline-flex items-center gap-2 min-h-12 px-1 text-primary font-semibold underline underline-offset-4">
              <ArrowLeft className="w-5 h-5" aria-hidden="true" />{t.loginBackHome}
            </Link>
          </div>
          <LanguageButtons lang={lang} onChange={(l) => setLang(l)} />

          <section className="rounded-gs bg-surface border-2 border-primary overflow-hidden shadow-sm">
            <header className="bg-primary text-primary-ink p-5 flex items-center gap-3">
              <Landmark className="w-9 h-9 shrink-0" aria-hidden="true" />
              <div>
                <p className="text-sm opacity-90">{t.appName}</p>
                <h1 className="text-2xl font-bold leading-tight">{mustChange ? t.pwTitle : t.loginTitle}</h1>
              </div>
            </header>

            <div className="p-5 space-y-5">
              <p className="text-base">{mustChange ? t.pwIntro : t.loginIntro}</p>

              {message && (
                <p role="alert" className="flex gap-2 rounded-gs border-2 border-danger bg-surface p-3 text-danger font-semibold">
                  <AlertCircle className="w-6 h-6 shrink-0" aria-hidden="true" />{message}
                </p>
              )}

              {!mustChange ? (
                <form onSubmit={submit} className="space-y-4">
                  <label className="block">
                    <span className="flex items-center gap-2 text-base font-semibold mb-1"><User className="w-5 h-5" aria-hidden="true" />{t.loginUser}</span>
                    <input value={identifier} onChange={(e) => setIdentifier(e.target.value)} autoComplete="username" autoCapitalize="none" spellCheck={false} required className={field} />
                  </label>
                  <label className="block">
                    <span className="flex items-center gap-2 text-base font-semibold mb-1"><KeyRound className="w-5 h-5" aria-hidden="true" />{t.loginPassword}</span>
                    <span className="relative block">
                      <input type={showPw ? 'text' : 'password'} value={password} onChange={(e) => setPassword(e.target.value)} autoComplete="current-password" required className={`${field} pr-14`} />
                      <button type="button" onClick={() => setShowPw((v) => !v)} aria-label={showPw ? t.loginHide : t.loginShow} aria-pressed={showPw} className={eyeBtn}>
                        {showPw ? <EyeOff className="w-6 h-6" aria-hidden="true" /> : <Eye className="w-6 h-6" aria-hidden="true" />}
                      </button>
                    </span>
                  </label>
                  <button type="submit" disabled={busy || lockLeft > 0 || !identifier || !password} className={primaryBtn}>
                    {busy && <Loader2 className="w-5 h-5 animate-spin" aria-hidden="true" />}{t.loginSubmit}
                  </button>
                  {DEMO && (
                    <div className="pt-2">
                      <p className="text-sm mb-2">{t.loginDemoHint}</p>
                      <div className="flex flex-wrap gap-2">
                        {DEMO_USERS.map((u) => (
                          <button key={u} type="button" onClick={() => setIdentifier(u)} className="min-h-12 px-4 rounded-gs border-2 border-primary text-primary font-semibold bg-surface">{u}</button>
                        ))}
                      </div>
                    </div>
                  )}
                </form>
              ) : (
                <form onSubmit={change} className="space-y-4">
                  <label className="block">
                    <span className="flex items-center gap-2 text-base font-semibold mb-1"><KeyRound className="w-5 h-5" aria-hidden="true" />{t.pwNew}</span>
                    <span className="relative block">
                      <input type={showNewPw ? 'text' : 'password'} value={newPw} onChange={(e) => setNewPw(e.target.value)} autoComplete="new-password" required aria-describedby="pw-rules" className={`${field} pr-14`} />
                      <button type="button" onClick={() => setShowNewPw((v) => !v)} aria-label={showNewPw ? t.loginHide : t.loginShow} aria-pressed={showNewPw} className={eyeBtn}>
                        {showNewPw ? <EyeOff className="w-6 h-6" aria-hidden="true" /> : <Eye className="w-6 h-6" aria-hidden="true" />}
                      </button>
                    </span>
                  </label>
                  <ul id="pw-rules" className="rounded-gs border-2 border-ink/30 p-3">
                    <Rule ok={rules.length} text={t.pwRuleLength.replace('{n}', String(MIN_PASSWORD))} okLabel={t.ruleMet} noLabel={t.ruleNotMet} />
                    <Rule ok={rules.upper} text={t.pwRuleUpper} okLabel={t.ruleMet} noLabel={t.ruleNotMet} />
                    <Rule ok={rules.lower} text={t.pwRuleLower} okLabel={t.ruleMet} noLabel={t.ruleNotMet} />
                    <Rule ok={rules.digit} text={t.pwRuleDigit} okLabel={t.ruleMet} noLabel={t.ruleNotMet} />
                  </ul>
                  <button type="submit" disabled={busy || !newPwOk} className={primaryBtn}>
                    {busy && <Loader2 className="w-5 h-5 animate-spin" aria-hidden="true" />}{t.pwSubmit}
                  </button>
                </form>
              )}
            </div>
          </section>
        </div>
      </div>
    </main>
  );
}
