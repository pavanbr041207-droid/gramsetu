'use client';

import React, { useState } from 'react';
import Link from 'next/link';
import { PhoneCall, ArrowLeft, Shield, Sparkles, BookOpen } from 'lucide-react';
import { Navbar } from '../../components/Navbar';
import { IVRPhoneSimulator } from '../../components/IVRPhoneSimulator';
import { translations } from '../../lib/translations';

export default function IVRPage() {
  const [currentLang, setCurrentLang] = useState('en');

  return (
    <div className="min-h-screen bg-slate-50 text-gray-900 flex flex-col font-sans">
      <Navbar currentLang={currentLang} onLanguageChange={setCurrentLang} />

      <main className="flex-1 max-w-6xl w-full mx-auto px-4 py-8 space-y-8">
        {/* Banner */}
        <div className="flex flex-col sm:flex-row items-start sm:items-center justify-between gap-4 border-b pb-4">
          <div>
            <div className="flex items-center gap-2">
              <span className="px-2.5 py-0.5 rounded-full bg-emerald-100 text-emerald-800 text-xs font-bold border border-emerald-300">
                Multi-Channel Architecture
              </span>
              <span className="text-xs text-gray-500 font-mono">Channel: IVR_TELEPHONE</span>
            </div>
            <h1 className="text-2xl sm:text-3xl font-bold font-serif text-emerald-950 mt-1">
              Gram Panchayat Telephone / IVR Helpline
            </h1>
            <p className="text-xs text-gray-600 max-w-2xl mt-1">
              For citizens without smartphones or internet access. Callers speak into an automated IVR,
              which transcribes speech, extracts civic issue parameters, reads back the summary, and creates
              tickets through the exact same backend service as the web portal.
            </p>
          </div>

          <Link
            href="/"
            className="flex items-center gap-1 text-xs font-bold text-emerald-800 hover:underline"
          >
            <ArrowLeft className="w-4 h-4" />
            <span>Back to Web Portal</span>
          </Link>
        </div>

        {/* Interactive Simulator */}
        <section>
          <IVRPhoneSimulator />
        </section>

        {/* Technical Architecture Notes for Evaluation */}
        <div className="bg-white rounded-2xl border border-gray-200 p-6 space-y-4 shadow-xs">
          <div className="flex items-center gap-2 text-emerald-900 font-bold text-sm">
            <BookOpen className="w-4 h-4 text-emerald-700" />
            <span>Telephony Architecture & Webhook Contracts</span>
          </div>

          <div className="grid grid-cols-1 md:grid-cols-2 gap-4 text-xs">
            <div className="p-3 bg-gray-50 rounded-xl border border-gray-200 space-y-1">
              <span className="font-mono font-bold text-emerald-800 block">
                POST /api/v1/telephony/inbound
              </span>
              <p className="text-gray-600">
                Fires when call arrives on carrier number (Exotel/Twilio). Initializes an IVR conversation session and returns TwiML &lt;Say&gt; and &lt;Record&gt; instructions.
              </p>
            </div>

            <div className="p-3 bg-gray-50 rounded-xl border border-gray-200 space-y-1">
              <span className="font-mono font-bold text-emerald-800 block">
                POST /api/v1/telephony/recording
              </span>
              <p className="text-gray-600">
                Receives the recorded voice stream, passes it to the provider-agnostic STT engine, normalizes filler words, runs schema extraction, and reads back complaint.
              </p>
            </div>

            <div className="p-3 bg-gray-50 rounded-xl border border-gray-200 space-y-1">
              <span className="font-mono font-bold text-emerald-800 block">
                POST /api/v1/telephony/transcript
              </span>
              <p className="text-gray-600">
                Streaming speech-to-text integration for real-time natural language dialogue, DTMF gathering, and confirmation.
              </p>
            </div>

            <div className="p-3 bg-gray-50 rounded-xl border border-gray-200 space-y-1">
              <span className="font-mono font-bold text-emerald-800 block">
                Shared Complaint Lifecycle
              </span>
              <p className="text-gray-600">
                Tickets registered via phone receive ticket numbers (e.g. GS-2026-XXXX) with automated SMS delivery, identical SLA routing, and supervisor oversight.
              </p>
            </div>
          </div>
        </div>
      </main>
    </div>
  );
}
