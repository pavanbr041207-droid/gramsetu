'use client';

import React, { useState } from 'react';
import { useRouter } from 'next/navigation';
import Link from 'next/link';
import { AlertCircle, ArrowLeft, KeyRound, Loader2, Shield, User } from 'lucide-react';
import { ApiError, changePassword, loginOfficial } from '../../../lib/api';

// Quick-fill buttons exist only when the build sets NEXT_PUBLIC_DEMO_LOGIN=1 (never in production builds).
const DEMO = process.env.NEXT_PUBLIC_DEMO_LOGIN === '1';
const DEMO_USERS = ['admin', 'supervisor', 'emp_sanitation1', 'emp_water1'];

export default function OfficialLoginPage() {
  const router = useRouter();
  const [identifier, setIdentifier] = useState('');
  const [password, setPassword] = useState('');
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [mustChange, setMustChange] = useState(false);
  const [newPw, setNewPw] = useState('');

  async function submit(e: React.FormEvent) {
    e.preventDefault();
    setBusy(true); setError(null);
    try {
      const s = await loginOfficial(identifier.trim(), password);
      if (s.must_change_password) setMustChange(true);
      else router.push('/official/dashboard');
    } catch (err) {
      setError(err instanceof ApiError ? (err.status === 0 ? 'No internet connection' : err.message) : 'Login failed');
    } finally { setBusy(false); }
  }

  async function change(e: React.FormEvent) {
    e.preventDefault();
    setBusy(true); setError(null);
    try {
      await changePassword(password, newPw);
      await loginOfficial(identifier.trim(), newPw);   // old token was revoked by the password change
      router.push('/official/dashboard');
    } catch (err) { setError(err instanceof ApiError ? err.message : 'Could not change password'); } finally { setBusy(false); }
  }

  const input = 'w-full rounded-lg bg-slate-800 border border-slate-600 p-3 text-lg text-white placeholder-slate-400';
  return (
    <div className="min-h-screen bg-slate-900 text-gray-100 flex items-center justify-center p-4">
      <div className="w-full max-w-md space-y-5">
        <Link href="/" className="inline-flex items-center gap-2 text-slate-300 underline"><ArrowLeft className="w-4 h-4" />Citizen home</Link>
        <div className="rounded-2xl bg-slate-800 border border-slate-700 p-6 space-y-5">
          <h1 className="text-2xl font-bold flex items-center gap-2"><Shield className="w-6 h-6 text-amber-300" />Official login</h1>
          <p className="text-sm text-slate-300">For Panchayat employees, supervisors and administrators. Citizens do not need to sign in.</p>
          {error && <p role="alert" className="flex gap-2 rounded-lg bg-red-950 border border-red-700 p-3 text-red-200"><AlertCircle className="w-5 h-5 shrink-0" />{error}</p>}

          {!mustChange ? (
            <form onSubmit={submit} className="space-y-4">
              <label className="block"><span className="flex items-center gap-1 text-sm mb-1"><User className="w-4 h-4" />Username or mobile number</span>
                <input value={identifier} onChange={(e) => setIdentifier(e.target.value)} autoComplete="username" required className={input} /></label>
              <label className="block"><span className="flex items-center gap-1 text-sm mb-1"><KeyRound className="w-4 h-4" />Password</span>
                <input type="password" value={password} onChange={(e) => setPassword(e.target.value)} autoComplete="current-password" required className={input} /></label>
              <button type="submit" disabled={busy || !identifier || !password} className="w-full min-h-12 rounded-lg bg-amber-400 text-gray-950 font-bold text-lg disabled:opacity-50 inline-flex items-center justify-center gap-2">{busy && <Loader2 className="w-5 h-5 animate-spin" />}Sign in</button>
              {DEMO && <div className="flex flex-wrap gap-2 pt-2 text-xs">{DEMO_USERS.map((u) => <button key={u} type="button" onClick={() => setIdentifier(u)} className="px-2 py-1 rounded bg-slate-700">{u}</button>)}</div>}
            </form>
          ) : (
            <form onSubmit={change} className="space-y-4">
              <p className="rounded-lg bg-amber-950 border border-amber-700 p-3 text-amber-100">Please set a new password before continuing (at least 10 characters with upper case, lower case and a digit).</p>
              <input type="password" value={newPw} onChange={(e) => setNewPw(e.target.value)} autoComplete="new-password" placeholder="New password" required className={input} />
              <button type="submit" disabled={busy || newPw.length < 10} className="w-full min-h-12 rounded-lg bg-amber-400 text-gray-950 font-bold text-lg disabled:opacity-50">Change password</button>
            </form>
          )}
        </div>
      </div>
    </div>
  );
}
