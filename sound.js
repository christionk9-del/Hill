// Car and street sounds, all synthesised. Engines are built cylinder by cylinder: every firing is a small
// pressure pulse sent through an exhaust pipe model, recorded at four engine speeds and blended while driving.
(function () {
// fire: when each cylinder fires within one cycle, amp: its strength, pipe: exhaust length as a pitch,
// tone: body resonances in Hz, red: redline rpm, turbo: 0 to 1
const even = n => Array.from({ length: n }, (_, i) => i / n), ENGINES = {
  stiletto: { fire: even(10), amp: [1, .68, .94, .72, .98, .66, .9, .74, 1, .7], pipe: 96, tone: [260, 760, 1900], red: 8800, turbo: 0 },
  ronin: { fire: even(6), amp: [1, .8, .94, .78, .97, .84], pipe: 118, tone: [230, 640, 1550], red: 8400, turbo: 0 },
  brawler: { fire: even(8), amp: [1, .5, .95, .9, .45, 1, .55, .5], pipe: 74, tone: [140, 420, 1150], red: 7000, turbo: 0 },
  kitsune: { fire: even(4), amp: [1, .72, .95, .7], pipe: 88, tone: [310, 900, 2300], red: 8800, turbo: 1 },
  oni: { fire: even(6), amp: [1, .92, .96, .9, .98, .93], pipe: 82, tone: [190, 560, 1450], red: 8000, turbo: .8 },
  street: { fire: even(4), amp: [1, .85, .95, .8], pipe: 70, tone: [120, 330, 800], red: 6000, turbo: 0 }
}, BANDS = [1400, 2800, 4800, 7600];
window.CarSound = function (ctx, out) {
  const SR = 44100, clamp = (v, a, b) => Math.max(a, Math.min(b, v)), cache = {}, rnd = (a, b) => a + Math.random() * (b - a);
  const node = (g, to) => { const n = ctx.createGain(); n.gain.value = g; n.connect(to); return n; };
  const filt = (type, f, q, to) => { const n = ctx.createBiquadFilter(); n.type = type; n.frequency.value = f; n.Q.value = q; n.connect(to); return n; };
  const buf = data => { const b = ctx.createBuffer(1, data.length, SR); b.getChannelData(0).set(data); return b; };
  const loop = (b, to, rate = 1) => { const s = ctx.createBufferSource(); s.buffer = b; s.loop = true; s.playbackRate.value = rate; s.connect(to); s.start(0, Math.random() * b.duration); return s; };
  const level = (d, rms) => { let e = 0; for (const v of d) e += v * v; const k = rms / Math.sqrt(e / d.length); for (let i = 0; i < d.length; i++) d[i] = Math.tanh(d[i] * k * 1.25) * .9; return d; };
  // Two-pole resonator run round the loop twice, so the end meets the start
  const ring = (d, f, q) => { const w = 2 * Math.PI * f / SR, r = Math.exp(-w / (2 * q)), a = 2 * r * Math.cos(w), b = -r * r, g = 1 - r, o = new Float32Array(d.length); let y1 = 0, y2 = 0; for (let p = 0; p < 2; p++) for (let i = 0; i < d.length; i++) { const y = g * d[i] + a * y1 + b * y2; y2 = y1; y1 = y; o[i] = y; } return o; };
  function bake(S, rpm) {
    const cyc = 120 / rpm, n = Math.max(6, Math.round(1.1 / cyc)), len = Math.round(n * cyc * SR), x = new Float32Array(len), w = Math.min(.0021, cyc / S.fire.length * .42) * SR;
    for (let c = 0; c < n; c++) S.fire.forEach((f, k) => { const at = (c + f + (Math.random() - .5) * .006) * cyc * SR, amp = S.amp[k] * rnd(.86, 1.12); for (let i = 0; i < w * 5; i++) { const t = i / w, e = t * Math.exp(1 - t) * (1 - t * .42), j = ((Math.round(at) + i) % len + len) % len; x[j] += amp * (e + (Math.random() - .5) * .5 * Math.exp(-t * .9)); } });
    // exhaust pipe: a damped echo
    const D = Math.round(SR / S.pipe / 2), y = new Float32Array(len); let lp = 0; for (let p = 0; p < 2; p++) for (let i = 0; i < len; i++) { lp += (y[(i - D + len) % len] - lp) * .38; y[i] = x[i] - lp * .55; }
    const [a, b, c] = S.tone.map((f, i) => ring(y, f, [1.6, 2.2, 2.4][i])), m = new Float32Array(len); let mean = 0;
    for (let i = 0; i < len; i++) { m[i] = y[i] * .32 + a[i] * 2.1 + b[i] * 2.4 + c[i] * 2; mean += m[i] / len; } for (let i = 0; i < len; i++) m[i] -= mean;
    return buf(level(m, .3));
  }
  const engine = id => cache[id] = cache[id] || BANDS.map(b => bake(ENGINES[id] || ENGINES.stiletto, b));
  const noise = (() => { const d = new Float32Array(SR * 2.5); for (let i = 0; i < d.length; i++) d[i] = Math.random() * 2 - 1; return buf(d); })();
  // Rubber squeal: a few close howling notes that wander and break up
  const squeal = (() => { const L = SR * 3, d = new Float32Array(L), ph = [0, 0, 0, 0], f0 = [820, 1013, 1240, 1660], am = [1, .8, .55, .3]; let w = 0, g = 1; for (let i = 0; i < L; i++) { if (i % 220 === 0) { w += (Math.random() - .5) * .05 - w * .06; g += (rnd(.45, 1.1) - g) * .3; } let v = 0; for (let k = 0; k < 4; k++) { ph[k] += f0[k] * (1 + w * (1 + k * .3)) / SR; const s = ph[k] % 1; v += am[k] * ((s < .3 ? s / .3 : 1 - (s - .3) / .7) * 2 - 1); } d[i] = v * g + (Math.random() - .5) * 1.1; } const F = 2000; for (let i = 0; i < F; i++) { const k = i / F; d[i] = d[i] * k + d[L - F + i] * (1 - k); } return buf(level(d.slice(0, L - F), .3)); })();

  /* Player's engine */
  const eng = node(0, out), body = filt('lowpass', 1200, .6, eng), punch = filt('peaking', 170, .8, body), shape = ctx.createWaveShaper(); punch.gain.value = 4; shape.curve = Float32Array.from({ length: 513 }, (_, i) => Math.tanh((i / 256 - 1) * 1.9)); shape.connect(punch);
  let mine = [], spec = ENGINES.stiletto, spool = 0; const whine = node(0, out), whistle = ctx.createOscillator(); whistle.type = 'sine'; whistle.connect(whine); whistle.start(); loop(noise, filt('bandpass', 5200, 3, node(.35, whine)));
  /* Tyres, road and wind */
  const sqG = node(0, out), sq = loop(squeal, filt('highpass', 500, .5, sqG)), hissG = node(0, out), hissF = filt('bandpass', 2600, .6, hissG); loop(noise, hissF);
  const roadG = node(0, out), roadF = filt('lowpass', 320, .5, roadG); loop(noise, roadF, .8); const windG = node(0, out), windF = filt('bandpass', 800, .5, windG); loop(noise, windF); const rumG = node(0, out); loop(noise, filt('lowpass', 85, .7, rumG), .7);
  /* City hum and passing cars */
  const cityG = node(0, out); loop(noise, filt('lowpass', 260, .4, cityG), .5); const far = engine('street'); loop(far[0], filt('lowpass', 300, .5, node(.35, cityG)), .8); loop(far[1], filt('lowpass', 420, .5, node(.18, cityG)), .63);
  const echo = ctx.createDelay(1), eg = node(.42, echo), wet = node(.5, out); echo.delayTime.value = .21; echo.connect(eg); echo.connect(wet);
  const voices = Array.from({ length: 4 }, () => { const pan = ctx.createStereoPanner ? ctx.createStereoPanner() : node(1, out); if (pan.pan) pan.connect(out); const g = node(0, pan), a = node(1, g), b = node(1, g); return { g, pan, motor: loop(far[1], filt('lowpass', 1500, .5, a)), race: loop(engine('ronin')[2], filt('lowpass', 3200, .5, b)), a, b, tyre: loop(noise, filt('bandpass', 950, .6, node(.5, g))), key: null }; });
  const set = (p, v, t, k) => p.setTargetAtTime(v, t, k);
  const burst = (t, v, f, len, type = 'lowpass', q = .8, to = out) => { const s = ctx.createBufferSource(), g = ctx.createGain(), b = filt(type, f, q, g); s.buffer = noise; g.gain.setValueAtTime(.0001, t); g.gain.linearRampToValueAtTime(v, t + .002); g.gain.exponentialRampToValueAtTime(.0005, t + len); s.connect(b); g.connect(to); s.start(t, Math.random() * 2); s.stop(t + len + .02); };
  const X = { cut: 0 };
  X.car = id => { spec = ENGINES[id] || ENGINES.stiletto; mine.forEach(m => m.s.stop()); mine = engine(id).map(b => { const g = node(0, shape); return { g, s: loop(b, g) }; }); };
  // Exhaust cracks when the throttle shuts
  X.pops = (t, n, v = 1) => { for (let i = 0; i < n; i++) { const at = t + .03 + i * rnd(.045, .1), k = v * rnd(.45, 1); burst(at, .85 * k, 420, .09); burst(at, .5 * k, 1500, .035, 'bandpass', 1.2); burst(at, .22 * k, 700, .2, 'bandpass', .8, echo); } };
  X.shift = (t, up) => { if (up) { X.cut = t + .13; burst(t, .28, 1900, .03, 'bandpass', 2); X.pops(t + .05, 1, .8); if (spec.turbo) { burst(t + .03, .3 * spec.turbo, 4200, .32, 'bandpass', 1.1); for (let i = 0; i < 4; i++) burst(t + .1 + i * .055, .16 * spec.turbo * (1 - i * .2), 2600, .05, 'bandpass', 2); } } else { burst(t, .32, 1300, .035, 'bandpass', 2); X.pops(t + .1, 2 + Math.floor(Math.random() * 3)); } };
  X.chirp = (t, v = 1) => { const s = ctx.createBufferSource(), g = ctx.createGain(); s.buffer = squeal; s.playbackRate.setValueAtTime(1.15, t); s.playbackRate.linearRampToValueAtTime(.8, t + .4); g.gain.setValueAtTime(.0001, t); g.gain.linearRampToValueAtTime(.55 * v, t + .02); g.gain.exponentialRampToValueAtTime(.001, t + .45); s.connect(g).connect(out); s.start(t, Math.random() * 2); s.stop(t + .5); };
  // Two-note car horn that drops in pitch as it goes by
  X.horn = (t, v, side = 0, distant) => { const len = distant ? rnd(.15, .5) : rnd(.45, .8), g = ctx.createGain(), k = rnd(.86, 1.12); let to = distant ? echo : out; if (ctx.createStereoPanner) { const p = ctx.createStereoPanner(); p.pan.value = clamp(side, -1, 1); p.connect(to); to = p; } g.gain.setValueAtTime(.0001, t); g.gain.linearRampToValueAtTime(v, t + .02); g.gain.setValueAtTime(v, t + len); g.gain.exponentialRampToValueAtTime(.0005, t + len + .07); g.connect(to); const f = filt('bandpass', distant ? 700 : 1300, .7, g); for (const hz of [415, 523]) { const o = ctx.createOscillator(); o.type = 'sawtooth'; o.frequency.setValueAtTime(hz * k * (distant ? 1 : 1.07), t); if (!distant) o.frequency.linearRampToValueAtTime(hz * k * .9, t + len); o.connect(f); o.start(t); o.stop(t + len + .1); } };
  let nextHorn = 3;
  // o: on, rpm 0..1, load 0..1, v m/s, slide 0..1, wet, rough, air, boost, scrape, city 0..1, cars [{ key, ds, dd, close, rival }]
  X.update = (t, o) => {
    const on = o.on ? 1 : 0, cut = t < X.cut ? .12 : 1, load = o.load * cut, r = 950 + o.rpm * (spec.red - 950); let i = 0; while (i < 2 && r > BANDS[i + 1]) i++; const m = clamp(Math.log(r / BANDS[i]) / Math.log(BANDS[i + 1] / BANDS[i]), 0, 1);
    mine.forEach((q, k) => { set(q.g.gain, k === i ? Math.cos(m * Math.PI / 2) : k === i + 1 ? Math.sin(m * Math.PI / 2) : 0, t, .025); set(q.s.playbackRate, r / BANDS[k], t, .022); });
    set(eng.gain, on * (.2 + .24 * load + .2 * o.rpm) * (o.boost ? 1.15 : 1), t, .03); set(body.frequency, 700 + o.rpm * 1700 + load * 4200 + (o.boost ? 1500 : 0), t, .035);
    spool += (o.rpm * load - spool) * .035; set(whine.gain, on * spec.turbo * spool * .035, t, .06); set(whistle.frequency, 2600 + spool * 5200, t, .06);
    const g = o.air ? 0 : on, sl = clamp((o.slide - .12) * 1.3, 0, 1); set(sqG.gain, g * sl * (1 - .72 * o.wet) * .5, t, .045); set(sq.playbackRate, .8 + .3 * sl + clamp(o.v / 400, 0, .15), t, .06); set(hissG.gain, g * (o.wet * (.02 + o.v * .0011) + sl * o.wet * .3 + sl * .05), t, .06); set(hissF.frequency, 1800 + o.v * 18 + sl * 900, t, .08);
    set(roadG.gain, g * clamp(o.v / 70, 0, 1) * .34, t, .06); set(roadF.frequency, 160 + o.v * 6, t, .1); set(windG.gain, on * o.v * o.v * .000028 + (o.boost ? .07 : 0) * on + (o.scrape ? .16 : 0) * on, t, .08); set(windF.frequency, o.scrape ? 2400 : 500 + o.v * 9, t, .06); set(rumG.gain, g * o.rough * 1.3, t, .05);
    set(cityG.gain, on * o.city * .3, t, .4); if (on && o.city > .3 && t > nextHorn) { nextHorn = t + rnd(3.5, 9); X.horn(t, .07 * o.city, rnd(-1, 1), true); }
    // Passing cars: each keeps its own voice until it is far away, with a pitch drop as it goes by
    const near = o.cars.map(c => Object.assign(c, { dist: Math.hypot(c.ds, c.dd) })).filter(c => c.dist < 85).sort((a, b) => a.dist - b.dist); voices.forEach(v => { v.car = near.find(c => c.key === v.key); if (!v.car) v.key = null; });
    for (const c of near) if (!voices.some(v => v.key === c.key)) { const v = voices.find(v => !v.key); if (!v) break; v.key = c.key; v.car = c; }
    for (const v of voices) { const c = v.car; if (!c) { set(v.g.gain, 0, t, .08); continue; } const dop = clamp(1 / (1 - clamp(c.close, -90, 90) / 343), .75, 1.35); set(v.g.gain, on * (c.rival ? .34 : .75) / (1 + Math.pow(c.dist / 9, 2)), t, .035); if (v.pan.pan) set(v.pan.pan, clamp(c.dd / Math.max(4, c.dist) * 1.1, -1, 1), t, .04); set(v.a.gain, c.rival ? 0 : 1, t, .02); set(v.b.gain, c.rival ? 1 : 0, t, .02); set(v.motor.playbackRate, dop * .95, t, .03); set(v.race.playbackRate, dop * (1 + (c.v || 50) / 160), t, .03); set(v.tyre.playbackRate, dop, t, .03); }
  };
  X.car('stiletto'); return X;
};
})();
