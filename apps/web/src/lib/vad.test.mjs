// Run:  node --test --experimental-strip-types src/lib/vad.test.mjs   (from apps/web)
import test from 'node:test';
import assert from 'node:assert/strict';
import { VoiceActivityDetector } from './vad.ts';

let seed = 7;
const rnd = () => { seed = (seed * 16807) % 2147483647; return seed / 2147483647 - 0.5; };   // deterministic noise
const FRAME = 16;

/** segments: [durationMs, meanDb, jitterDb] -> run the detector, return it plus the time speech was last heard */
function run(segments, cfgSeed = 7) {
  seed = cfgSeed;
  const v = new VoiceActivityDetector();
  let t = 0, lastSpeaking = 0, speakingMs = 0;
  for (const [ms, db, jitter] of segments) {
    for (let e = 0; e < ms; e += FRAME) {
      const r = v.process(db + rnd() * 2 * jitter, t);
      if (r.speaking) { lastSpeaking = t; speakingMs += FRAME; }
      t += FRAME;
    }
  }
  return { v, end: t, lastSpeaking, speakingMs };
}

test('a quiet room is never speech', () => { assert.equal(run([[6000, -72, 2]]).v.heard, false); });
test('a noisy room (fan, traffic) is never speech and never "stuck" speaking', () => {
  const r = run([[6000, -40, 3]]);
  assert.equal(r.v.heard, false); assert.equal(r.speakingMs, 0);
});
test('a gradually rising hum is not speech', () => {
  const segs = []; for (let i = 0; i < 50; i += 1) segs.push([100, -70 + i * 0.4, 1]);
  assert.equal(run(segs).v.heard, false);
});
test('a click or tap (40 ms) is not speech', () => {
  assert.equal(run([[1500, -62, 2], [40, -20, 1], [3000, -62, 2]]).v.heard, false);
});
test('normal speech after a quiet start is heard, and ends after the pause', () => {
  const r = run([[1000, -62, 2], [2000, -28, 7], [4000, -62, 2]]);
  assert.equal(r.v.heard, true);
  assert.ok(r.v.voicedMs > 1500 && r.v.voicedMs < 2400, `voicedMs=${r.v.voicedMs}`);
  assert.equal(r.v.speaking, false);
  assert.ok(r.end - r.lastSpeaking > 3000, 'silence after speech is measured from the last voiced moment');
});
test('a quiet speaker in a very quiet room is heard', () => { assert.equal(run([[800, -75, 2], [1500, -48, 4], [1000, -75, 2]]).v.heard, true); });
test('speech over room noise is heard', () => {
  const r = run([[1000, -45, 3], [2000, -25, 5], [2000, -45, 3]]);
  assert.equal(r.v.heard, true); assert.equal(r.v.speaking, false);
});
test('short gaps between words do not end the speech', () => {
  const segs = [[800, -62, 2]]; for (let i = 0; i < 4; i += 1) segs.push([400, -28, 4], [200, -62, 2]);
  const r = run(segs);
  assert.ok(r.v.voicedMs > 1800, `voicedMs=${r.v.voicedMs}`);
});
test('speech that starts immediately is still detected', () => { assert.equal(run([[2500, -30, 6], [2000, -66, 2]]).v.heard, true); });
