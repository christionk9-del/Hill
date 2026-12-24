// Plays every level with a simple bot. Run: node test/levels.test.js
const { Sim } = require('../sim.js'), assert = require('assert');
const wrap = a => Math.atan2(Math.sin(a), Math.cos(a));
// Seconds until touchdown and the road angle there, on the current arc.
function ahead(s) {
  let x = s.x, y = s.y, vy = s.vy, t = 0;
  while (t < 8) { t += .02; vy -= Sim.G * .02; x += s.vx * .02; y += vy * .02; const h = s.T.h(x); if (h !== null && y <= h) return [t, s.T.slope(x)]; }
  return [t, 0];
}
function play(level, car, flip, human = 0) {
  const s = Sim.Run(level, car); let hold = true, n = 0, goal = 0;
  while (s.t < 90 && s.state !== 'lost' && s.after < 3) {
    if (n++ % (human || 2) === 0) {
      if (!s.air) { hold = true; goal = null; }
      else {
        const [t, th] = ahead(s);
        if (goal === null) goal = flip && t > (6.3 - s.a + th) / car.spin + .35 ? th + 6.283 : th;
        hold = s.a + s.w * .1 < goal;
      }
    }
    s.step(hold);
  }
  return s;
}
let bad = 0;
Sim.LEVELS.forEach((l, i) => {
  const row = Sim.CARS.map((c, j) => {
    const a = play(l, c, false), b = play(l, c, true, 12);
    if (a.state !== 'won' && b.state !== 'won') bad++;
    const f = s => s.state === 'won' ? s.stars().map(Number).join('') + ' $' + s.coins + ' ' + s.t.toFixed(0) + 's f' + s.fuel.toFixed(0) : s.why + '@' + s.x.toFixed(0);
    return f(a) + ' | ' + f(b);
  });
  console.log(`${i + 1} ${l.name}\n   ` + row.join('\n   '));
  const idle = Sim.Run(l, Sim.CARS[0]); while (idle.state === 'play' && idle.t < 60) idle.step(true);
  console.log('   gas held throughout:', idle.state, idle.why);
});
assert.equal(bad, 0, bad + ' level/car pairs cannot be finished');
console.log('ok: every level can be finished in every vehicle');
