'use client';

import React, { useCallback, useEffect, useRef, useState } from 'react';
import { Phone, PhoneOff, PhoneCall, Mic, Code2, MessageSquare, CheckCircle, Clock, Loader2, Square } from 'lucide-react';
import { simulateIVRStep, uploadIvrRecording } from '../lib/api';
import { DEFAULT_AUTO, micSupported, useRecorder } from '../lib/recorder';
import { speechService } from '../lib/speech';
import { UI, localeOf } from '../lib/ui';
import type { Lang } from '../lib/useLang';

type Log = { sender: 'IVR' | 'CALLER'; text: string; time: string; language?: string };
type Segment = { language: string; text: string };

/** Phone helpline test console. The caller speaks into the microphone (the recording goes to /telephony/recording-upload,
 *  the same pipeline as the website) or types test sentences. The three-language greeting is shown as text. */
export const IVRPhoneSimulator: React.FC<{ lang: Lang }> = ({ lang }) => {
  const t = UI[lang];
  const rec = useRecorder();
  const [callActive, setCallActive] = useState(false);
  const [callDuration, setCallDuration] = useState(0);
  const [callSid, setCallSid] = useState('');
  const [currentStep, setCurrentStep] = useState('DISCONNECTED');
  const [twimlXml, setTwimlXml] = useState('');
  const [ticketId, setTicketId] = useState<string | null>(null);
  const [callerPhone, setCallerPhone] = useState('9876543210');
  const [typed, setTyped] = useState('');
  const [isProcessing, setIsProcessing] = useState(false);
  const [notice, setNotice] = useState<string | null>(null);
  const [greeting, setGreeting] = useState<Segment[]>([]);
  const [callLog, setCallLog] = useState<Log[]>([]);
  const logEnd = useRef<HTMLDivElement | null>(null);

  useEffect(() => {
    if (!callActive) { setCallDuration(0); return; }
    const id = setInterval(() => setCallDuration((p) => p + 1), 1000);
    return () => clearInterval(id);
  }, [callActive]);

  useEffect(() => { logEnd.current?.scrollIntoView({ block: 'nearest' }); }, [callLog.length]);

  const addLog = (sender: Log['sender'], text: string, language?: string) => {
    const time = new Date().toLocaleTimeString(localeOf(lang), { minute: '2-digit', second: '2-digit' });
    setCallLog((prev) => [...prev, { sender, text, time, language }]);
  };

  /** Speak the segments one after another (each in its own language), or the single text in the page language. */
  const speakAll = useCallback((segs: Segment[] | undefined, fallback: string) => {
    const list = segs && segs.length > 0 ? segs : [{ language: lang, text: fallback }];
    const next = (i: number) => { if (i < list.length) speechService.speak(list[i].text, list[i].language, () => next(i + 1)); };
    next(0);
  }, [lang]);

  const applyReply = (step: string, speech: string, segs: Segment[] | undefined, xml: string | undefined, ticket?: string | null) => {
    setCurrentStep(step);
    setTwimlXml(xml || '');
    if (segs && segs.length > 0) segs.forEach((s) => addLog('IVR', s.text, s.language)); else addLog('IVR', speech, lang);
    speakAll(segs, speech);
    if (ticket) setTicketId(ticket);
  };

  const handleStartCall = async () => {
    const sid = `CALL-${Date.now().toString().slice(-6)}`;
    setCallSid(sid); setCallActive(true); setCurrentStep('CONNECTING'); setIsProcessing(true);
    setTicketId(null); setCallLog([]); setNotice(null); setGreeting([]);
    try {
      const res = await simulateIVRStep({ call_sid: sid, action: 'DIAL', caller_phone: callerPhone });
      setGreeting(res.speech_segments ?? []);
      applyReply(res.step, res.system_speech, res.speech_segments, res.twiml_xml);
    } catch {
      setNotice(t.ivrConnFail); setCallActive(false); setCurrentStep('DISCONNECTED');
    } finally { setIsProcessing(false); }
  };

  const typedStep = async (action: 'SPEAK' | 'CONFIRM', text?: string) => {
    if (!callActive) return;
    setIsProcessing(true); setNotice(null);
    addLog('CALLER', action === 'CONFIRM' ? '#' : text || '');
    try {
      const res = await simulateIVRStep({ call_sid: callSid, action, user_speech_input: text, caller_phone: callerPhone });
      applyReply(res.step, res.system_speech, res.speech_segments, res.twiml_xml, res.ticket_id);
    } catch { setNotice(t.ivrConnFail); } finally { setIsProcessing(false); }
  };

  // ---- microphone: record the caller, then post the audio file to the telephony upload endpoint
  const speakIntoPhone = async () => {
    speechService.stopSpeaking();
    setNotice(null);
    await rec.start(DEFAULT_AUTO);
  };
  useEffect(() => {
    if (rec.state !== 'stopped' || !rec.result) return;
    const res = rec.result;
    rec.reset();
    if (!(res.reason === 'manual' || res.heardSpeech)) { setNotice(t.ivrNoSpeech); return; }
    void (async () => {
      setIsProcessing(true);
      addLog('CALLER', '🎤');
      try {
        const out = await uploadIvrRecording(callSid, res.blob, res.seconds);
        const turn = out.turn_result;
        applyReply(turn.current_state, turn.clarification_prompt || turn.system_response || '', turn.speech_segments, out.twiml_xml, turn.ticket_id);
      } catch { setNotice(t.ivrConnFail); } finally { setIsProcessing(false); }
    })();
  // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [rec.state, rec.result]);
  useEffect(() => { if (rec.error) setNotice(t.micUnavailable); }, [rec.error, t.micUnavailable]);

  const handleHangup = () => {
    speechService.stopSpeaking(); rec.stop(); rec.reset();
    setCallActive(false); setCurrentStep('DISCONNECTED');
  };

  const fmt = (sec: number) => `${Math.floor(sec / 60)}:${String(sec % 60).padStart(2, '0')}`;
  const recording = rec.state === 'recording' || rec.state === 'paused';
  const field = 'w-full min-h-12 rounded-gs border-2 border-ink/40 bg-surface p-3 text-lg text-ink';
  const bigBtn = 'w-full min-h-14 rounded-gs font-bold text-lg inline-flex items-center justify-center gap-2 disabled:opacity-50';

  return (
    <div className="grid grid-cols-1 lg:grid-cols-12 gap-6 max-w-5xl mx-auto">
      {/* ---- the phone */}
      <div className="lg:col-span-5 flex justify-center">
        <div className="w-full max-w-sm rounded-[2rem] bg-ink text-primary-ink p-4 border-4 border-ink/70 space-y-4">
          <div className="rounded-[1.5rem] bg-black/40 p-4 min-h-[22rem] flex flex-col justify-between gap-4">
            <div className="text-center space-y-1">
              <p className="text-base font-bold" aria-live="polite">{callActive ? t.ivrActive : t.ivrStandby}</p>
              <p className="text-xl font-bold tracking-wide">1800-GRAMSETU</p>
              {callActive && <p className="text-base font-mono flex items-center justify-center gap-1"><Clock className="w-4 h-4" aria-hidden="true" />{fmt(callDuration)}</p>}
            </div>

            <div className="flex flex-col items-center gap-2">
              <div className={`w-24 h-24 rounded-full flex items-center justify-center border-4 ${callActive ? 'border-accent animate-pulse' : 'border-primary-ink/40'}`} aria-hidden="true">
                {isProcessing ? <Loader2 className="w-10 h-10 animate-spin" /> : <PhoneCall className="w-10 h-10" />}
              </div>
              {callActive && <p className="text-base font-semibold">{recording ? `${t.listening} ${fmt(rec.seconds)}` : currentStep.replace(/_/g, ' ')}</p>}
            </div>

            <div className="space-y-3">
              {!callActive ? (
                <>
                  <label className="block text-base">{t.ivrYourNumber}
                    <input value={callerPhone} onChange={(e) => setCallerPhone(e.target.value.replace(/[^\d+]/g, '').slice(0, 14))} inputMode="tel" className={`${field} mt-1 text-center font-mono`} />
                  </label>
                  <button type="button" onClick={handleStartCall} disabled={isProcessing} className={`${bigBtn} bg-primary text-primary-ink border-2 border-primary-ink`}><Phone className="w-6 h-6" aria-hidden="true" />{t.ivrDial}</button>
                </>
              ) : (
                <>
                  {micSupported() && (recording
                    ? <button type="button" onClick={rec.stop} className={`${bigBtn} bg-danger text-white`}><Square className="w-6 h-6" aria-hidden="true" />{t.doneSpeaking}</button>
                    : <button type="button" onClick={speakIntoPhone} disabled={isProcessing} className={`${bigBtn} bg-primary text-primary-ink border-2 border-primary-ink`}><Mic className="w-6 h-6" aria-hidden="true" />{t.ivrSpeak}</button>)}
                  {currentStep === 'CONFIRMATION' && <button type="button" onClick={() => typedStep('CONFIRM')} disabled={isProcessing} className={`${bigBtn} bg-accent text-ink`}><CheckCircle className="w-6 h-6" aria-hidden="true" />{t.ivrConfirm}</button>}
                  <button type="button" onClick={handleHangup} className={`${bigBtn} bg-danger text-white`}><PhoneOff className="w-6 h-6" aria-hidden="true" />{t.ivrEnd}</button>
                </>
              )}
            </div>
          </div>
        </div>
      </div>

      {/* ---- text side */}
      <div className="lg:col-span-7 space-y-5">
        {notice && <p role="alert" className="rounded-gs bg-surface border-2 border-danger p-3 text-danger font-semibold">{notice}</p>}

        {greeting.length > 0 && (
          <section className="rounded-gs bg-surface border-2 border-primary p-4 space-y-2" aria-label={t.ivrGreeting}>
            <h3 className="font-bold text-primary">{t.ivrGreeting}</h3>
            {greeting.map((g, i) => <p key={i} lang={g.language} className="text-lg">{g.text}</p>)}
          </section>
        )}

        {ticketId && (
          <div className="p-4 rounded-gs bg-surface border-2 border-primary text-center space-y-1" role="status">
            <p className="flex items-center justify-center gap-2 font-bold text-lg"><CheckCircle className="w-6 h-6 text-primary" aria-hidden="true" />{t.ivrTicketCreated}</p>
            <p className="text-3xl font-mono font-extrabold text-primary break-all select-all">{ticketId}</p>
          </div>
        )}

        <section className="rounded-gs bg-surface border-2 border-ink/20 p-4 space-y-3" aria-label={t.ivrLog}>
          <h3 className="flex items-center gap-2 font-bold text-lg"><MessageSquare className="w-5 h-5 text-primary" aria-hidden="true" />{t.ivrLog}</h3>
          <div role="log" aria-live="polite" className="max-h-72 overflow-y-auto space-y-2 p-2 bg-background rounded-gs">
            {callLog.length === 0 ? <p className="text-center py-6 text-lg">{t.ivrLogEmpty}</p> : callLog.map((l, i) => (
              <div key={i} className={`flex ${l.sender === 'CALLER' ? 'justify-end' : 'justify-start'}`}>
                <div className={`max-w-[90%] rounded-gs p-3 ${l.sender === 'CALLER' ? 'bg-accent/50 border-2 border-ink/30' : 'bg-surface border-2 border-primary'}`}>
                  <p className="text-sm font-bold">{l.sender === 'CALLER' ? t.ivrCaller : t.ivrSystem} · {l.time}</p>
                  <p lang={l.language} className="text-lg">{l.text}</p>
                </div>
              </div>
            ))}
            <div ref={logEnd} />
          </div>
        </section>

        {callActive && (
          <details className="rounded-gs border-2 border-ink/30 bg-surface p-3">
            <summary className="cursor-pointer min-h-12 flex items-center font-semibold text-lg">{t.ivrTestTools}</summary>
            <div className="space-y-3 pt-3">
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-2">
                {['Drainage is overflowing near Government School in Rampur', 'Drinking water tap leaking at Maruti Temple in Shivpur', 'Street light not working in Belur market area', 'Rampur village near bus stop'].map((s) => (
                  <button key={s} type="button" onClick={() => typedStep('SPEAK', s)} disabled={isProcessing} className="text-left min-h-12 p-3 rounded-gs bg-background border-2 border-ink/30 text-base">{s}</button>
                ))}
              </div>
              <form className="flex gap-2" onSubmit={(e) => { e.preventDefault(); if (typed.trim()) { const x = typed; setTyped(''); void typedStep('SPEAK', x); } }}>
                <input value={typed} onChange={(e) => setTyped(e.target.value)} placeholder={t.ivrTypeCaller} aria-label={t.ivrTypeCaller} className={field} />
                <button type="submit" disabled={!typed.trim() || isProcessing} className="min-h-12 px-5 rounded-gs bg-primary text-primary-ink font-bold disabled:opacity-50">{t.ivrSendCaller}</button>
              </form>
            </div>
          </details>
        )}

        <details className="rounded-gs bg-ink text-primary-ink p-4 font-mono text-sm">
          <summary className="cursor-pointer min-h-12 flex items-center gap-2 font-bold"><Code2 className="w-5 h-5" aria-hidden="true" />{t.ivrDevNotes}</summary>
          <pre className="overflow-x-auto max-h-48 p-2 whitespace-pre-wrap break-all">{twimlXml || '<!-- provider XML appears here after dialing -->'}</pre>
        </details>
      </div>
    </div>
  );
};
