/** Voice-activity detection for the recorder.
 *  Works on loudness (RMS in dBFS) of the speech band, compared with a noise floor learned from the room, so a fan,
 *  traffic or a quiet hum is not mistaken for speech and real speech is still heard in a quiet room.
 *  Pure logic (no browser APIs) so it can be tested with synthetic signals: see vad.test.mjs. */
export interface VadConfig {
  calibrationMs: number;   // listen to the room before judging
  marginDb: number;        // speech must be this much louder than the room noise
  minThresholdDb: number;  // nothing quieter than this is ever speech
  onsetMs: number;         // a sound must last this long to count (ignores clicks and taps)
  hangoverMs: number;      // keep "speaking" through short gaps between words
}

export const DEFAULT_VAD: VadConfig = { calibrationMs: 500, marginDb: 10, minThresholdDb: -58, onsetMs: 120, hangoverMs: 300 };

export function rmsDb(samples: ArrayLike<number>): number {
  let sum = 0;
  for (let i = 0; i < samples.length; i += 1) sum += samples[i] * samples[i];
  const rms = Math.sqrt(sum / Math.max(1, samples.length));
  return 20 * Math.log10(rms + 1e-9);
}

export class VoiceActivityDetector {
  floorDb = -70;
  speaking = false;
  heard = false;
  voicedMs = 0;
  lastVoiceAt = 0;
  private startedAt = -1;
  private lastAt = -1;
  private calib: number[] = [];
  private aboveMs = 0;
  private belowMs = 0;

  private cfg: VadConfig;

  constructor(cfg: VadConfig = DEFAULT_VAD) { this.cfg = cfg; }

  get thresholdDb(): number { return Math.max(this.floorDb + this.cfg.marginDb, this.cfg.minThresholdDb); }

  /** Feed one loudness reading (dBFS) taken at time `now` (ms). */
  process(db: number, now: number): { speaking: boolean; heard: boolean } {
    if (this.startedAt < 0) { this.startedAt = now; this.lastAt = now; this.lastVoiceAt = now; }
    const dt = Math.max(0, now - this.lastAt);
    this.lastAt = now;

    if (now - this.startedAt < this.cfg.calibrationMs) {
      this.calib.push(db);
      const sorted = [...this.calib].sort((a, b) => a - b);
      const quiet = sorted.slice(0, Math.max(1, Math.ceil(sorted.length * 0.4)));       // the quietest 40%: robust if speech starts at once
      this.floorDb = Math.min(-45, quiet.reduce((s, v) => s + v, 0) / quiet.length);        // a room cannot be louder than speech itself
      return { speaking: false, heard: false };
    }

    if (db > this.thresholdDb) {
      this.aboveMs += dt;
      this.belowMs = 0;
      if (!this.speaking && this.aboveMs >= this.cfg.onsetMs) { this.speaking = true; this.heard = true; }
    } else {
      this.belowMs += dt;
      this.aboveMs = 0;
      if (this.speaking && this.belowMs >= this.cfg.hangoverMs) this.speaking = false;
      this.floorDb = Math.min(-38, this.floorDb * 0.98 + db * 0.02);                    // follow slow changes in room noise
    }
    if (this.speaking) { this.voicedMs += dt; this.lastVoiceAt = now; }
    return { speaking: this.speaking, heard: this.heard };
  }
}
