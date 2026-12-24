// Race rules: tracks, driving, rivals and traffic. No rendering, so it also runs in Node for tests.
(function (root) {
  const DS = 3, G = 16, STEP = 1 / 120, HW = 8; // sample spacing, gravity, tick, half road width (metres)
  const clamp = (v, a, b) => Math.max(a, Math.min(b, v)), mix = (a, b, t) => a + (b - a) * t;
  function rng(seed) { return () => { seed = seed + 0x6D2B79F5 | 0; let t = Math.imul(seed ^ seed >>> 15, 1 | seed); t = t + Math.imul(t ^ t >>> 7, 61 | t) ^ t; return ((t ^ t >>> 14) >>> 0) / 4294967296; }; }

  // Road pieces: [length, turn in radians (+ left), climb]. 'J' = straight with a broken bridge to jump.
  const TRACKS = [
    { id: 'neon', name: 'Neon Shore', y: 3, road: [[320, 0, 0], [260, .8, 0], [200, 0, 0], [240, -.9, 0], ['J'], [220, -.7, 0], [260, 0, 0], [280, 1, 0], [240, -.8, 0], [360, 0, 0]] },
    { id: 'coast', name: 'Storm Coast', y: 16, road: [[240, 0, 0], [240, .8, 5], [220, -.85, 6], [200, .7, -7], [160, 0, 4], ['J'], [260, .9, 6], [240, -1, 5], [220, .8, -9], [240, -.8, -4], [340, 0, 0]] },
    { id: 'frost', name: 'Frost Pass', y: 60, road: [[260, 0, -6], [220, -.8, -9], [240, 1, -10], [180, -.7, 4], ['J'], [240, -.9, -8], [260, 1.05, -9], [200, 0, 5], [240, -.95, -7], [340, 0, -4]] }
  ];
  const CARS = [
    { id: 'stiletto', name: 'Stiletto', acc: 15.5, top: 64, grip: 1.05, nitro: 1 },
    { id: 'ronin', name: 'Ronin', acc: 17, top: 61, grip: 1.18, nitro: .9 },
    { id: 'brawler', name: 'Brawler', acc: 14.5, top: 66, grip: .95, nitro: 1.15 }
  ];

  function build(def) {
    const x = [0], y = [def.y], z = [0], h = [0], k = [0], gaps = [], ramps = [];
    let H = 0, s = 0;
    for (const piece of def.road) {
      const jump = piece[0] === 'J', [len, turn, climb] = jump ? [300, 0, 0] : piece, n = Math.round(len / DS), y0 = y[y.length - 1];
      if (jump) { const a = s + 150; ramps.push({ s: a - 27, len: 27, h: 2.4, d: 0, w: HW + 1, big: true }); gaps.push({ s0: a, s1: a + 39 }); }
      for (let i = 1; i <= n; i++) {
        const t = i / n, c = turn / len * (1 - Math.cos(2 * Math.PI * t)); H += c * DS;
        x.push(x[x.length - 1] + Math.sin(H) * DS); z.push(z[z.length - 1] + Math.cos(H) * DS);
        y.push(y0 + climb * (1 - Math.cos(Math.PI * t)) / 2); h.push(H); k.push(c); s += DS;
      }
    }
    const T = { def, x, y, z, h, k, n: x.length, len: s, finish: s - 150, gaps, ramps, props: [] }, R = rng(def.id.length * 77 + def.y);
    const clear = (a, m) => gaps.every(g => a < g.s0 - m || a > g.s1 + m);
    for (let a = 330; a < T.finish - 120; a += 210) if (clear(a, 130)) ramps.push({ s: a + R() * 60, len: 11, h: 1.35, d: (R() < .5 ? -1 : 1) * (2 + R() * 3.5), w: 1.9 });
    for (let a = 230; a < T.finish - 40; a += 85) if (clear(a, 75)) T.props.push({ s: a + R() * 30, d: (R() * 2 - 1) * 6, type: R() < .6 ? 'crates' : 'barrier' });
    const at = (arr, a) => { const f = clamp(a / DS, 0, T.n - 1.001), i = Math.floor(f); return arr[i] + (arr[i + 1] - arr[i]) * (f - i); };
    T.at = at; T.yaw = a => at(h, a); T.curve = a => at(k, a);
    T.pos = (a, d) => { const H = at(h, a); return [at(x, a) - Math.cos(H) * d, at(y, a), at(z, a) + Math.sin(H) * d]; };
    T.gapAt = a => gaps.find(g => a > g.s0 && a < g.s1);
    // Drivable height, or null over the broken bridge.
    T.ground = (a, d) => {
      if (T.gapAt(a)) return null;
      let lift = 0; for (const r of ramps) if (a >= r.s && a <= r.s + r.len && Math.abs(d - r.d) < r.w) { const t = (a - r.s) / r.len; lift = Math.max(lift, r.h * (r.big ? t * t : t)); }
      return at(y, a) + lift;
    };
    return T;
  }

  function vertical(c, T, dt) { // road contact, jumps and landings, shared by every vehicle
    const g = T.ground(c.s, c.d); c.landed = 0;
    if (!c.air) {
      const fall = c.y + c.vy * dt - G * dt * dt;
      if (g === null || fall - g > .03) { c.air = true; c.airT = 0; c.y = fall; }
      else { c.vy = clamp((g - c.y) / dt, -30, 14); if (g - c.y > .5) c.vy = 0; c.y = g; }
    } else {
      c.airT += dt; c.vy -= G * dt; c.y += c.vy * dt;
      if (g !== null && c.y <= g && g - c.y < 1.6) { c.landed = c.airT; c.air = false; c.y = g; c.vy = 0; }
    }
  }

  function Race(def, car, seed = 7) {
    const T = build(def), R = rng(seed);
    const p = { me: true, s: 14, d: 2.2, v: 0, y: 0, vy: 0, psi: 0, slip: 0, air: false, airT: 0, nitro: .4 };
    const rivals = [0, 1, 2, 3, 4].map(i => ({ rival: i, s: 24 + i * 9, d: i % 2 ? 2.2 : -2.2, v: 0, y: 0, vy: 0, lane: i % 2 ? 2.2 : -2.2, skill: [0, 1.1, 2, 2.9, 3.8][i], psi: 0, slip: 0 }));
    const traffic = Array.from({ length: 7 }, (_, i) => ({ traffic: i, s: -999, d: 0, v: 0, y: 0, vy: 0, psi: 0 }));
    const r = { T, car, p, rivals, traffic, t: -3, state: 'race', events: [], place: 6, score: 0, smashed: 0, bestAir: 0, topV: 0 };
    [p, ...rivals].forEach(c => c.y = T.ground(c.s, c.d));
    const emit = (type, o) => r.events.push(Object.assign({ type }, o));
    let spawnAt = 330;

    r.step = (steer, brake, boost) => {
      const dt = STEP; r.events = []; const before = r.t; r.t += dt;
      if (r.t < 0) { if (Math.ceil(-before) !== Math.ceil(-r.t)) emit('count', { n: Math.ceil(-r.t) }); return; }
      if (before < 0) emit('go');
      const done = r.state !== 'race'; if (done) { steer = clamp(-p.d * .15 - T.curve(p.s) * 110, -1, 1); brake = p.v > 28; boost = false; }

      // Player
      const drift = brake && Math.abs(steer) > .3 && p.v > 25 && !p.air;
      r.boosting = boost && p.nitro > 0 && !p.air || boost && p.nitro > 0; r.drift = drift;
      const top = car.top + (r.boosting ? 17 : 0);
      if (!p.air) {
        p.v += (car.acc + (r.boosting ? 17 : 0)) * (1 - p.v / top) * dt;
        if (brake) p.v -= (drift ? 9 : 27) * dt;
        p.v = Math.max(brake ? 6 : 0, p.v - T.at(T.y, p.s + 2) * 0);
      }
      if (r.boosting) p.nitro = Math.max(0, p.nitro - .3 / car.nitro * dt); else p.nitro = Math.min(1, p.nitro + (drift ? .22 : .035) * dt);
      const want = steer * (drift ? .33 : .2) * car.grip * (p.air ? .35 : 1);
      p.psi += (want - p.psi) * Math.min(1, dt * (p.air ? 2 : 6.5));
      p.slip += ((drift ? steer * .42 : steer * .05) - p.slip) * Math.min(1, dt * 5);
      p.d += (p.v * Math.sin(p.psi) + (p.air ? 0 : T.curve(p.s) * p.v * p.v * .24)) * dt; // corners push you outwards
      p.s += p.v * Math.cos(p.psi) * dt;
      const edge = HW - 1.05; r.scrape = false;
      if (Math.abs(p.d) > edge) { const side = Math.sign(p.d); p.d = side * edge; if (p.psi * side > 0) p.psi *= .6; if (!p.air) { p.v *= 1 - .75 * dt; r.scrape = side; } }
      vertical(p, T, dt);
      if (p.landed > .35) { r.bestAir = Math.max(r.bestAir, p.landed); p.nitro = Math.min(1, p.nitro + p.landed * .16); emit('land', { air: p.landed }); }
      if (p.air && p.y < T.at(T.y, p.s) - 7) { const g = T.gaps.find(g => p.s > g.s0 - 5 && p.s < g.s1 + 30) || T.gaps[0]; emit('fell', {}); Object.assign(p, { s: g.s0 - 130, d: 0, v: 42, psi: 0, slip: 0, air: false, vy: 0 }); p.y = T.ground(p.s, 0); }
      r.topV = Math.max(r.topV, p.v);

      // Rivals keep near the player so that the race stays close
      for (const c of rivals) {
        const chase = clamp((p.s - c.s) * .05, -9, 9), target = Math.min(74, 54.5 + c.skill + chase) - Math.abs(T.curve(c.s)) * 500;
        if (!c.air) c.v += clamp(target - c.v, -12, c.v < 40 ? 15.5 : 9) * dt;
        if (R() < dt * .25) c.lane = (R() * 2 - 1) * 5.6;
        const zone = T.gaps.some(g => c.s > g.s0 - 160 && c.s < g.s1 + 60); let lane = c.lane;
        for (const o of [...traffic, ...rivals]) if (o !== c && !o.out && o.s > c.s && o.s < c.s + 34 && Math.abs(o.d - c.d) < 2.4) lane = o.d + (o.d > 0 ? -3.4 : 3.4);
        const vd = clamp((lane - c.d) * 1.3, -6, 6); c.d = clamp(c.d + vd * dt, -6.8, 6.8); c.psi += (vd / Math.max(20, c.v) - c.psi) * dt * 5;
        if (zone) c.v = Math.max(c.v, Math.min(50, c.v + 12 * dt)); c.s += c.v * dt; vertical(c, T, dt);
        if (c.air && c.y < T.at(T.y, c.s) - 5) { c.y = T.at(T.y, c.s); c.air = false; c.vy = 0; if (T.gapAt(c.s)) c.s = T.gapAt(c.s).s1 + 2; }
        const a = p.s - c.s, b = p.d - c.d;
        if (Math.abs(a) < 4.3 && Math.abs(b) < 1.95 && Math.abs(p.y - c.y) < 1.3) {
          const side = Math.sign(b) || 1;
          if (Math.abs(b) > 1.3) { p.d += side * 3 * dt * 4; c.d -= side * 5 * dt * 4; if (!c.rub) emit('rub', { c, side }); c.rub = .3; }
          else { const v = p.v, back = a < 0; if (back) { p.v = Math.min(v, c.v - 1.5); c.v += 3; p.s = c.s - 4.35; } else { c.v = Math.min(c.v, p.v - 2); c.s = p.s - 4.35; p.v += 1.5; } emit('bump', { c, power: Math.abs(v - c.v) }); }
        }
        c.rub = Math.max(0, (c.rub || 0) - dt) || 0;
      }

      // Traffic is recycled ahead of the player; the left lanes are oncoming
      for (const c of traffic) {
        if (c.out) { c.out += dt; if (c.out > 3) { c.out = 0; c.s = -999; } }
        if (c.s < p.s - 40 && !c.out) {
          const a = Math.max(spawnAt, p.s + 240 + R() * 60); if (a > T.finish - 60 || T.gaps.some(g => a > g.s0 - 330 && a < g.s1 + 170)) continue;
          spawnAt = a + 55 + R() * 75; c.s = a; const on = R() < .4; c.dir = on ? -1 : 1; c.d = on ? (R() < .5 ? -6 : -2.4) : (R() < .5 ? 6 : 2.4); c.v = on ? 17 : 24; c.y = T.at(T.y, a); c.near = false; c.look = Math.floor(R() * 5);
        }
        if (c.s < 0 || c.out) continue;
        c.s += c.v * c.dir * dt; c.y = T.at(T.y, c.s);
        if (T.gaps.some(g => c.s > g.s0 - 60 && c.s < g.s1 + 60)) { c.s = -999; continue; }
        const a = p.s - c.s, b = p.d - c.d;
        if (Math.abs(a) < 4.3 && Math.abs(b) < 1.95 && p.y - c.y < 1.25) { c.out = .001; const hit = p.v; p.v *= c.dir < 0 ? .5 : .68; r.smashed++; emit('wreck', { c, power: hit, side: Math.sign(-b) || 1 }); }
        else if (!c.near && a > 0 && a < 4 && Math.abs(b) < 3.3) { c.near = true; p.nitro = Math.min(1, p.nitro + .12); emit('near'); }
      }
      for (const o of T.props) if (!o.hit && Math.abs(o.s - p.s) < 2.9 && Math.abs(o.d - p.d) < 2.1 && p.y - T.at(T.y, o.s) < 1.3) { o.hit = true; p.v *= .95; p.nitro = Math.min(1, p.nitro + .14); r.smashed++; emit('smash', { o }); }

      if (!done) {
        r.place = 1 + rivals.filter(c => c.s > p.s).length;
        if (p.s >= T.finish) { r.state = 'done'; r.time = r.t; emit('finish'); }
      }
    };
    // A simple driver, used by the tests and the demo behind the menu.
    r.auto = () => {
      const f = p.s + p.v * .35; let lane = clamp(p.d, -4, 4);
      for (const o of [...traffic, ...rivals]) if (!o.out && o.s > p.s && o.s < p.s + 60 && Math.abs(o.d - lane) < 2.6) lane = o.d + (o.d > 0 ? -3.8 : 3.8);
      const st = clamp((lane - p.d) * .22 - T.curve(f) * p.v * .24 / .2 - p.psi * .5, -1, 1);
      return [st, false, p.nitro > .25 && Math.abs(T.curve(f)) < .004];
    };
    return r;
  }
  root.Racing = { DS, STEP, HW, TRACKS, CARS, build, Race, rng, clamp, mix };
})(typeof module === 'object' ? module.exports : window);
