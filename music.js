// Original hip-hop beats, played live by a small step sequencer. No recordings or samples.
(function () {
const hz = m => 440 * Math.pow(2, (m - 69) / 12);
// Drum rows are one bar of sixteenths (x = hit, o = soft or open). chords: one per bar, as notes above the root.
const SONGS = [
  { name: 'Touge Tape', bpm: 130, swing: 0, root: 41, half: 1, chords: [[0, 7, 12], [0, 7, 12], [-4, 3, 8], [-2, 5, 10]], kick: 'x..x..x...x..x..', kick2: 'x..x..x.x.x..x..', snare: '........x.......', hat: 'xoxoxoxoxoxoxxxx', bass: '0..0..0...0..3..', keys: 'pad', lead: 'cowbell', tune: [[0, 24], [3, 24], [6, 27], [8, 24], [11, 22], [14, 19], [16, 24], [19, 24], [22, 27], [24, 31], [27, 29], [30, 27], [32, 20], [35, 20], [38, 24], [40, 20], [43, 27], [46, 24], [48, 22], [51, 22], [54, 26], [56, 29], [59, 26], [62, 22]] },
  { name: 'Shibuya Rain', bpm: 86, swing: .17, root: 45, chords: [[0, 7, 10, 15, 19], [-4, 3, 8, 12, 15], [-7, 5, 8, 12, 17], [-2, 5, 10, 14, 17]], kick: 'x......x..x.....', kick2: 'x..x...x..x...x.', snare: '....x.......x..o', hat: 'x.o.x.o.x.o.x.oo', bass: '0......0..0..7..', keys: 'rhodes', lead: 'koto', tune: [[0, 12], [3, 15], [6, 17], [8, 19], [14, 17], [16, 15], [22, 12], [24, 10], [32, 12], [35, 15], [38, 19], [40, 22], [46, 19], [48, 17], [54, 15], [56, 12]] },
  { name: 'Boulevard Bounce', bpm: 93, swing: .12, root: 43, chords: [[0, 7, 10, 14, 15], [0, 7, 10, 14, 15], [-4, 3, 7, 10, 15], [-5, 2, 7, 11, 14]], kick: 'x.....x..x......', kick2: 'x..x..x..x....x.', snare: '....x.......x...', hat: 'x.x.x.x.x.x.x.xo', bass: '0.....0..0..3.5.', keys: 'stab', lead: 'whistle', tune: [[0, 19], [6, 22], [8, 24], [12, 22], [16, 19], [28, 15], [32, 19], [38, 22], [40, 26], [44, 24], [48, 23], [56, 19]] },
  { name: 'Low Tide', bpm: 78, swing: .2, root: 48, chords: [[0, 4, 7, 11, 14], [-3, 4, 7, 12, 16], [-7, 0, 5, 9, 16], [-5, 2, 5, 11, 16]], kick: 'x......xx.......', kick2: 'x.x....xx.....x.', snare: '....x.......x...', hat: 'x.x.x.xox.x.x.x.', bass: '0......00....7..', keys: 'rhodes', lead: 'bell', tune: [[4, 23], [6, 19], [10, 16], [20, 24], [23, 19], [26, 16], [36, 21], [38, 24], [42, 28], [52, 26], [55, 23], [58, 19]] },
  { name: 'Midnight Tax', bpm: 142, swing: 0, root: 38, half: 1, chords: [[0, 7, 12, 15], [0, 7, 12, 15], [1, 8, 13, 17], [0, 7, 12, 15]], kick: 'x.....x...x.....', kick2: 'x.....x...x..x..', snare: '........x.......', hat: 'x.x.x.xxx.x.xxxx', bass: '0.....0...0.....', keys: 'pad', lead: 'bell', tune: [[0, 36], [4, 39], [6, 36], [12, 31], [16, 36], [20, 39], [22, 43], [28, 41], [32, 37], [36, 41], [38, 37], [44, 32], [48, 36], [52, 34], [56, 31]] }
];
window.Beats = function (ctx, out) {
  const bus = ctx.createGain(), comp = ctx.createDynamicsCompressor(), duck = ctx.createGain(), room = ctx.createDelay(1), fb = ctx.createGain(), wet = ctx.createGain();
  comp.threshold.value = -16; comp.ratio.value = 4; bus.gain.value = 0; duck.connect(comp); comp.connect(bus); const lift = ctx.createBiquadFilter(), limit = ctx.createDynamicsCompressor(); lift.type = 'peaking'; lift.frequency.value = 1100; lift.Q.value = .5; lift.gain.value = 6; limit.threshold.value = -7; limit.ratio.value = 20; limit.knee.value = 3; limit.attack.value = .002; limit.release.value = .12; bus.connect(lift).connect(limit).connect(out); // lifts the mids so phone speakers carry the tune
  room.delayTime.value = .29; fb.gain.value = .34; wet.gain.value = .22; room.connect(fb).connect(room); room.connect(wet).connect(duck);
  const N = ctx.createBuffer(1, ctx.sampleRate * 2, ctx.sampleRate), nd = N.getChannelData(0); for (let i = 0; i < nd.length; i++) nd[i] = Math.random() * 2 - 1;
  const crackle = ctx.createBuffer(1, ctx.sampleRate * 3, ctx.sampleRate), cd = crackle.getChannelData(0); for (let i = 0; i < cd.length; i++) cd[i] = (Math.random() - .5) * .012 + (Math.random() < .00016 ? (Math.random() - .5) * .8 : 0);
  const vin = ctx.createBufferSource(), vg = ctx.createGain(); vin.buffer = crackle; vin.loop = true; vg.gain.value = .3; vin.connect(vg).connect(comp); vin.start();
  const env = (t, a, v, d, to = duck) => { const g = ctx.createGain(); g.gain.setValueAtTime(.0001, t); g.gain.linearRampToValueAtTime(v, t + a); g.gain.exponentialRampToValueAtTime(.0004, t + a + d); g.connect(to); return g; };
  const osc = (type, f, t, len, to, det = 0) => { const o = ctx.createOscillator(); o.type = type; o.frequency.setValueAtTime(f, t); o.detune.value = det; o.connect(to); o.start(t); o.stop(t + len + .05); return o; };
  const filt = (type, f, q, to) => { const b = ctx.createBiquadFilter(); b.type = type; b.frequency.value = f; b.Q.value = q; b.connect(to); return b; };
  const hiss = (t, len, v, type, f, q) => { const s = ctx.createBufferSource(), g = env(t, .001, v, len); s.buffer = N; s.connect(filt(type, f, q, g)); s.start(t, Math.random()); s.stop(t + len + .05); };
  const play = {
    kick(t) { const g = env(t, .002, .95, .3), o = osc('sine', 150, t, .32, g); o.frequency.exponentialRampToValueAtTime(47, t + .09); hiss(t, .012, .25, 'lowpass', 2500, .5); },
    snare(t, v) { hiss(t, .17, .5 * v, 'bandpass', 1900, .6); hiss(t + .011, .13, .25 * v, 'highpass', 4500, .5); osc('triangle', 195, t, .1, env(t, .001, .35 * v, .09)).frequency.exponentialRampToValueAtTime(130, t + .08); },
    hat(t, v, open) { hiss(t, open ? .16 : .035, .17 * v, 'highpass', 8200, .7); },
    bass(t, m, len, long) { const g = env(t, .006, .55, len), lp = filt('lowpass', long ? 420 : 320, .8, g); const o = osc('triangle', hz(m), t, len, lp); osc('sine', hz(m), t, len, lp); if (long) o.frequency.setTargetAtTime(hz(m) * .985, t + len * .5, .2); },
    rhodes(t, n, len) { n.forEach((m, i) => { const at = t + i * .012, g = env(at, .008, .1, len); osc('sine', hz(m), at, len, g); osc('sine', hz(m) * 2.002, at, len * .5, env(at, .004, .025, len * .4)); osc('triangle', hz(m), at, len, filt('lowpass', 900, .5, g), 6); }); },
    stab(t, n) { n.forEach(m => { const f = filt('lowpass', 1500, 1.5, env(t, .004, .075, .34)); f.frequency.exponentialRampToValueAtTime(420, t + .3); osc('sawtooth', hz(m), t, .36, f, -6); osc('square', hz(m), t, .36, f, 5); }); },
    pad(t, n, len) { n.forEach((m, i) => { const g = env(t, .35, .06, len), f = filt('lowpass', 760, .7, g); osc('sawtooth', hz(m), t, len + .3, f, -9); osc('sawtooth', hz(m), t, len + .3, f, 8); }); },
    koto(t, m) { const g = env(t, .002, .2, .75), f = filt('lowpass', 3600, 2, g); f.frequency.exponentialRampToValueAtTime(700, t + .3); osc('triangle', hz(m) * 1.012, t, .8, f).frequency.exponentialRampToValueAtTime(hz(m), t + .05); osc('sawtooth', hz(m), t, .3, filt('bandpass', 2400, 1, env(t, .001, .07, .2))); g.connect(room); },
    bell(t, m) { const g = env(t, .003, .12, .9); osc('sine', hz(m), t, .95, g); osc('sine', hz(m) * 3.01, t, .4, env(t, .002, .03, .35)); g.connect(room); },
    cowbell(t, m) { const g = env(t, .001, .13, .2), f = filt('bandpass', hz(m) * 2.4, 1.2, g); osc('square', hz(m), t, .22, f); osc('square', hz(m) * 1.49, t, .22, f); g.connect(room); },
    whistle(t, m, len) { const g = env(t, .05, .075, len), o = osc('sine', hz(m) * .97, t, len, g); o.frequency.exponentialRampToValueAtTime(hz(m), t + .07); osc('sawtooth', hz(m), t, len, filt('lowpass', 1300, 1, env(t, .05, .022, len))); g.connect(room); }
  };
  const B = { songs: SONGS, i: 0, on: false, vol: .9, onsong: null }; let step = 0, at = 0, timer = 0;
  const BARS = 40; // then the next song
  function tick(S, n, t) {
    const d = 60 / S.bpm / 4, s = n % 16, bar = n / 16 | 0, sec = bar % 16, drums = bar >= 2 && !(sec === 15 && s >= 8) || bar >= BARS - 1 && false, full = bar >= 4, ch = S.chords[bar % 4], root = S.root, tt = t + (s % 2 ? d * S.swing * 2 : 0) + (Math.random() - .5) * .006;
    if (drums) {
      const k = (bar % 2 ? S.kick2 : S.kick)[s]; if (k === 'x') { play.kick(tt); duck.gain.cancelScheduledValues(tt); duck.gain.setValueAtTime(.72, tt); duck.gain.linearRampToValueAtTime(1, tt + .16); }
      const q = S.snare[s]; if (q !== '.') play.snare(tt + .006, q === 'x' ? 1 : .3); const h = S.hat[s]; if (h !== '.') play.hat(tt, h === 'x' ? .9 : .5, s === 14 && bar % 4 === 3);
      if (S.half && bar % 4 === 3 && s > 11) play.hat(tt + d / 2, .6);
    }
    if (full || bar === 3) { const b = S.bass[s]; if (b !== '.') { let m = root + ch[0] + +b - 12; while (m < 29) m += 12; play.bass(tt, m, d * (S.half ? 6 : 3.4), S.half); } }
    if (S.keys === 'pad') { if (!s) play.pad(tt, ch.map(c => root + 12 + c), d * 15); } else if (S.keys === 'stab') { if ([0, 6, 11].includes(s)) play.stab(tt, ch.slice(1).map(c => root + 12 + c)); } else if (s === 0 || s === 7 && bar % 2) play.rhodes(tt, ch.map(c => root + 12 + c), s ? d * 8 : d * 11);
    if (bar % 16 >= 4 && bar % 16 < 12 || bar < 2) { const p = n % 64, e = S.tune.findIndex(q => q[0] === p); if (e >= 0) { const nx = S.tune[e + 1] ? S.tune[e + 1][0] : 64; play[S.lead](tt, root + S.tune[e][1] + (S.lead === 'koto' || S.lead === 'whistle' ? 12 : S.lead === 'bell' && root > 45 ? 12 : S.lead === 'cowbell' ? 0 : 0), d * Math.min(6, nx - p)); } }
  }
  // Schedules everything that falls before `until`
  B.fill = until => { while (at < until) { const S = SONGS[B.i]; tick(S, step, at); at += 60 / S.bpm / 4; if (++step >= BARS * 16) { step = 0; at += .7; B.i = (B.i + 1) % SONGS.length; if (B.onsong) B.onsong(SONGS[B.i].name); } } };
  B.level = () => bus.gain.setTargetAtTime(B.on ? B.vol : 0, ctx.currentTime, .12);
  B.play = i => { if (i !== undefined) { B.i = (i + SONGS.length) % SONGS.length; step = 0; } B.on = true; at = ctx.currentTime + .12; B.level(); clearInterval(timer); timer = setInterval(() => { if (ctx.state === 'running') { if (at < ctx.currentTime - .5) at = ctx.currentTime + .05; B.fill(ctx.currentTime + .45); } }, 90); if (B.onsong) B.onsong(SONGS[B.i].name); };
  B.stop = () => { B.on = false; clearInterval(timer); B.level(); };
  B.start = t => { at = t; B.on = true; bus.gain.value = B.vol; };
  return B;
};
window.Beats.SONGS = SONGS;
})();
