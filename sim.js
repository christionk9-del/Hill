// Pure game rules: vehicles, levels and physics. No rendering, so it also runs in Node for tests.
(function (root) {
  const G = 14, STEP = 1 / 120;

  // m = mass (heavier loses less speed on impact), pow = acceleration, top = top speed (m/s),
  // fuel = seconds of gas, spin = air rotation speed. Outlines are side views in metres, nose to the right.
  const CARS = [
    { id: 'pip', name: 'Pip', price: 0, color: 0xf2c230, m: 1, pow: 12, top: 31, fuel: 20, spin: 4.4, w: 1.9, wr: .42, wx: [-1.25, 1.25],
      body: [[-2, .45], [2, .45], [2.05, .95], [1.1, 1.2], [-2, 1.25]], cabin: [[-1.95, 1.2], [1.05, 1.2], [.45, 1.85], [-1.7, 1.9]] },
    { id: 'viper', name: 'Sting', price: 400, color: 0xe5322d, m: 1.1, pow: 15, top: 35, fuel: 19, spin: 4.9, w: 2.1, wr: .42, wx: [-1.4, 1.45], spoiler: 1,
      body: [[-2.3, .35], [2.4, .35], [2.45, .6], [1.1, .95], [-2.3, 1.1]], cabin: [[-1.6, 1.02], [1.0, .95], [.1, 1.45], [-.9, 1.48]] },
    { id: 'mudd', name: 'Mudlark', price: 900, color: 0x2f8f5b, m: 1.9, pow: 14, top: 33, fuel: 22, spin: 4.3, w: 2.2, wr: .72, wx: [-1.45, 1.45],
      body: [[-2.3, .85], [2.3, .85], [2.3, 1.5], [.95, 1.65], [-2.3, 1.6]], cabin: [[-.75, 1.6], [1.0, 1.6], [.6, 2.4], [-.7, 2.45]] },
    { id: 'jetta', name: 'Needle', price: 1600, color: 0x2457d6, m: 1, pow: 19, top: 39, fuel: 18, spin: 5.6, w: 1.5, wr: .5, wx: [-1.6, 1.7], spoiler: 1, open: 1,
      body: [[-2.4, .3], [2.9, .3], [2.9, .45], [.6, .85], [-2.4, 1]], cabin: [[-.7, .85], [.4, .8], [0, 1.15], [-.6, 1.25]] },
    { id: 'haul', name: 'Hauler', price: 2400, color: 0xf07a1c, m: 4, pow: 14, top: 34, fuel: 23, spin: 4, w: 2.5, wr: .7, wx: [-2, -.6, 2],
      body: [[-3, .8], [2.9, .8], [2.9, 1.5], [1.1, 1.6], [1, 2.5], [-3.2, 2.7]], cabin: [[1.15, 1.5], [2.8, 1.5], [2.5, 2.7], [1.15, 2.8]] },
    { id: 'tank', name: 'Boulder', price: 3600, color: 0x6d7a3a, m: 8, pow: 15, top: 33, fuel: 24, spin: 3.9, w: 2.8, wr: .45, wx: [-2.1, -1.05, 0, 1.05, 2.1], tank: 1,
      body: [[-2.7, .7], [2.6, .7], [3, 1.15], [2.2, 1.55], [-2.8, 1.55]], cabin: [[-1.4, 1.55], [1, 1.55], [.7, 2.3], [-1.2, 2.3]] }
  ];

  // Obstacles: l = half length, h = height, m = mass, pay = coins
  const THINGS = {
    cones: { l: 2, h: 1, m: .1, pay: 4 }, crates: { l: 1.8, h: 3, m: .8, pay: 10 }, barrels: { l: 1.8, h: 2.2, m: .6, pay: 8 },
    car: { l: 2.2, h: 1.6, m: 1.4, pay: 15 }, bus: { l: 4.5, h: 3.1, m: 2.6, pay: 30 }, wall: { l: .6, h: 4, m: 1.8, pay: 20 },
    tnt: { l: 1.2, h: 1.6, m: 0, pay: 12, boost: 9 }, pins: { l: 4, h: 2.4, m: .4, pay: 25 }
  };

  // Track pieces: f flat, d eased hill, r ramp, g gap (height change measured from the lip), l landing slope.
  // Obstacles follow as 'type@metres into the piece'.
  const S = [['f', 16], ['d', 50, -14]];
  const END = [['f', 45, 'crates@8'], ['F', 95, 'pins@25']];
  const LEVELS = [
    { name: 'First hop', theme: 0, t: [...S, ['f', 40, 'cones@15', 'crates@30'], ['r', 18, 4], ['g', 26, -3], ['l', 30, -6], ['f', 50, 'crates@20', 'barrels@35'], ...END] },
    { name: 'Rush hour', theme: 0, t: [...S, ['f', 60, 'car@15', 'car@32', 'cones@45'], ['r', 20, 5], ['g', 34, -4], ['l', 34, -8], ['f', 50, 'car@25', 'barrels@40'], ...END] },
    { name: 'Double tap', theme: 0, t: [...S, ['f', 30, 'barrels@15'], ['r', 18, 4], ['g', 28, -3], ['l', 34, -7], ['f', 45, 'crates@25'], ['r', 20, 6], ['g', 36, -5], ['l', 36, -9], ['f', 25, 'car@14'], ...END] },
    { name: 'Bus stop', theme: 0, t: [...S, ['f', 60, 'tnt@12', 'bus@38'], ['f', 20], ['r', 22, 7], ['g', 42, -6], ['l', 40, -12], ['f', 50, 'bus@24'], ...END] },
    { name: 'Red canyon', theme: 1, t: [['f', 16], ['d', 60, -20], ['f', 25, 'barrels@14'], ['r', 24, 8], ['g', 40, -8], ['l', 46, -14], ['f', 60, 'crates@20', 'crates@28', 'wall@48'], ...END] },
    { name: 'Camel humps', theme: 1, t: [...S, ['f', 20, 'cones@10'], ['d', 24, 5], ['d', 30, -7], ['d', 24, 5], ['d', 34, -9], ['f', 25, 'barrels@12'], ['r', 20, 6], ['g', 40, -5], ['l', 42, -11], ['f', 40, 'car@22'], ...END] },
    { name: 'Powder keg', theme: 1, t: [...S, ['f', 60, 'tnt@14', 'wall@30', 'wall@44'], ['r', 22, 7], ['g', 32, -7], ['l', 42, -12], ['f', 60, 'tnt@20', 'crates@30', 'barrels@40', 'bus@52'], ...END] },
    { name: 'Island hopper', theme: 1, t: [...S, ['f', 24], ['r', 18, 5], ['g', 32, -4], ['l', 38, -8], ['f', 34, 'crates@20'], ['r', 18, 5], ['g', 34, -4], ['l', 38, -8], ['f', 34, 'barrels@20'], ['r', 20, 6], ['g', 40, -5], ['l', 40, -10], ['f', 20], ...END] },
    { name: 'Snow drop', theme: 2, t: [['f', 16], ['d', 80, -30], ['f', 24, 'cones@12'], ['r', 26, 9], ['g', 60, -14], ['l', 60, -22], ['f', 60, 'wall@25', 'bus@42'], ...END] },
    { name: 'Depot run', theme: 2, t: [...S, ['f', 90, 'car@14', 'bus@34', 'tnt@50', 'bus@66'], ['f', 24], ['r', 22, 7], ['g', 36, -7], ['l', 40, -12], ['f', 80, 'car@20', 'wall@36', 'bus@54', 'crates@70'], ...END] },
    { name: 'Twin peaks', theme: 2, t: [['f', 16], ['d', 60, -20], ['f', 30, 'tnt@14'], ['r', 24, 9], ['g', 56, -8], ['l', 50, -18], ['f', 50, 'wall@24', 'tnt@36'], ['r', 24, 9], ['g', 54, -9], ['l', 50, -18], ['f', 30], ...END] },
    { name: 'The big one', theme: 2, t: [['f', 16], ['d', 90, -36], ['f', 40, 'tnt@20'], ['r', 28, 12], ['g', 96, -18], ['l', 70, -26], ['f', 70, 'bus@22', 'wall@38', 'bus@54'], ['d', 40, -10], ['f', 20, 'tnt@10'], ['r', 22, 8], ['g', 60, -8], ['l', 46, -14], ['f', 30, 'wall@20'], ...END] }
  ];

  function build(level) {
    const pts = [], things = [], coins = [], ramps = [];
    let x = 0, y = 0, finish = 0, minY = 0;
    pts.push({ x: 0, y: 0, gap: false });
    level.t.forEach(([k, len, ...rest]) => {
      const dh = typeof rest[0] === 'number' ? rest.shift() : 0, y0 = y, x0 = x;
      if (k === 'F') finish = x;
      for (let i = 1; i <= len; i++) {
        const t = i / len;
        const e = k === 'd' ? (1 - Math.cos(Math.PI * t)) / 2 : k === 'r' ? t * t : k === 'l' ? 1 - (1 - t) * (1 - t) : t;
        y = y0 + dh * e;
        pts.push({ x: x0 + i, y, gap: k === 'g' });
      }
      x = x0 + len;
      if (k === 'g') {
        // Coins mark the ideal arc: launched at the ramp angle, landing a little past the gap.
        const p = pts[x0 - 1], a = Math.atan2(y0 - p.y, 1), R = len + 10;
        const v2 = G * R * R / (2 * Math.cos(a) ** 2 * (R * Math.tan(a) - (dh - 2)));
        for (let i = 1; i <= 6; i++) {
          const d = len * i / 6.5;
          coins.push({ x: x0 + d, y: y0 + 1 + d * Math.tan(a) - G * d * d / (2 * v2 * Math.cos(a) ** 2) });
        }
        ramps.push(x0);
      }
      rest.forEach(s => { const [type, at] = s.split('@'); things.push({ type, x: x0 + +at, id: things.length }); });
      minY = Math.min(minY, y);
    });
    const T = { pts, things, coins, ramps, finish, length: x, water: minY - 11 };
    // Height of the road at x, or null over a gap.
    T.h = X => {
      const i = Math.floor(X), a = pts[i], b = pts[i + 1];
      if (!a || !b || b.gap) return null;
      return a.y + (b.y - a.y) * (X - i);
    };
    T.slope = X => {
      const i = Math.floor(X), b = pts[i + 1];
      if (!pts[i] || !b || b.gap) return 0;
      return Math.atan2(b.y - pts[i].y, 1);
    };
    T.things.forEach(o => { o.y = T.h(o.x); });
    return T;
  }

  const wrap = a => Math.atan2(Math.sin(a), Math.cos(a));

  // One run. Call step(hold) at a fixed STEP; read events after each call.
  function Run(level, car) {
    const T = build(level);
    const s = { T, car, x: 8, y: T.h(8), vx: 0, vy: 0, v: 0, a: 0, w: 0, air: false, airT: 0, turn: 0, fuel: car.fuel,
      state: 'play', started: false, stall: 0, coins: 0, flips: 0, clean: 0, smashed: 0, total: T.things.filter(o => o.x < T.finish).length,
      best: 0, after: 0, t: 0, why: '', events: [] };
    const emit = (type, d) => s.events.push(Object.assign({ type }, d));
    const lose = why => { if (s.state === 'play') { s.state = 'lost'; s.why = why; emit('lost', { why }); } };

    s.step = hold => {
      s.events = [];
      if (s.state === 'lost') return;
      s.t += STEP;
      const won = s.state === 'won';
      if (won) { hold = false; s.after += STEP; }
      if (hold) s.started = true;

      if (!s.air) {
        const th = T.slope(s.x);
        let acc = -G * Math.sin(th) * .8 - s.v * .035;
        if (hold && s.fuel > 0) {
          s.fuel = Math.max(0, s.fuel - STEP);
          acc += car.pow * Math.max(0, 1 - s.v / car.top);
        }
        if (!s.started) acc = 0;
        if (won) acc = -Math.min(24, s.v / STEP);
        s.v += acc * STEP;
        if (s.x < 6 && s.v < 0) s.v = 0;
        s.vx = s.v * Math.cos(th); s.vy = s.v * Math.sin(th);
        const nx = s.x + s.vx * STEP, fy = s.y + s.vy * STEP - G * STEP * STEP, g = T.h(nx);
        s.x = nx;
        // Leave the road at a lip, or when a crest falls away faster than gravity pulls.
        if (g === null || (s.v > 14 && fy - g > .006)) {
          s.air = true; s.airT = 0; s.turn = 0; s.y = fy;
          s.w = Math.max(-.3, Math.min(.5, s.w)); emit('jump');
        } else {
          s.y = g;
          const d = wrap(T.slope(nx) - s.a);
          s.w = d * 14; s.a += d * Math.min(1, STEP * 14);
        }
      } else {
        s.airT += STEP;
        const px = s.x;
        s.vy -= G * STEP; s.x += s.vx * STEP; s.y += s.vy * STEP;
        const target = hold ? car.spin : -.75;
        s.w += Math.max(-14 * STEP, Math.min(14 * STEP, target - s.w));
        s.a += s.w * STEP; s.turn += s.w * STEP;
        const g = T.h(s.x);
        if (g !== null && s.y <= g) {
          if (T.h(px) === null && g - s.y > 1.3) { emit('wall'); lose('Came up short'); if (won) s.y = g; return; }
          const th = T.slope(s.x), off = Math.abs(wrap(s.a - th));
          const n = Math.round((Math.abs(s.turn) + .5) / (Math.PI * 2) - .12);
          s.y = g;
          if (off > 1.05 && !won) { lose('Bad landing'); return; }
          s.v = s.vx * Math.cos(th) + s.vy * Math.sin(th);
          const perfect = off < .2 && s.airT > .7;
          if (perfect) s.clean++;
          s.v *= perfect ? 1.06 : 1 - off * .22;
          s.air = false; s.a = th + wrap(s.a - th); s.w = 0;
          if (n > 0 && s.airT > .7) { s.flips += n; s.coins += 40 * n; emit('flip', { n }); }
          else if (perfect) { s.coins += 10; emit('perfect'); }
          s.best = Math.max(s.best, s.airT);
          emit('land', { hard: -s.vy, airT: s.airT });
        } else if (s.y < T.water) { emit('splash'); lose('Missed the road'); return; }
      }

      for (const o of T.things) {
        const k = THINGS[o.type];
        if (o.hit || Math.abs(o.x - s.x) > k.l + 2 || s.y > o.y + k.h) continue;
        o.hit = true; s.coins += k.pay; if (o.x < T.finish) s.smashed++;
        emit('smash', { o, speed: s.vx, pay: k.pay });
        const f = car.m / (car.m + k.m * .3);
        s.v = s.v * f + (k.boost || 0); s.vx = s.vx * f + (k.boost || 0);
      }
      for (const c of T.coins) if (!c.got && Math.hypot(c.x - s.x, c.y - s.y - 1) < 3.6) { c.got = true; s.coins += 5; emit('coin', { c }); }

      if (!won && s.x >= T.finish) { s.state = 'won'; s.coins += 50; emit('won'); }
      if (s.started && !won && !s.air && Math.abs(s.v) < 1 && (hold || s.fuel <= 0)) {
        s.stall += STEP; if (s.stall > 1.6) lose(s.fuel <= 0 ? 'Out of fuel' : 'Stuck');
      } else if (s.v > 1) s.stall = 0;
    };
    // Finish, make a clean landing, land a flip.
    s.stars = () => [s.state === 'won', s.state === 'won' && s.clean > 0, s.state === 'won' && s.flips > 0];
    return s;
  }

  root.Sim = { G, STEP, CARS, THINGS, LEVELS, build, Run };
})(typeof module === 'object' ? module.exports : window);
