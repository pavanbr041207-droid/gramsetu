'use client';

import React, { useState } from 'react';
import { Volume2, Square } from 'lucide-react';
import { speechService } from '../lib/speech';

interface AudioPlaybackButtonProps {
  text: string;
  language?: string;
  label?: string;
}

export const AudioPlaybackButton: React.FC<AudioPlaybackButtonProps> = ({
  text,
  language = 'en',
  label = 'Play Audio',
}) => {
  const [isPlaying, setIsPlaying] = useState(false);

  const handleToggle = () => {
    if (isPlaying) {
      speechService.stopSpeaking();
      setIsPlaying(false);
    } else {
      setIsPlaying(true);
      speechService.speak(text, language, () => {
        setIsPlaying(false);
      });
    }
  };

  return (
    <button
      type="button"
      onClick={handleToggle}
      className={`inline-flex items-center gap-2 px-3.5 py-1.5 rounded-lg text-xs font-semibold border transition-all ${
        isPlaying
          ? 'bg-amber-100 text-amber-900 border-amber-300 animate-pulse'
          : 'bg-emerald-50 text-emerald-900 border-emerald-300 hover:bg-emerald-100'
      }`}
      title="Speak text aloud"
    >
      {isPlaying ? (
        <>
          <Square className="w-3.5 h-3.5 text-amber-700 fill-amber-700" />
          <span>Stop Audio</span>
        </>
      ) : (
        <>
          <Volume2 className="w-4 h-4 text-emerald-700" />
          <span>{label}</span>
        </>
      )}
    </button>
  );
};
