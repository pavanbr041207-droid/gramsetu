'use client';

import React, { useState, useEffect } from 'react';
import {
  Phone,
  PhoneOff,
  PhoneCall,
  Mic,
  Volume2,
  Code2,
  MessageSquare,
  CheckCircle,
  Clock,
  Sparkles,
  Loader2,
} from 'lucide-react';
import { simulateIVRStep } from '../lib/api';
import { speechService } from '../lib/speech';

export const IVRPhoneSimulator: React.FC = () => {
  const [callActive, setCallActive] = useState(false);
  const [callDuration, setCallDuration] = useState(0);
  const [callSid, setCallSid] = useState('');
  const [currentStep, setCurrentStep] = useState<string>('DISCONNECTED');
  const [systemSpeech, setSystemSpeech] = useState<string>('');
  const [twimlXml, setTwimlXml] = useState<string>('');
  const [ticketId, setTicketId] = useState<string | null>(null);
  const [callerPhone, setCallerPhone] = useState('9876543210');
  const [callerSpeechInput, setCallerSpeechInput] = useState('');
  const [isProcessing, setIsProcessing] = useState(false);
  const [callLog, setCallLog] = useState<{ sender: 'IVR' | 'CALLER'; text: string; time: string }[]>([]);

  // Timer
  useEffect(() => {
    let interval: ReturnType<typeof setInterval> | undefined;
    if (callActive) {
      interval = setInterval(() => {
        setCallDuration((prev) => prev + 1);
      }, 1000);
    } else {
      setCallDuration(0);
    }
    return () => clearInterval(interval);
  }, [callActive]);

  const addLog = (sender: 'IVR' | 'CALLER', text: string) => {
    const time = new Date().toLocaleTimeString('en-IN', { minute: '2-digit', second: '2-digit' });
    setCallLog((prev) => [...prev, { sender, text, time }]);
  };

  const handleStartCall = async () => {
    const sid = `CALL-${Date.now().toString().slice(-6)}`;
    setCallSid(sid);
    setCallActive(true);
    setCurrentStep('CONNECTING');
    setIsProcessing(true);
    setTicketId(null);
    setCallLog([]);

    try {
      const res = await simulateIVRStep({
        call_sid: sid,
        action: 'DIAL',
        caller_phone: callerPhone,
      });

      setCurrentStep(res.step);
      setSystemSpeech(res.system_speech);
      setTwimlXml(res.twiml_xml || '');
      addLog('IVR', res.system_speech);
      speechService.speak(res.system_speech, 'en');
    } catch (caught) {
      const err = caught as Error;
      setSystemSpeech('Call connection failed. Server offline.');
    } finally {
      setIsProcessing(false);
    }
  };

  const handleSendSpeech = async (text: string) => {
    if (!text.trim() || !callActive) return;

    setIsProcessing(true);
    addLog('CALLER', text);
    setCallerSpeechInput('');

    try {
      const res = await simulateIVRStep({
        call_sid: callSid,
        action: 'SPEAK',
        user_speech_input: text,
        caller_phone: callerPhone,
      });

      setCurrentStep(res.step);
      setSystemSpeech(res.system_speech);
      setTwimlXml(res.twiml_xml || '');
      addLog('IVR', res.system_speech);
      speechService.speak(res.system_speech, 'en');

      if (res.ticket_id) {
        setTicketId(res.ticket_id);
      }
    } catch (caught) {
      const err = caught as Error;
      console.error(err);
    } finally {
      setIsProcessing(false);
    }
  };

  const handleConfirmCall = async () => {
    setIsProcessing(true);
    addLog('CALLER', 'Register it');

    try {
      const res = await simulateIVRStep({
        call_sid: callSid,
        action: 'CONFIRM',
        caller_phone: callerPhone,
      });

      setCurrentStep(res.step);
      setSystemSpeech(res.system_speech);
      setTwimlXml(res.twiml_xml || '');
      addLog('IVR', res.system_speech);
      speechService.speak(res.system_speech, 'en');

      if (res.ticket_id) {
        setTicketId(res.ticket_id);
      }
    } catch (caught) {
      const err = caught as Error;
      console.error(err);
    } finally {
      setIsProcessing(false);
    }
  };

  const handleHangup = () => {
    speechService.stopSpeaking();
    setCallActive(false);
    setCurrentStep('DISCONNECTED');
    addLog('IVR', 'Call disconnected.');
  };

  const formatSeconds = (sec: number) => {
    const m = Math.floor(sec / 60);
    const s = sec % 60;
    return `${m}:${s < 10 ? '0' : ''}${s}`;
  };

  return (
    <div className="grid grid-cols-1 lg:grid-cols-12 gap-6 max-w-5xl mx-auto">
      {/* Mobile Phone Mockup */}
      <div className="lg:col-span-5 flex justify-center">
        <div className="w-full max-w-[320px] bg-gray-900 rounded-[40px] p-4 border-4 border-gray-700 shadow-2xl space-y-4 text-white relative">
          {/* Top Notch / Speaker */}
          <div className="flex justify-center">
            <div className="w-20 h-4 bg-gray-800 rounded-full flex items-center justify-center">
              <div className="w-3 h-3 rounded-full bg-gray-700 mr-2" />
              <div className="w-8 h-1 bg-gray-600 rounded-full" />
            </div>
          </div>

          {/* Screen Content */}
          <div className="bg-gray-950 rounded-[28px] p-4 min-h-[460px] flex flex-col justify-between border border-gray-800">
            {/* Header Status */}
            <div className="text-center space-y-1">
              <span className="text-[10px] text-emerald-400 font-bold uppercase tracking-wider block">
                {callActive ? 'Call Connected' : 'Ready to Dial'}
              </span>
              <h3 className="font-bold text-lg tracking-wide">1800-GRAMSETU</h3>
              <p className="text-xs text-gray-400">Panchayat Grievance IVR</p>
              {callActive && (
                <div className="text-xs font-mono text-emerald-400 flex items-center justify-center gap-1">
                  <Clock className="w-3 h-3" />
                  <span>{formatSeconds(callDuration)}</span>
                </div>
              )}
            </div>

            {/* In-Call Audio Waves / Avatar */}
            <div className="py-6 flex flex-col items-center justify-center space-y-3">
              <div
                className={`w-20 h-20 rounded-full flex items-center justify-center transition-all ${
                  callActive
                    ? 'bg-emerald-600/20 text-emerald-400 ring-4 ring-emerald-500/30 animate-pulse'
                    : 'bg-gray-800 text-gray-500'
                }`}
              >
                <PhoneCall className="w-9 h-9" />
              </div>

              {callActive && (
                <div className="text-center space-y-1 max-w-[220px]">
                  <span className="text-[11px] font-semibold text-emerald-300 block">
                    {currentStep.replace('_', ' ')}
                  </span>
                  <p className="text-[11px] text-gray-300 line-clamp-3 italic">
                    &ldquo;{systemSpeech}&rdquo;
                  </p>
                </div>
              )}
            </div>

            {/* Keypad / Call Controls */}
            <div className="space-y-3 pt-2">
              {!callActive ? (
                <div className="space-y-3">
                  <div>
                    <label className="text-[10px] text-gray-400 block mb-1">Your Mobile Number:</label>
                    <input
                      type="text"
                      value={callerPhone}
                      onChange={(e) => setCallerPhone(e.target.value)}
                      className="w-full bg-gray-900 border border-gray-700 text-white rounded-xl px-3 py-1.5 text-xs font-mono text-center"
                    />
                  </div>
                  <button
                    type="button"
                    onClick={handleStartCall}
                    disabled={isProcessing}
                    className="w-full py-3 rounded-full bg-emerald-600 hover:bg-emerald-500 text-white font-bold text-sm shadow-lg flex items-center justify-center gap-2 transition-all active:scale-95"
                  >
                    <Phone className="w-4 h-4" />
                    <span>Dial 1800-GRAMSETU</span>
                  </button>
                </div>
              ) : (
                <div className="space-y-2">
                  {currentStep === 'CONFIRMATION' && (
                    <button
                      type="button"
                      onClick={handleConfirmCall}
                      disabled={isProcessing}
                      className="w-full py-2.5 rounded-full bg-amber-500 hover:bg-amber-400 text-gray-950 font-bold text-xs shadow-md transition-all flex items-center justify-center gap-1.5"
                    >
                      <CheckCircle className="w-4 h-4" />
                      <span>Press # to Confirm & Register</span>
                    </button>
                  )}
                  <button
                    type="button"
                    onClick={handleHangup}
                    className="w-full py-3 rounded-full bg-rose-600 hover:bg-rose-500 text-white font-bold text-xs shadow-lg flex items-center justify-center gap-2 transition-all"
                  >
                    <PhoneOff className="w-4 h-4" />
                    <span>End Call</span>
                  </button>
                </div>
              )}
            </div>
          </div>
        </div>
      </div>

      {/* Simulator Control & Inspection Console */}
      <div className="lg:col-span-7 space-y-5">
        {/* Call Flow Control Panel */}
        <div className="bg-white rounded-2xl border border-gray-200 p-5 shadow-xs space-y-4">
          <div className="flex items-center justify-between border-b pb-3">
            <div>
              <h3 className="font-bold text-base text-gray-900 font-serif">
                Telephone / IVR Simulation Channel
              </h3>
              <p className="text-xs text-gray-500">
                Calls create tickets through the exact same backend complaint APIs.
              </p>
            </div>
            <span
              className={`px-2.5 py-1 rounded-full text-xs font-bold ${
                callActive ? 'bg-emerald-100 text-emerald-800' : 'bg-gray-100 text-gray-600'
              }`}
            >
              {callActive ? 'ACTIVE CALL' : 'STANDBY'}
            </span>
          </div>

          {/* Quick Speech Responses for testing */}
          {callActive && (
            <div className="space-y-2">
              <span className="text-xs font-bold text-gray-700 block">
                Simulate Caller Spoken Input:
              </span>
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-2">
                {[
                  'Drainage is overflowing near Government School in Rampur',
                  'Drinking water tap leaking at Maruti Temple in Shivpur',
                  'Street light not working in Belur market area',
                  'Rampur village near bus stop',
                ].map((sample, i) => (
                  <button
                    key={i}
                    type="button"
                    onClick={() => handleSendSpeech(sample)}
                    disabled={isProcessing}
                    className="text-left p-2 rounded-lg bg-gray-50 border border-gray-200 hover:bg-emerald-50 hover:border-emerald-300 text-[11px] text-gray-800 transition-all font-medium"
                  >
                    &ldquo;{sample}&rdquo;
                  </button>
                ))}
              </div>

              {/* Custom input */}
              <div className="flex gap-2 pt-1">
                <input
                  type="text"
                  value={callerSpeechInput}
                  onChange={(e) => setCallerSpeechInput(e.target.value)}
                  onKeyDown={(e) => e.key === 'Enter' && handleSendSpeech(callerSpeechInput)}
                  placeholder="Type what caller speaks into phone..."
                  className="flex-1 px-3 py-2 border rounded-xl text-xs bg-gray-50 focus:outline-hidden focus:ring-2 focus:ring-emerald-600"
                />
                <button
                  type="button"
                  onClick={() => handleSendSpeech(callerSpeechInput)}
                  disabled={!callerSpeechInput.trim() || isProcessing}
                  className="px-4 py-2 bg-emerald-800 text-white rounded-xl text-xs font-semibold hover:bg-emerald-900"
                >
                  Speak
                </button>
              </div>
            </div>
          )}

          {/* Ticket Created Box */}
          {ticketId && (
            <div className="p-4 rounded-xl bg-emerald-50 border-2 border-emerald-500 text-emerald-950 space-y-1 text-center animate-fadeIn">
              <div className="flex items-center justify-center gap-1.5 font-bold text-sm text-emerald-900">
                <CheckCircle className="w-4 h-4 text-emerald-700" />
                <span>Ticket Created via IVR Call!</span>
              </div>
              <div className="text-2xl font-mono font-extrabold text-emerald-900">{ticketId}</div>
              <p className="text-xs text-gray-600">
                Mock SMS delivered to {callerPhone}: &ldquo;GramSetu: Complaint {ticketId} registered...&rdquo;
              </p>
            </div>
          )}
        </div>

        {/* Live Conversation Transcript */}
        <div className="bg-white rounded-2xl border border-gray-200 p-5 shadow-xs space-y-3">
          <div className="flex items-center gap-2 text-xs font-bold text-gray-700">
            <MessageSquare className="w-4 h-4 text-emerald-700" />
            <span>Interactive Call Audio & Transcript Log</span>
          </div>

          <div className="h-44 overflow-y-auto space-y-2 p-3 bg-gray-50 rounded-xl border border-gray-100 font-sans text-xs">
            {callLog.length === 0 ? (
              <p className="text-gray-400 italic text-center py-8">
                Press &quot;Dial 1800-GRAMSETU&quot; to initiate a simulated phone call.
              </p>
            ) : (
              callLog.map((log, idx) => (
                <div
                  key={idx}
                  className={`flex flex-col ${
                    log.sender === 'CALLER' ? 'items-end' : 'items-start'
                  }`}
                >
                  <div
                    className={`max-w-[85%] rounded-xl p-2.5 space-y-0.5 ${
                      log.sender === 'CALLER'
                        ? 'bg-emerald-800 text-white rounded-br-none'
                        : 'bg-white border border-gray-200 text-gray-900 rounded-bl-none shadow-2xs'
                    }`}
                  >
                    <span className="text-[10px] opacity-75 font-bold block">
                      {log.sender === 'CALLER' ? 'Caller' : 'GramSetu IVR'} • {log.time}
                    </span>
                    <p className="text-xs">{log.text}</p>
                  </div>
                </div>
              ))
            )}
          </div>
        </div>

        {/* Live TwiML / Exotel XML Response Viewer */}
        <div className="bg-gray-900 text-gray-200 rounded-2xl p-4 space-y-2 font-mono text-xs">
          <div className="flex items-center justify-between text-gray-400 border-b border-gray-800 pb-2">
            <div className="flex items-center gap-1.5">
              <Code2 className="w-4 h-4 text-amber-400" />
              <span className="font-bold text-[11px] text-gray-300">
                Generated Telephony Response (TwiML / IVR Protocol)
              </span>
            </div>
            <span className="text-[10px] text-gray-500">POST /telephony/inbound</span>
          </div>
          <pre className="overflow-x-auto text-amber-200 text-[11px] max-h-32 p-2">
            {twimlXml || '<!-- Telephony provider XML output will render here upon call dial -->'}
          </pre>
        </div>
      </div>
    </div>
  );
};
