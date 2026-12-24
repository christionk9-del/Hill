// Drives every track in every car. Run: node test/race.test.js
const { Racing } = require('../race.js'), assert = require('assert');
for (const t of Racing.TRACKS) {
  const T = Racing.build(t); assert(Math.max(...T.k.map(Math.abs)) < 1 / 100, t.name + ' has a corner that is too tight');
  for (const c of Racing.CARS) {
    const run = (drive, seed) => { const r = Racing.Race(t, c, seed), n = {}; while (r.state === 'race' && r.t < 150) { r.step(...drive(r)); r.events.forEach(e => n[e.type] = (n[e.type] || 0) + 1); assert(Number.isFinite(r.p.s + r.p.y + r.p.d)); } return [r, n]; };
    const out = [1, 2, 3].map(s => run(r => r.auto(), s));
    out.forEach(([r, n]) => { assert.equal(r.state, 'done', t.name + ' not finished'); assert(!n.fell, t.name + ': fell short of the jump'); });
    const [idle] = run(() => [0, false, false], 1); assert.equal(idle.state, 'done', 'no steering should still get there');
    console.log(t.name, T.len + 'm', c.name, out.map(([r]) => `P${r.place} ${r.time.toFixed(1)}s air ${r.bestAir.toFixed(1)}`).join(' | '), '| no steering: P' + idle.place, idle.time.toFixed(1), JSON.stringify(out[0][1]));
  }
}
console.log('ok');
