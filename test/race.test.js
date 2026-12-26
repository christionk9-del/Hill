// Drives every track in every car, paying and refusing the police. Run: node test/race.test.js
const { Racing } = require('../race.js'), assert = require('assert');
const only = process.argv[2]; assert(!only || Racing.TRACKS.some(t => t.id === only), 'unknown track ' + only);
for (const t of Racing.TRACKS) {
  if (only && t.id !== only) continue;
  const T = Racing.build(t); assert(Math.max(...T.k.map(Math.abs)) < 1 / 95, t.name + ' has a corner that is too tight');
  let near = 1e9; for (let i = 0; i < T.n; i += 8) for (let j = i + 130; j < T.n; j += 8) near = Math.min(near, Math.hypot(T.x[i] - T.x[j], T.z[i] - T.z[j]));
  assert(near > 200, `${t.name} nearly crosses itself: ${near}`); if (t.id === 'coast') assert(Math.min(...T.y) > 7, 'coast road dips to the sea');
  console.log(`${t.name}: ${T.len} m, ${T.gates.length} walls, ${T.ramps.length} ramps, ${T.gaps.length} bridges, police at ${(T.stop / T.finish * 100).toFixed(0)}%, height ${Math.min(...T.y).toFixed(0)}..${Math.max(...T.y).toFixed(0)}`);
  assert(T.gates.length >= 6 && Math.abs(T.stop / T.finish - .5) < .12);
  for (const gold of [false, true]) { // each hoop gives its kick of speed, and the kick wears off
    const at = T.tokens.findIndex(k => !!k.gold === gold), go = taken => { const r = Racing.Race(t, Racing.CARS[0], 1), v = [], k = r.T.tokens[at]; k.got = taken; r.t = 1; r.traffic.length = 0; r.T.gates.length = 0; Object.assign(r.p, { s: k.s - 6, d: k.d, v: 60 }); r.p.y = r.T.at(r.T.y, r.p.s); for (let i = 0; i < 960; i++) { r.step(0, false, false); v.push(r.p.v); } return v; }, a = go(false), b = go(true), up = Math.max(...a.map((v, i) => v - b[i]).slice(0, 220));
    assert(gold ? up > 8 && up < 16 : up > 2 && up < 6, `${gold ? 'gold' : 'plain'} hoop kick was ${up}`); }
  { const r = Racing.Race(t, Racing.CARS[0], 1); while (r.state === 'race' && r.t < 400) r.step(0, false, false); assert.equal(r.state, 'done', 'even without steering the race can be finished'); console.log(` no steering: P${r.place} ${r.time.toFixed(0)}s, walls hit ${r.walls}, PITs ${r.pits}`); }
  for (const [c, pay] of [...Racing.CARS.flatMap(c => [[c, true], [c, false]]), ...[2, 3, 5].map(e => [Object.assign(Racing.tune(Racing.CARS[0], { engine: e, armour: e }), { name: 'Stiletto engine ' + e }), false])]) {
    const res = [1, 2, 3, 4, 5, 6].map(seed => { const r = Racing.Race(t, c, seed), n = {}; let had = 0; while (r.state === 'race' && r.t < 300) { if (r.police === 'offer') { had = r.tokens(); if (!r.choose(pay)) r.choose(false); assert(!pay || had < Racing.BRIBE || r.p.nitro === 0); } r.step(...r.auto()); r.events.forEach(e => n[e.type] = (n[e.type] || 0) + 1); assert(Number.isFinite(r.p.s + r.p.y + r.p.d + r.cops.reduce((a, q) => a + q.s + q.d, 0))); } assert.equal(r.state, 'done'); if (r.police === 'paid') assert.equal(r.pits, 0); return [r, n, had]; });
    const sum = k => res.reduce((a, q) => a + (q[1][k] || 0), 0);
    if (c.level === 5) assert(sum('escaped') >= 5, 'a fully tuned car should outrun the police');
    if (!c.level) assert(sum('escaped') < 3, 'a stock car should not outrun the police');
    console.log(` ${c.name} ${pay ? 'pays ' : 'runs '}`, res.map(([r]) => `P${r.place} ${r.time.toFixed(0)}s`).join(' '), '| tokens at stop', res.map(q => q[2]).join(''), '| points place', res.map(q => q[0].board().findIndex(b => b.you) + 1).join(''), res[0][0].board().map(b => b.name + ' ' + b.score).join(', '), '| air', Math.max(...res.map(q => q[0].bestAir)).toFixed(1), ...['pit', 'dodge', 'pitwarn', 'escaped', 'takedown', 'copcrash', 'wall', 'thread', 'ring', 'fell', 'wreck'].map(k => k + ' ' + sum(k)));
  }
}
console.log('ok');
