// Race rules: tracks, driving, rivals and traffic. No rendering, so it also runs in Node for tests.
(function (root) {
  const DS = 3, G = 16, STEP = 1 / 120, HW = 8; // sample spacing, gravity, tick, half road width (metres)
  const clamp = (v, a, b) => Math.max(a, Math.min(b, v)), mix = (a, b, t) => a + (b - a) * t;
  function rng(seed) { return () => { seed = seed + 0x6D2B79F5 | 0; let t = Math.imul(seed ^ seed >>> 15, 1 | seed); t = t + Math.imul(t ^ t >>> 7, 61 | t) ^ t; return ((t ^ t >>> 14) >>> 0) / 4294967296; }; }

  // Road pieces: [length, turn in radians (+ left), climb]. 'J' = straight with a broken bridge to jump.
  // wet: 0 dry to 1 soaked. It lowers grip, so the car slides further and settles more slowly.
  const TRACKS = [
    { id: 'tokyo', name: 'Neon Tokyo', y: 3, wet: 1, road: [[340, 0, 0], [220, .95, 0], [220, -1, 0], [200, 0, 0], [200, -.9, 0], [220, 1, 0], [180, 0, 0], ['J'], [220, 1, 0], [200, -.9, 0], [260, 0, 0], [220, -1, 0], [220, .95, 0], [540, 0, 0], [200, .9, 0], [220, -1, 0], ['J'], [200, -.85, 0], [220, .95, 0], [240, 0, 0], [200, .9, 0], [200, -.9, 0], ['J'], [220, -.9, 0], [220, .9, 0], [420, 0, 0]] },
    { id: 'neon', name: 'Neon Shore', y: 3, wet: .9, road: [[360, 0, 0], [260, .8, 0], [260, 0, 0], [240, -.9, 0], ['J'], [240, -.7, 0], [340, 0, 0], [280, 1, 0], [240, -.8, 0], [520, 0, 0], [260, .9, 0], ['J'], [260, -1, 0], [320, 0, 0], [240, .8, 0], [260, -.7, 0], [240, 0, 0], ['J'], [260, .7, 0], [420, 0, 0]] },
    { id: 'coast', name: 'Storm Coast', y: 16, wet: .2, road: [[320, 0, 0], [240, .8, 5], [220, -.85, 6], [260, 0, 2], [200, .7, -7], [160, 0, 4], ['J'], [260, .9, 6], [240, -1, 5], [260, 0, -3], [220, .8, -9], [240, -.8, -4], [520, 0, 5], [260, -.8, 7], ['J'], [240, .9, -6], [260, 0, 6], [240, -.9, 5], [220, .7, -8], ['J'], [240, .6, 4], [420, 0, 0]] },
    { id: 'frost', name: 'Frost Pass', y: 125, wet: .75, road: [[320, 0, -6], [220, -.8, -9], [240, 1, -10], [260, 0, -5], [180, -.7, 4], ['J'], [240, -.9, -8], [260, 1.05, -9], [260, 0, 5], [240, -.95, -7], [520, 0, -8], [260, .9, -9], ['J'], [240, -.8, -8], [240, 0, 5], [240, .95, -9], [220, -.7, -7], ['J'], [240, .8, -6], [420, 0, -4]] }
  ];
  // Upgrades, five levels each. The police top out at COP_TOP, so a tuned engine can leave them behind.
  const UPGRADES = [{ id: 'engine', name: 'Engine' }, { id: 'nitro', name: 'Nitro' }, { id: 'tyres', name: 'Tyres' }, { id: 'armour', name: 'Armour' }];
  const PRICES = [500, 900, 1500, 2300, 3300], COP_TOP = 70.5, PRIZE = [1200, 800, 600, 450, 350, 250];
  const tune = (car, up = {}) => { const e = up.engine || 0; return Object.assign({}, car, { level: e, acc: car.acc + e * 1.1, top: car.top + e * 3.2, nitro: car.nitro + (up.nitro || 0) * .16, grip: car.grip + (up.tyres || 0) * .06, armour: up.armour || 0 }); };
  const SHAPES = ['circle', 'triangle', 'hexagon', 'diamond', 'square'];
  // Points. A drift builds while you slide and is banked when you straighten up; crashing or being spun out loses it.
  const POINTS = { hole: 250, perfect: 500, ring: 1000, hoop: 100, drift: 9 };
  // Speed kick for each shape: extra m/s, and how many seconds it pushes. Gold hoops, perfect fits and fire rings are the big ones.
  const KICK = { hoop: [4, .8], hole: [5, .9], perfect: [11, 1.5], gold: [12, 1.6], ring: [14, 1.8] };
  const TOKEN = .2, BRIBE = 3; // the boost meter holds five tokens; the police want at least three, and take them all
  const CARS = [
    { id: 'stiletto', name: 'Stiletto', tag: 'All-rounder', acc: 15.5, top: 64, grip: 1.05, nitro: 1 },
    { id: 'ronin', name: 'Ronin', tag: 'Best grip', acc: 17, top: 61, grip: 1.18, nitro: .9 },
    { id: 'brawler', name: 'Brawler', tag: 'Fast, long nitro', acc: 14.5, top: 66, grip: .95, nitro: 1.15 },
    { id: 'kitsune', name: 'Kitsune', tag: 'Drift king', acc: 16.5, top: 62, grip: 1.12, nitro: .95, drift: 1.4 },
    { id: 'oni', name: 'Oni', tag: 'Drift power', acc: 16, top: 64.5, grip: 1.02, nitro: 1.05, drift: 1.25 }
  ];

  function build(def) {
    const x = [0], y = [def.y], z = [0], h = [0], k = [0], gaps = [], ramps = [];
    let H = 0, s = 0;
    for (const piece of def.road) {
      const jump = piece[0] === 'J', [len, turn, climb] = jump ? [402, 0, 0] : piece, n = Math.round(len / DS), y0 = y[y.length - 1];
      if (jump) { const a = s + 150; ramps.push({ s: a - 36, len: 36, h: 5, d: 0, w: HW + 1, big: true }); gaps.push({ s0: a, s1: a + 78 }); }
      for (let i = 1; i <= n; i++) {
        const t = i / n, c = turn / len * (1 - Math.cos(2 * Math.PI * t)); H += c * DS;
        x.push(x[x.length - 1] + Math.sin(H) * DS); z.push(z[z.length - 1] + Math.cos(H) * DS);
        y.push(y0 + climb * (1 - Math.cos(Math.PI * t)) / 2); h.push(H); k.push(c); s += DS;
      }
    }
    const T = { def, x, y, z, h, k, n: x.length, len: s, finish: s - 150, gaps, ramps, props: [], gates: [], tokens: [] }, R = rng(def.id.length * 77 + def.y);
    const clear = (a, before, after) => gaps.every(g => a < g.s0 - before || a > g.s1 + after), bend = a => Math.abs(k[Math.min(k.length - 1, Math.round(a / DS))]);
    // The police wait on the clear straight nearest to halfway.
    let best = 1e9; for (let a = 600; a < T.finish - 600; a += 10) { const off = Math.abs(a - T.finish / 2) + (bend(a) > .002 || bend(a - 120) > .003 ? 4000 : 0) + (clear(a, 330, 330) ? 0 : 8000); if (off < best) { best = off; T.stop = a; } }
    const calmZone = (a, m) => Math.abs(a - T.stop) > m;
    // Walls with holes. Later ones are tighter, and some slide from side to side.
    for (let a = 430; a < T.finish - 130; ) {
      if (!clear(a, 300, 190) || !calmZone(a, 290) || bend(a) > .0045) { a += 15; continue; }
      const t = a / T.finish, d = (R() * 2 - 1) * 4.3, last = T.gates[T.gates.length - 1], slide = t > .35 && R() < .4 ? 1.7 : 0;
      T.gates.push({ s: a, d: last && a - last.s < 150 ? -Math.sign(last.d || 1) * (1.5 + R() * 2.8) : slide ? d * .5 : d, w: mix(3.1, 2.6, t), slide, phase: R() * 6, shape: SHAPES[T.gates.length % 5] });
      a += R() < .4 && !(last && a - last.s < 150) ? 125 : 270 + R() * 90;
    }
    const wallNear = (a, before, after) => T.gates.some(g => a > g.s - before && a < g.s + after);
    for (let a = 330; a < T.finish - 160; a += 150) { const q = a + R() * 60; if (clear(q, 200, 130) && calmZone(q, 220) && !wallNear(q, 200, 25)) ramps.push({ s: q, len: 13, h: 2.2, d: (R() < .5 ? -1 : 1) * (2 + R() * 3.5), w: 2.1 }); }
    for (let a = 230; a < T.finish - 40; a += 95) { const q = a + R() * 30; if (clear(q, 90, 130) && calmZone(q, 60) && !wallNear(q, 70, 30)) T.props.push({ s: q, d: (R() * 2 - 1) * 6, type: R() < .6 ? 'crates' : 'barrier' }); }
    // Neon shapes to drive through, the main source of nitro, plus a ring to fly through over each broken bridge
    for (let a = 260; a < T.finish - 100; a += 380) { const q = a + R() * 60, d = (R() * 2 - 1) * 4.6; if (clear(q, 60, 100) && !wallNear(q, 60, 45)) T.tokens.push({ s: q, d, gold: T.tokens.length % 3 === 1, shape: SHAPES[Math.floor(R() * 5)] }); }
    gaps.forEach(g => { g.ring = { s: g.s0 + 42, d: (R() * 2 - 1) * 3, r: 3.6 }; });
    const at = (arr, a) => { const f = clamp(a / DS, 0, T.n - 1.001), i = Math.floor(f); return arr[i] + (arr[i + 1] - arr[i]) * (f - i); };
    T.at = at; T.yaw = a => at(h, a); T.curve = a => at(k, a);
    T.pos = (a, d) => { const H = at(h, a); return [at(x, a) - Math.cos(H) * d, at(y, a), at(z, a) + Math.sin(H) * d]; };
    gaps.forEach(g => { g.ring.y = at(y, g.ring.s) + 5 + 7.2; });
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
      else { c.vy = clamp((g - c.y) / dt, -30, 22); if (g - c.y > .5) c.vy = 0; c.y = g; }
    } else {
      c.airT += dt; c.vy -= G * dt; c.y += c.vy * dt;
      if (g !== null && c.y <= g && g - c.y < 1.6) { c.landed = c.airT; c.air = false; c.y = g; c.vy = 0; }
    }
  }

  function Race(def, car, seed = 7) {
    const T = build(def), R = rng(seed);
    const p = { me: true, s: 14, d: 2.2, v: 0, y: 0, vy: 0, psi: 0, slip: 0, air: false, airT: 0, nitro: TOKEN, vd: 0, slipV: 0, spin: 0, roll: 0 };
    const rivals = [0, 1, 2, 3, 4].map(i => ({ rival: i, s: 24 + i * 9, d: i % 2 ? 2.2 : -2.2, v: 0, y: 0, vy: 0, lane: i % 2 ? 2.2 : -2.2, skill: [0, 1.1, 2, 2.9, 3.8][i], score: 0, psi: 0, slip: 0 }));
    const traffic = Array.from({ length: 7 }, (_, i) => ({ traffic: i, s: -999, d: 0, v: 0, y: 0, vy: 0, psi: 0 }));
    const cops = [0, 1, 2].map(i => ({ cop: i, s: T.stop + i * 9, d: i === 1 ? -6.6 : 6.6, v: 0, y: 0, vy: 0, psi: i === 1 ? .5 : -.5, slip: 0, mode: 'park' }));
    const r = { T, car, p, rivals, traffic, cops, police: 'wait', pits: 0, dodged: 0, takedowns: 0, rings: 0, walls: 0, away: 0, threaded: 0, rolls: 0, t: -3, state: 'race', events: [], place: 6, score: 0, chain: 0, calm: 0, drifted: 0, smashed: 0, bestAir: 0, topV: 0 };
    [p, ...rivals, ...cops].forEach(c => c.y = T.ground(c.s, c.d));
    const emit = (type, o) => r.events.push(Object.assign({ type }, o));
    const luck = rng(seed + 77), bank = () => { const n = Math.round(r.chain / 10) * 10; r.chain = 0; r.calm = 0; if (n >= 50) { r.score += n; r.drifted += n; emit('drift', { n }); } };
    let spawnAt = 330, pitWait = 3;
    const gain = n => { p.nitro = Math.min(1, p.nitro + n * TOKEN); };
    const kick = k => { const [v, t] = KICK[k]; if (p.surge > 0 && p.kick > v) p.surge = Math.max(p.surge, t); else { p.kick = v; p.surge = p.surgeT = t; } };
    r.tokens = () => Math.floor(p.nitro / TOKEN + .02);
    r.hole = g => g.d + (g.slide ? Math.sin(r.t * .9 + g.phase) * g.slide : 0);
    const nextGate = (a, far) => T.gates.find(g => g.s > a - 3 && g.s < a + far);
    const nearGap = (a, before, after) => T.gaps.some(g => a > g.s0 - before && a < g.s1 + after);
    // Answer to the police: true pays every token, false runs.
    r.choose = pay => {
      if (r.police !== 'offer' || pay && r.tokens() < BRIBE) return false;
      r.police = pay ? 'paid' : 'chase'; if (pay) p.nitro = 0; emit('answer', { pay }); return true;
    };

    r.step = (steer, brake, boost) => {
      const dt = STEP; r.events = []; const before = r.t; r.t += dt;
      if (r.t < 0) { if (Math.ceil(-before) !== Math.ceil(-r.t)) emit('count', { n: Math.ceil(-r.t) }); return; }
      if (before < 0) emit('go');
      const done = r.state !== 'race'; if (done) { steer = clamp(-p.d * .15 - T.curve(p.s) * 110, -1, 1); brake = p.v > 28; boost = false; }

      // Player
      if (p.spin > 0) { p.spin -= dt; steer = p.spinSide * .25; boost = false; brake = false; p.v = Math.max(15, p.v - 24 * dt); }
      const drift = brake && Math.abs(steer) > .3 && p.v > 25 && !p.air;
      r.boosting = boost && p.nitro > 0; r.drift = drift;
      // Drift in mid-air starts a barrel roll; landing before it is finished costs speed
      if (p.air && brake && !p.roll && p.airT > .15) { p.roll = .001; p.rollSide = steer < 0 ? -1 : 1; }
      if (p.roll) { p.roll += dt / .95; if (p.roll >= 1) { p.roll = 0; r.rolls++; gain(.5); emit('roll'); } }
      const top = car.top + (r.boosting ? 17 : 0);
      if (p.spin > 0 || done) p.surge = 0;
      if (p.surge > 0) { p.surge = Math.max(0, p.surge - dt); if (p.v < top + p.kick) { const n = p.kick * 1.5 / p.surgeT * dt; p.v += n; p.owed = Math.min(p.kick, (p.owed || 0) + n); } }
      else if (p.owed > 0) { const n = Math.min(p.owed, 7 * dt); p.owed -= n; if (p.v > top) p.v -= n; else p.owed = 0; } // the rush fades quickly
      r.surge = p.surge > 0 ? p.kick / 14 * Math.min(1, p.surge / .4) : 0; // 0 to 1, for the effects
      if (!p.air && !(p.spin > 0)) {
        p.v += (car.acc + (r.boosting ? 17 : 0)) * (1 - p.v / top) * dt;
        if (brake) p.v -= (drift ? 9 : 27) * dt;
        p.v = Math.max(brake ? 6 : 0, p.v);
      }
      if (r.boosting) p.nitro = Math.max(0, p.nitro - .27 / car.nitro * dt); else p.nitro = Math.min(1, p.nitro + (drift ? .025 * (car.drift || 1) : 0) * dt);
      // Tyres: the body turns first, then grip drags the car's path round after it. Beyond the grip limit it slides.
      const wet = def.wet || 0, want = steer * (drift ? .34 : .2) * car.grip * (p.air ? .35 : 1);
      p.psi += (want - p.psi) * Math.min(1, dt * (p.air ? 2 : 7.5));
      const push = p.air ? 0 : T.curve(p.s) * p.v * p.v * .24, aimV = p.v * Math.sin(p.psi) + push; // corners push you outwards
      const bite = p.air ? 1.2 : (drift ? 4.2 : 10) * (1 - .42 * wet), limit = (drift ? 26 : 46) * car.grip * (1 - .36 * wet), pull = (aimV - p.vd) * bite;
      p.g = clamp(pull, -limit, limit); p.vd += p.g * dt; p.d += p.vd * dt;
      const loose = p.air ? 0 : clamp(Math.abs(aimV - p.vd) / 7 + (Math.abs(pull) > limit ? .25 : 0) + Math.abs(p.slip) * .9 - .3, 0, 1) * clamp((p.v - 12) / 25, 0, 1);
      r.slide = mix(r.slide || 0, loose, Math.min(1, dt * 9)); // 0 gripping, 1 fully sideways
      // Tail swing is a loose spring: it steps out, overshoots a little, and wags longer in the wet
      const out = drift ? steer * .5 * Math.sqrt(car.drift || 1) : clamp((aimV - p.vd) / Math.max(18, p.v) * 1.5, -.3, .3) + steer * .04, stiff = 6.6 - 1.6 * wet;
      p.slipV += ((out - p.slip) * stiff * stiff - 2 * (.62 - .24 * wet) * stiff * p.slipV) * dt; p.slip += p.slipV * dt;
      p.s += p.v * Math.cos(p.psi) * dt;
      const edge = HW - 1.05; r.scrape = false;
      if (Math.abs(p.d) > edge) { const side = Math.sign(p.d); p.d = side * edge; p.vd = Math.min(0, p.vd * side) * side * .5; if (p.psi * side > 0) p.psi *= .6; if (!p.air) { p.v *= 1 - .75 * dt; r.scrape = side; } }
      vertical(p, T, dt);
      if (p.landed && p.roll) { const bad = p.roll > .1 && p.roll < .88; p.roll = 0; if (bad) { p.v *= .55; emit('botch'); } }
      if (p.landed > .5) { r.bestAir = Math.max(r.bestAir, p.landed); emit('land', { air: p.landed }); }
      if (p.air && p.y < T.at(T.y, p.s) - 7) { const g = T.gaps.find(g => p.s > g.s0 - 5 && p.s < g.s1 + 30) || T.gaps[0]; emit('fell', {}); Object.assign(p, { s: g.s0 - 145, surge: 0, owed: 0, d: 0, v: 46, roll: 0, spin: 0, vd: 0, slipV: 0, psi: 0, slip: 0, air: false, vy: 0 }); p.y = T.ground(p.s, 0); }
      r.topV = Math.max(r.topV, p.v);

      // Drift points: more for speed and angle, nothing for grinding along the barrier
      if (drift && r.slide > .3 && !r.scrape && !done) { r.chain += r.slide * p.v * POINTS.drift * dt; r.calm = 0; } else if (r.chain) { r.calm += dt; if (r.calm > .45) bank(); }

      // Walls: fit through the hole, or smash through and lose most of your speed
      for (const g of T.gates) if (!g.hit && p.s + 2.2 > g.s && p.s < g.s + 3) {
        g.hit = true; const off = p.d - r.hole(g);
        if (Math.abs(off) < g.w - .9) { r.threaded++; gain(Math.abs(off) < .6 ? 1 : .6); const perfect = Math.abs(off) < .6, n = perfect ? POINTS.perfect : POINTS.hole; r.score += n; kick(perfect ? 'perfect' : 'hole'); emit('thread', { g, perfect, n }); }
        else { const power = p.v; p.surge = p.owed = 0; p.v *= .3 + (car.armour || 0) * .07; r.walls++; r.chain = 0; emit('wall', { g, power }); }
      }
      for (const k of T.tokens) if (!k.got && Math.abs(k.s - p.s) < 2.8 && Math.abs(k.d - p.d) < 1.7 && p.y - T.at(T.y, k.s) < 2.4) { k.got = true; gain(.7); r.score += POINTS.hoop; kick(k.gold ? 'gold' : 'hoop'); emit('token', { n: POINTS.hoop, gold: k.gold }); }
      for (const g of T.gaps) if (!g.done && p.s > g.ring.s) { g.done = true; if (p.air && Math.hypot(p.d - g.ring.d, p.y + .6 - g.ring.y) < g.ring.r) { g.ring.got = true; r.rings++; gain(1.5); r.score += POINTS.ring; kick('ring'); emit('ring', { g, n: POINTS.ring }); } }

      // The police stop
      if (r.police === 'wait' && p.s > T.stop - 215) { r.police = 'offer'; emit('offer'); }
      if (r.police === 'offer' && p.s > T.stop - 15) r.choose(false);
      if (r.police === 'chase' || r.police === 'chasing') {
        r.police = 'chasing'; pitWait -= dt; const busy = p.air || p.spin > 0 || done || nearGap(p.s, 260, 110) || nextGate(p.s, 170);
        let hunter = cops.find(c => c.mode === 'line' || c.mode === 'lunge'); if (hunter && busy && hunter.mode === 'line') { hunter.mode = 'follow'; hunter = null; pitWait = 1.5; }
        if (!hunter && pitWait < 0 && !busy) { hunter = cops.filter(c => c.mode === 'follow' && p.s - c.s < 34 && c.s < p.s).sort((a, b) => b.s - a.s)[0]; if (hunter) { hunter.mode = 'line'; hunter.hold = 0; hunter.side = p.d > 0 ? -1 : 1; } }
        // Far enough ahead for long enough and they give up
        const live = cops.filter(c => !c.out && c.mode !== 'park'); r.away = live.length && live.every(c => p.s - c.s > 170) ? r.away + dt : 0;
        if (r.away > 3 && !done) { r.police = 'lost'; cops.forEach(c => { c.mode = 'gone'; }); emit('escaped'); }
        for (const c of cops) {
          if (c.mode === 'gone') continue;
          if (c.out) { c.out += dt; if (c.out > 9 && p.v < COP_TOP) { c.out = 0; c.mode = 'follow'; c.s = Math.max(5, p.s - 75); c.v = Math.min(p.v, COP_TOP); c.air = false; c.vy = 0; c.y = T.at(T.y, c.s); } else continue; }
          if (c.mode === 'park') { if (p.s > c.s - 5) { c.mode = 'follow'; c.v = p.v * .8; } else continue; }
          let ts = p.s - 12 - c.cop * 7, lane = clamp(p.d + [0, -3.2, 3.2][c.cop], -6.4, 6.4), side = 4.5;
          if (c.mode !== 'follow') { ts = p.s - 3; lane = p.d + c.side * (p.s - c.s > 6 ? 4.4 : 2.5); side = 7.5; }
          const g = nextGate(c.s, 120); if (g) lane = r.hole(g) + clamp(c.d - r.hole(g), -.8, .8);
          if (c.mode === 'line') { if (c.hold) side = 5.5; if (c.hold || Math.abs(ts - c.s) < 1.6 && Math.abs(lane - c.d) < .9) { if (!c.hold) emit('pitwarn', { side: c.side }); c.hold += dt; if (c.hold > .75) { c.mode = 'lunge'; c.hold = 0; } } }
          else if (c.mode === 'lunge') { lane = p.d; c.hold += dt; if (c.hold > .85) { c.mode = 'follow'; pitWait = 5 + R() * 3; c.v -= 10; r.dodged++; gain(.5); emit('dodge'); } }
          c.v += clamp(Math.min(COP_TOP + (p.owed || 0) * .75, p.v + clamp((ts - c.s) * .9, -12, 13)) - c.v, -30 * dt, 24 * dt); if (nearGap(c.s, 170, 0)) c.v = Math.max(c.v, 54);
          const vd = clamp((lane - c.d) * 4, -side, side); c.d = clamp(c.d + vd * dt, -6.9, 6.9); c.psi += (vd / Math.max(20, c.v) - c.psi) * dt * 6; c.s += c.v * dt; vertical(c, T, dt);
          if (c.air && c.y < T.at(T.y, c.s) - 5) { c.out = .001; continue; }
          const a = p.s - c.s, b = p.d - c.d; if (Math.abs(p.y - c.y) > 1.3) continue;
          if (Math.abs(a) < 4.4 && Math.abs(b) < 1.98) {
            if (c.mode === 'lunge') { p.spinT = p.spin = 1.35 - (car.armour || 0) * .14; p.spinSide = Math.sign(b) || 1; p.v *= .72; c.v *= .7; c.mode = 'follow'; pitWait = 7 + R() * 4; r.pits++; r.chain = 0; emit('pit', { c }); }
            else if (p.vd * -b > 6 && Math.abs(a) < 4) { c.out = .001; r.takedowns++; gain(.5); pitWait = Math.max(pitWait, 4); emit('takedown', { c, power: p.v, side: -Math.sign(b) }); }
            else { if (a > 2.6) c.s = p.s - 4.45; else c.d = clamp(p.d - Math.sign(b || 1) * 2, -6.9, 6.9); }
          }
          for (const o of traffic) if (!o.out && o.s > 0 && Math.abs(o.s - c.s) < 4.2 && Math.abs(o.d - c.d) < 1.8) { c.out = .001; o.out = .001; emit('copcrash', { c, o }); }
        }
      }

      // Rivals keep near the player so that the race stays close
      for (const c of rivals) {
        const chase = clamp((p.s - c.s) * .06, -7, 11), target = Math.min(76 + (car.level || 0), 56.5 + c.skill + (car.level || 0) * 1.5 + chase) + (c.surge > 0 ? c.kick : 0) - Math.abs(T.curve(c.s)) * 500;
        if (!c.air) c.v += clamp(target - c.v, -12, c.v < 40 ? 15.5 : 9) * dt; c.surge = Math.max(0, (c.surge || 0) - dt);
        if (R() < dt * .25) c.lane = (R() * 2 - 1) * 5.6;
        const zone = T.gaps.some(g => c.s > g.s0 - 170 && c.s < g.s1 + 60); let lane = c.lane;
        for (const o of [...traffic, ...rivals]) if (o !== c && !o.out && o.s > c.s && o.s < c.s + 34 && Math.abs(o.d - c.d) < 2.4) lane = o.d + (o.d > 0 ? -3.4 : 3.4);
        const wall = nextGate(c.s, 130); if (wall) lane = r.hole(wall) + clamp(c.lane * .15, -.8, .8);
        const vd = clamp((lane - c.d) * (wall ? 2.4 : 1.3), -6, 6); c.d = clamp(c.d + vd * dt, -6.8, 6.8); c.psi += (vd / Math.max(20, c.v) - c.psi) * dt * 5;
        if (zone) c.v = Math.max(c.v, Math.min(54, c.v + 14 * dt)); c.s += c.v * dt; vertical(c, T, dt);
        if (c.air && c.y < T.at(T.y, c.s) - 5) { c.y = T.at(T.y, c.s); c.air = false; c.vy = 0; if (T.gapAt(c.s)) c.s = T.gapAt(c.s).s1 + 2; }
        const a = p.s - c.s, b = p.d - c.d;
        if (Math.abs(a) < 4.3 && Math.abs(b) < 1.95 && Math.abs(p.y - c.y) < 1.3) {
          const side = Math.sign(b) || 1;
          if (Math.abs(b) > 1.3) { p.d += side * 3 * dt * 4; c.d -= side * 5 * dt * 4; if (!c.rub) emit('rub', { c, side }); c.rub = .3; }
          else { const v = p.v, back = a < 0; if (back) { p.v = Math.min(v, c.v - 1.5); c.v += 3; p.s = c.s - 4.35; } else { c.v = Math.min(c.v, p.v - 2); c.s = p.s - 4.35; p.v += 1.5; } emit('bump', { c, power: Math.abs(v - c.v) }); }
        }
        // Rivals score too: better ones thread more holes and drift harder
        if (!done && c.s < T.finish) { const was = c.s - c.v * dt, over = s => was <= s && c.s > s, q = c.skill / 3.8, win = (n, k) => { c.score += n; [c.kick, c.surge] = KICK[k]; };
          if (Math.abs(T.curve(c.s)) > .003 && !c.air) c.score += c.v * (.8 + q * .8) * dt;
          for (const g of T.gates) if (over(g.s) && luck() < .7 + q * .2) luck() < .15 + q * .2 ? win(POINTS.perfect, 'perfect') : win(POINTS.hole, 'hole');
          for (const g of T.gaps) if (over(g.ring.s) && luck() < .3 + q * .3) win(POINTS.ring, 'ring');
          for (const k of T.tokens) if (over(k.s) && luck() < .3 + q * .3) win(POINTS.hoop, k.gold ? 'gold' : 'hoop'); }
        c.rub = Math.max(0, (c.rub || 0) - dt) || 0;
      }

      // Traffic is recycled ahead of the player; the left lanes are oncoming
      for (const c of traffic) {
        if (c.out) { c.out += dt; if (c.out > 3) { c.out = 0; c.s = -999; } }
        if (c.s < p.s - 40 && !c.out) {
          const a = Math.max(spawnAt, p.s + 240 + R() * 60); if (a > T.finish - 60 || T.gaps.some(g => a > g.s0 - 330 && a < g.s1 + 170) || T.gates.some(g => a > g.s - 240 && a < g.s + 120) || Math.abs(a - T.stop) < 260) continue;
          spawnAt = a + 55 + R() * 75; c.s = a; const on = R() < .4; c.dir = on ? -1 : 1; c.d = on ? (R() < .5 ? -6 : -2.4) : (R() < .5 ? 6 : 2.4); c.v = on ? 17 : 24; c.y = T.at(T.y, a); c.near = false; c.look = Math.floor(R() * 5);
        }
        if (c.s < 0 || c.out) continue;
        { const w = T.gates.find(g => (g.s - c.s) * c.dir > -3 && (g.s - c.s) * c.dir < 70); if (w) c.d += clamp(r.hole(w) - c.d, -4 * dt, 4 * dt); }
        c.s += c.v * c.dir * dt; c.y = T.at(T.y, c.s);
        if (T.gaps.some(g => c.s > g.s0 - 60 && c.s < g.s1 + 60)) { c.s = -999; continue; }
        const a = p.s - c.s, b = p.d - c.d;
        if (Math.abs(a) < 4.3 && Math.abs(b) < 1.95 && p.y - c.y < 1.25) { c.out = .001; const hit = p.v; p.v *= c.dir < 0 ? .5 : .68; r.smashed++; emit('wreck', { c, power: hit, side: Math.sign(-b) || 1 }); }
        else if (!c.near && a > 0 && a < 4 && Math.abs(b) < 3.3) { c.near = true; gain(.15); emit('near'); }
      }
      for (const o of T.props) if (!o.hit && Math.abs(o.s - p.s) < 2.9 && Math.abs(o.d - p.d) < 2.1 && p.y - T.at(T.y, o.s) < 1.3) { o.hit = true; p.v *= .95; r.smashed++; emit('smash', { o }); }

      if (!done) {
        r.place = 1 + rivals.filter(c => c.s > p.s).length;
        if (p.s >= T.finish) { bank(); r.state = 'done'; r.time = r.t; emit('finish'); }
      }
    };
    // Points table, best first; ties go to you
    r.board = () => [{ name: 'You', you: true, score: r.score }, ...rivals.map(c => ({ name: 'CPU ' + (c.rival + 1), score: Math.round(c.score / 10) * 10 }))].sort((a, b) => b.score - a.score);
    // Winnings for the garage
    r.cash = () => [['Finish', PRIZE[r.place - 1]], ['Holes threaded', r.threaded * 30], ['Rings and rolls', (r.rings + r.rolls) * 80], ['Cops wrecked', r.takedowns * 150], ['Lost the police', r.police === 'lost' ? 500 : 0]].filter(q => q[1]);
    // A simple driver, used by the tests and the demo behind the menu.
    r.auto = () => {
      const f = p.s + p.v * .35; let lane = clamp(p.d, -4, 4);
      for (const o of [...traffic, ...rivals]) if (!o.out && o.s > p.s && o.s < p.s + 60 && Math.abs(o.d - lane) < 2.6) lane = o.d + (o.d > 0 ? -3.8 : 3.8);
      const w = nextGate(p.s, 170); if (w) lane = r.hole(w);
      const st = clamp((lane - p.d) * .22 - T.curve(f) * p.v * .24 / .2 - p.vd / Math.max(20, p.v) * 1.6, -1, 1);
      return [st, false, p.nitro > (r.police === 'wait' && p.s > T.stop - 1700 ? .95 : .3) && Math.abs(T.curve(f)) < .004];
    };
    return r;
  }
  root.Racing = { POINTS, KICK, SHAPES, UPGRADES, PRICES, COP_TOP, tune, TOKEN, BRIBE, DS, STEP, HW, TRACKS, CARS, build, Race, rng, clamp, mix };
})(typeof module === 'object' ? module.exports : window);
