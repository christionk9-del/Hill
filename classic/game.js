{
const { CARS, THINGS, LEVELS, STEP, G, build, Run } = Sim;
const $ = id => document.getElementById(id);
const calm = matchMedia('(prefers-reduced-motion:reduce)').matches;
const rnd = (a, b) => a + Math.random() * (b - a);

/* ---------- Saved progress ---------- */
const KEY = 'big-air-smash-1';
const save = { coins: 0, owned: ['pip'], car: 'pip', stars: {}, open: 1, mute: false };
try { Object.assign(save, JSON.parse(localStorage.getItem(KEY)) || {}); } catch (e) {}
const store = () => { try { localStorage.setItem(KEY, JSON.stringify(save)); } catch (e) {} };

/* ---------- Scene ---------- */
const THEMES = [
  { sky: ['#1c9fc4', '#8fdcdf', '#bfe6dc'], fog: 0xbfe6dc, water: 0x1597ad, road: 0x474458, kerb: 0xe8322c, side: 0xf2ead9, sun: 0xfff0d0, amb: 0xbfe6ff, gnd: 0xd9c08a, kind: 'city' },
  { sky: ['#2b7fa8', '#f4b56a', '#f0bd84'], fog: 0xf0bd84, water: 0xc56a3a, road: 0x5a3f45, kerb: 0xf6d33c, side: 0xe08a4e, sun: 0xffe0b0, amb: 0xffd9b8, gnd: 0xa84f2e, kind: 'canyon' },
  { sky: ['#2a3f8f', '#7c8fdc', '#c3c0ea'], fog: 0xc3c0ea, water: 0x5c86c9, road: 0x3d4470, kerb: 0xff5a4d, side: 0xf4f7ff, sun: 0xffe6e0, amb: 0xc9d4ff, gnd: 0x7f93cf, kind: 'snow' }
];
const renderer = new THREE.WebGLRenderer({ canvas: $('view'), antialias: true });
renderer.setPixelRatio(Math.min(devicePixelRatio, 2));
renderer.outputEncoding = THREE.sRGBEncoding;
renderer.shadowMap.enabled = true;
const scene = new THREE.Scene(), cam = new THREE.PerspectiveCamera(55, 1, .5, 900);
const hemi = new THREE.HemisphereLight(0xffffff, 0x888888, .95), sun = new THREE.DirectionalLight(0xffffff, 1.15);
sun.castShadow = true; sun.shadow.mapSize.set(1024, 1024);
Object.assign(sun.shadow.camera, { left: -30, right: 45, top: 35, bottom: -35, near: 1, far: 140 });
scene.add(hemi, sun, sun.target);

// Colours are written as sRGB; lighting works in linear space.
const lin = c => new THREE.Color(c).convertSRGBToLinear();
const mats = {};
const mat = (c, flat) => mats[c + (flat || '')] || (mats[c + (flat || '')] = flat
  ? new THREE.MeshStandardMaterial({ color: lin(c), flatShading: true, roughness: 1 }) : new THREE.MeshLambertMaterial({ color: lin(c) }));
const BOX = new THREE.BoxGeometry(1, 1, 1), CYL = new THREE.CylinderGeometry(.5, .5, 1, 14), BALL = new THREE.IcosahedronGeometry(.5, 1);
const CONE = new THREE.CylinderGeometry(.06, .5, 1, 10), PIN = new THREE.CylinderGeometry(.22, .4, 1, 10);
function mesh(geo, c, sx, sy, sz, x, y, z) {
  const m = new THREE.Mesh(geo, mat(c)); m.scale.set(sx, sy, sz); m.position.set(x, y, z); m.castShadow = true; return m;
}

/* ---------- Vehicles ---------- */
function profile(pts, w, c, bevel = .1) {
  const s = new THREE.Shape(); pts.forEach(([x, y], i) => i ? s.lineTo(x, y) : s.moveTo(x, y));
  const g = new THREE.ExtrudeGeometry(s, { depth: w - bevel * 2, bevelEnabled: true, bevelSize: bevel, bevelThickness: bevel, bevelSegments: 2 });
  g.translate(0, 0, -(w - bevel * 2) / 2);
  const m = new THREE.Mesh(g, mat(c)); m.castShadow = true; return m;
}
function makeCar(k) {
  const g = new THREE.Group(), w = k.w, xs = k.body.map(p => p[0]), nose = Math.max(...xs), tail = Math.min(...xs);
  const low = k.body[0][1], glass = 0x23303f;
  g.add(profile(k.body, w, k.color));
  if (k.tank) {
    g.add(profile(k.cabin, w * .62, 0x7f8d47));
    const b = mesh(CYL, 0x4c5629, .34, 3.4, .34, 2.4, 2, 0); b.rotation.z = Math.PI / 2; g.add(b);
    for (const z of [-1, 1]) g.add(mesh(BOX, 0x2b2b2b, 5.4, .75, .6, 0, .45, z * (w / 2 - .1)));
  } else {
    g.add(profile(k.cabin, w * .84, k.open ? 0xffffff : glass, .06));
    if (!k.open) { // roof panel in body colour over the glass
      const top = [...k.cabin].sort((a, b) => b[1] - a[1]).slice(0, 2), x0 = Math.min(top[0][0], top[1][0]), x1 = Math.max(top[0][0], top[1][0]);
      const r = mesh(BOX, k.color, x1 - x0 + .25, .1, w * .8, (x0 + x1) / 2, Math.max(top[0][1], top[1][1]) + .08, 0); g.add(r);
    }
    for (const z of [-1, 1]) {
      g.add(mesh(BOX, 0xfff6cf, .12, .2, .38, nose + .07, low + .35, z * w * .33));
      g.add(mesh(BOX, 0xb3120c, .12, .2, .38, tail - .07, low + .45, z * w * .33));
    }
    g.add(mesh(BOX, 0x2a2a33, .2, .2, w * .9, nose + .08, low + .05, 0));
    if (!k.open) g.add(mesh(BOX, 0xffffff, 1.3, .03, .42, nose - .95, k.body[3][1] + .02, 0));
  }
  if (k.spoiler) {
    g.add(mesh(BOX, 0x22222b, .5, .08, w * 1.02, tail + .2, 1.6, 0));
    for (const z of [-.6, .6]) g.add(mesh(BOX, 0x22222b, .12, .55, .1, tail + .25, 1.32, z));
  }
  g.wheels = [];
  for (const x of k.wx) for (const z of [-1, 1]) {
    const p = new THREE.Group(); p.position.set(x, k.wr, z * (w / 2 - (k.open ? -.15 : .02)));
    const t = mesh(CYL, 0x1d1d24, k.wr * 2, .38, k.wr * 2, 0, 0, 0), h = mesh(CYL, 0xd9dbe3, k.wr * 1.1, .42, k.wr * 1.1, 0, 0, 0);
    t.rotation.x = h.rotation.x = Math.PI / 2;
    p.add(t, h, mesh(BOX, 0x6b6f7d, k.wr * .9, .12, .44, 0, 0, 0)); g.add(p); g.wheels.push(p);
  }
  return g;
}

/* ---------- Obstacles: lists of loose pieces [mesh, x, y, z] ---------- */
function pieces(type) {
  const out = [], add = (m, x, y, z) => { m.position.set(x, y, z); out.push(m); };
  const box = (c, x, y, z, a, b, d) => add(mesh(BOX, c, a, b, d, 0, 0, 0), x, y, z);
  if (type === 'cones') for (let i = 0; i < 6; i++) add(mesh(CONE, 0xff6a13, .75, 1, .75, 0, 0, 0), i % 2 * 1.6 - .8, .5, (i - 2.5) * 1.25);
  if (type === 'crates') for (let y = 0; y < 3; y++) for (let z = 0; z < 4 - y; z++) box((y + z) % 2 ? 0xc98a45 : 0xdca15a, 0, .55 + y * 1.1, (z - (3 - y) / 2) * 1.2, 1.1, 1.08, 1.1);
  if (type === 'barrels') for (let y = 0; y < 2; y++) for (let z = 0; z < 5 - y; z++) add(mesh(CYL, (y + z) % 2 ? 0x2a6fd6 : 0xf5f5f5, .95, 1.1, .95, 0, 0, 0), 0, .55 + y * 1.1, (z - (4 - y) / 2) * 1.2);
  if (type === 'car') {
    const c = [0x4aa3df, 0xeeeeee, 0x8a4fc0, 0x40b36b][Math.floor(Math.random() * 4)];
    box(c, 0, .8, .2, 1.9, .75, 4.2); box(0x23303f, 0, 1.45, .3, 1.6, .6, 2.1); box(c, 0, 1.8, .3, 1.5, .1, 1.8);
    for (const x of [-.85, .85]) for (const z of [-1.2, 1.5]) { const m = mesh(CYL, 0x1d1d24, .8, .3, .8, 0, 0, 0); m.rotation.z = Math.PI / 2; add(m, x, .4, z); }
  }
  if (type === 'bus') {
    for (let i = 0; i < 3; i++) { box(0xffb81c, (i - 1) * 2.8, .95, 0, 2.75, 1.1, 2.5); box(0x23303f, (i - 1) * 2.8, 1.95, 0, 2.7, .9, 2.4); box(0xffb81c, (i - 1) * 2.8, 2.65, 0, 2.75, .5, 2.5); }
    for (const x of [-2.7, 2.7]) for (const z of [-1.15, 1.15]) { const m = mesh(CYL, 0x1d1d24, 1, .35, 1, 0, 0, 0); m.rotation.x = Math.PI / 2; add(m, x, .5, z); }
  }
  if (type === 'wall') for (let y = 0; y < 5; y++) for (let z = 0; z < 5 - y % 2; z++) box([0xb5482f, 0xc95a3d, 0xa33d27][(y * 2 + z) % 3], 0, .4 + y * .8, (z - (4 - y % 2) / 2) * 1.5, .8, .77, 1.46);
  if (type === 'tnt') for (const z of [-2, 0, 2]) { box(0xe8322c, 0, .7, z, 1.3, 1.3, 1.3); box(0xffffff, 0, .7, z, 1.34, .4, 1.34); }
  if (type === 'pins') for (let r = 0; r < 4; r++) for (let i = 0; i <= r; i++) { add(mesh(PIN, 0xffffff, 1.2, 2, 1.2, 0, 0, 0), r * 1.6 - 2.6, 1, (i - r / 2) * 1.7); add(mesh(BALL, 0xe8322c, .65, .65, .65, 0, 0, 0), r * 1.6 - 2.6, 2.2, (i - r / 2) * 1.7); }
  return out;
}

/* ---------- Building a level's world ---------- */
let world = null, run = null, car = null, carDef = CARS[0], theme = THEMES[0], loose = [];
const W = 5;
function ribbon(T, th) {
  const pos = [], col = [], idx = [];
  const C = c => { const k = lin(c); return [k.r, k.g, k.b]; };
  const road = C(th.road), side = C(th.side), kerb = C(th.kerb), white = [1, 1, 1], dash = C(0xffffff);
  const quad = (a, b, c, d, k) => { const n = pos.length / 3; pos.push(...a, ...b, ...c, ...d); for (let i = 0; i < 4; i++) col.push(...k); idx.push(n, n + 1, n + 2, n, n + 2, n + 3); };
  for (let i = 0; i < T.pts.length - 1; i++) {
    const a = T.pts[i], b = T.pts[i + 1]; if (b.gap) continue;
    const A = (z, d = 0) => [a.x, a.y - d, z], B = (z, d = 0) => [b.x, b.y - d, z], K = i >> 1 & 1 ? kerb : white;
    // The metre after a gap starts from the gap's end height.
    quad(A(W - .7), B(W - .7), B(-W + .7), A(-W + .7), road);
    if (i % 8 < 4) quad(A(.14, -.03), B(.14, -.03), B(-.14, -.03), A(-.14, -.03), dash);
    quad(A(W), B(W), B(W - .7), A(W - .7), K); quad(A(-W + .7), B(-W + .7), B(-W), A(-W), K);
    quad(A(W, 1.6), B(W, 1.6), B(W), A(W), side); quad(A(-W), B(-W), B(-W, 1.6), A(-W, 1.6), side);
    quad(A(-W, 1.6), B(-W, 1.6), B(W, 1.6), A(W, 1.6), side);
    if (i === 0 || a.gap) quad(A(-W, 1.6), A(W, 1.6), A(W), A(-W), side);
    if (T.pts[i + 2] && T.pts[i + 2].gap || i === T.pts.length - 2) quad(B(W, 1.6), B(-W, 1.6), B(-W), B(W), side);
  }
  const g = new THREE.BufferGeometry();
  g.setAttribute('position', new THREE.Float32BufferAttribute(pos, 3)); g.setAttribute('color', new THREE.Float32BufferAttribute(col, 3));
  g.setIndex(idx); g.computeVertexNormals();
  const m = new THREE.Mesh(g, new THREE.MeshLambertMaterial({ vertexColors: true, side: THREE.DoubleSide })); m.receiveShadow = true; m.own = true; return m;
}
function skyTexture(cols) {
  const c = document.createElement('canvas'); c.width = 4; c.height = 256;
  const x = c.getContext('2d'), g = x.createLinearGradient(0, 0, 0, 256);
  g.addColorStop(0, cols[0]); g.addColorStop(.16, cols[1]); g.addColorStop(.27, cols[2]); g.addColorStop(1, cols[2]);
  x.fillStyle = g; x.fillRect(0, 0, 4, 256); const t = new THREE.CanvasTexture(c); t.encoding = THREE.sRGBEncoding; return t;
}
THEMES.forEach(t => t.tex = skyTexture(t.sky));

function scenery(T, th, g) {
  const sea = T.water, list = [];
  for (let x = -60; x < T.length + 320; x += 15) for (const s of [-1, 1]) {
    if (s > 0 && Math.random() < .5) continue; // keep the camera side open
    list.push([x + rnd(-6, 6), s < 0 ? -rnd(20, 90) : rnd(38, 110)]);
  }
  const put = (geo, c, sx, sy, sz, x, y, z, flat) => { const m = new THREE.Mesh(geo, mat(c, flat)); m.scale.set(sx, sy, sz); m.position.set(x, y, z); g.add(m); return m; };
  for (const [x, z] of list) {
    const top = Math.max(0, (T.pts[Math.max(0, Math.min(T.pts.length - 1, Math.round(x)))].y - sea)), near = Math.abs(z) < 45;
    if (th.kind === 'city') {
      if (Math.random() < .55) {
        const w = rnd(9, 16), h = top * .5 + rnd(6, near ? 16 : 46), c = [0xf7efe0, 0xf28d6b, 0xf6cf65, 0x7cc7c0, 0xe9e4f0][Math.floor(rnd(0, 5))];
        put(BOX, 0xd9c08a, w + 10, 3, w + 10, x, sea + .6, z); put(BOX, c, w, h, w, x, sea + h / 2, z);
        put(BOX, 0xffffff, w + 1, .8, w + 1, x, sea + h, z);
        for (let y = 5; y < h - 2; y += 4) put(BOX, 0x31586b, w + .1, 1.5, w * .82, x, sea + y, z), put(BOX, 0x31586b, w * .82, 1.5, w + .1, x, sea + y, z);
      } else {
        const h = rnd(8, 13); put(BALL, 0xe6d3a0, 20, 5, 20, x, sea, z);
        const t = put(CYL, 0x8a5f3c, .9, h, .9, x, sea + h / 2 + 1, z); t.rotation.z = rnd(-.12, .12);
        for (let i = 0; i < 6; i++) { const l = put(BOX, 0x2f9b57, 6, .25, 1.3, x + Math.cos(i * 1.05) * 2.6, sea + h + .9, z + Math.sin(i * 1.05) * 2.6); l.rotation.set(0, -i * 1.05, 0); l.rotateZ(-.35); }
      }
    } else if (th.kind === 'canyon') {
      const h = top * .6 + rnd(8, near ? 16 : 44), w = rnd(10, 24);
      [[1.25, 0, .35], [1.02, .35, .4], [.86, .75, .25]].forEach(([k, a, b], i) => {
        const m = put(ROCK, [0xa8492b, 0xcf6b3b, 0xe89a5a][i], w * k, h * b, w * k, x, sea + h * (a + b / 2), z, 1); m.rotation.y = x;
      });
      if (near && Math.random() < .5) { put(CYL, 0x4e8a4a, 1.1, 7, 1.1, x, sea + h + 3, z); put(CYL, 0x4e8a4a, .8, 3, .8, x + 1.6, sea + h + 4, z); put(BOX, 0x4e8a4a, 1.7, .8, .8, x + .8, sea + h + 2.8, z); }
    } else if (near || z > 0) {
      put(BALL, 0xeef3ff, 24, 8, 24, x, sea, z, 1);
      for (let j = 0; j < 3; j++) { const px = x + rnd(-6, 6), pz = z + rnd(-5, 5), s = rnd(.9, 1.7);
        put(CYL, 0x6b4a3a, .9 * s, 4 * s, .9 * s, px, sea + 4 * s, pz);
        for (let i = 0; i < 3; i++) put(PEAK, i === 2 ? 0xf4f7ff : 0x2f6f78, (6 - i * 1.5) * s, 4 * s, (6 - i * 1.5) * s, px, sea + (6.5 + i * 2.6) * s, pz, 1); }
    } else {
      const h = top * .7 + rnd(30, 70), w = h * rnd(.9, 1.2), r = rnd(0, 6);
      put(PEAK, 0x6f80c4, w, h, w, x, sea + h / 2, z - w * .4, 1).rotation.y = r; put(PEAK, 0xffffff, w * .42, h * .42, w * .42, x, sea + h * .795, z - w * .4, 1).rotation.y = r;
    }
  }
  for (let i = 0; i < 26; i++) { const x = rnd(-60, T.length + 300), y = rnd(26, 60), z = -rnd(60, 220);
    for (let j = 0; j < 3; j++) put(BALL, 0xffffff, rnd(12, 20), rnd(5, 8), rnd(8, 12), x + j * 9 - 9, y + (j === 1 ? 2 : 0), z); }
}
const ROCK = new THREE.CylinderGeometry(.42, .5, 1, 7), PEAK = new THREE.ConeGeometry(.5, 1, 6);

// Scenery is hundreds of static pieces that share few shapes: merge into instances for speed.
function bake(g) {
  const groups = new Map();
  g.children.slice().forEach(m => { const k = m.geometry.uuid + m.material.uuid; (groups.get(k) || groups.set(k, []).get(k)).push(m); });
  const out = new THREE.Group();
  groups.forEach(l => { const im = new THREE.InstancedMesh(l[0].geometry, l[0].material, l.length);
    l.forEach((m, i) => { m.updateMatrix(); im.setMatrixAt(i, m.matrix); }); im.frustumCulled = false; out.add(im); });
  return out;
}

function banner(T) { // chequered finish arch
  const g = new THREE.Group(), y = T.h(T.finish);
  for (const z of [-1, 1]) g.add(mesh(BOX, 0xffffff, .8, 9, .8, T.finish, y + 4.5, z * (W + .6)));
  for (let i = 0; i < 12; i++) for (let j = 0; j < 2; j++) g.add(mesh(BOX, (i + j) % 2 ? 0x1d1a2b : 0xffffff, .5, 1, 1, T.finish, y + 7.5 + j, i - 5.5));
  for (let i = 0; i < 10; i++) for (let j = 0; j < 2; j++) { const m = mesh(BOX, (i + j) % 2 ? 0x1d1a2b : 0xffffff, 1, .04, 1, T.finish + j, y + .04, i - 4.5); m.castShadow = false; g.add(m); }
  return g;
}

function load(i) {
  if (world) { scene.remove(world); world.traverse(o => { if (o.own) { o.geometry.dispose(); o.material.dispose(); } if (o.isInstancedMesh) o.dispose(); }); }
  const L = LEVELS[i]; theme = THEMES[L.theme]; loose = [];
  scene.background = theme.tex; scene.fog = new THREE.Fog(lin(theme.fog), 90, 420);
  hemi.color.copy(lin(theme.amb)); hemi.groundColor.copy(lin(theme.gnd)); sun.color.copy(lin(theme.sun));
  run = Run(L, carDef); const T = run.T;
  world = new THREE.Group(); world.add(ribbon(T, theme));
  const sea = new THREE.Mesh(new THREE.PlaneGeometry(3000, 3000), new THREE.MeshLambertMaterial({ color: lin(theme.water) })); sea.own = true;
  sea.rotation.x = -Math.PI / 2; sea.position.set(T.length / 2, T.water, 0); world.add(sea);
  const far = new THREE.Group(); scenery(T, theme, far);
  for (let x = 6; x < T.length; x += 16) { const h = T.h(x); if (h !== null) { const d = h - T.water - 1.5;
    for (const z of [-3, 3]) { const m = new THREE.Mesh(BOX, mat(theme.side)); m.scale.set(1.2, d, 1.2); m.position.set(x, T.water + d / 2, z); far.add(m); } } }
  // Arrow signs mark each ramp.
  T.ramps.forEach(x => { for (const z of [-1, 1]) { const y = T.pts[x].y; const m = mesh(BOX, theme.kerb, .3, 2.4, 1.2, x - .5, y + 1.4, z * (W + .3)); far.add(m); } });
  world.add(bake(far), banner(T));
  T.things.forEach(o => {
    o.parts = pieces(o.type); const a = T.slope(o.x), g = new THREE.Matrix4().makeRotationZ(a).setPosition(o.x, o.y, 0);
    o.parts.forEach(m => { m.updateMatrix(); m.matrix.premultiply(g); m.matrix.decompose(m.position, m.quaternion, m.scale); m.v = new THREE.Vector3(); m.w = new THREE.Vector3(); world.add(m); });
  });
  T.coins.forEach(c => { c.m = mesh(CYL, 0xffc61a, 1.5, .25, 1.5, c.x, c.y, 0); c.m.rotation.x = Math.PI / 2; c.m.castShadow = false; world.add(c.m); });
  scene.add(world); setCar();
}
function setCar() {
  if (car) { scene.remove(car); car.traverse(o => o.geometry && ![BOX, CYL].includes(o.geometry) && o.geometry.dispose()); }
  car = makeCar(carDef); car.rotation.order = 'YXZ'; car.position.set(run.x, run.y, 0); scene.add(car);
}

/* ---------- Particles ---------- */
const N = 260, puff = new THREE.InstancedMesh(BALL, new THREE.MeshLambertMaterial({ color: 0xffffff }), N), bits = [], tmp = new THREE.Object3D(), colr = new THREE.Color();
puff.frustumCulled = false; scene.add(puff);
for (let i = 0; i < N; i++) { bits.push({ life: 0, p: new THREE.Vector3(), v: new THREE.Vector3() }); puff.setColorAt(i, colr.set(0xffffff)); }
let next = 0;
function burst(n, x, y, z, cols, o = {}) {
  for (let i = 0; i < n; i++) { const b = bits[next], s = o.speed || 6;
    b.p.set(x + rnd(-1, 1), y + rnd(0, 1), z + rnd(-1.5, 1.5)); b.v.set(rnd(-s, s) + (o.vx || 0), rnd(0, s * 1.3), rnd(-s, s));
    b.max = b.life = rnd(.4, o.life || 1); b.size = rnd(.3, o.size || 1); b.g = o.g === undefined ? 9 : o.g;
    puff.setColorAt(next, colr.set(cols[i % cols.length]).convertSRGBToLinear()); next = (next + 1) % N; }
  puff.instanceColor.needsUpdate = true;
}
function drawBits(dt) {
  bits.forEach((b, i) => { if (b.life > 0) { b.life -= dt; b.v.y -= b.g * dt; b.p.addScaledVector(b.v, dt); }
    tmp.position.copy(b.p); tmp.scale.setScalar(b.life > 0 ? b.size * b.life / b.max : 0); tmp.rotation.set(b.life * 5, i, 0); tmp.updateMatrix(); puff.setMatrixAt(i, tmp.matrix); });
  puff.instanceMatrix.needsUpdate = true;
}

/* ---------- Loose pieces ---------- */
function fling(m, vx, vy, spread) {
  if (!m.free) { m.free = true; loose.push(m); }
  m.v.set(vx * rnd(.55, 1.25) + rnd(-3, 3), vy * rnd(.4, 1.3), (m.position.z + rnd(-2, 2)) * spread); m.w.set(rnd(-9, 9), rnd(-6, 6), rnd(-12, 3)); m.rest = 0;
}
const dq = new THREE.Quaternion(), ax = new THREE.Vector3();
function moveLoose(dt) {
  const T = run.T;
  for (const m of loose) {
    if (m.rest > .4) continue;
    m.v.y -= G * dt; m.position.addScaledVector(m.v, dt);
    const l = m.w.length(); if (l > .01) m.quaternion.premultiply(dq.setFromAxisAngle(ax.copy(m.w).divideScalar(l), l * dt));
    const r = Math.min(m.scale.x, m.scale.y, m.scale.z) * .5, h = Math.abs(m.position.z) < W ? T.h(m.position.x) : null;
    if (h !== null && m.position.y < h + r && m.position.y > h - 2.5) {
      m.position.y = h + r; if (m.v.y < 0) m.v.y *= -.35; m.v.x *= 1 - 1.8 * dt * 4; m.v.z *= 1 - 1.8 * dt * 4; m.w.multiplyScalar(1 - 5 * dt);
      m.rest = m.v.length() < 1 ? (m.rest || 0) + dt : 0;
    }
    if (m.position.y < T.water - 4) { m.visible = false; m.rest = 9; }
  }
}

/* ---------- Sound ---------- */
let ac, engine, egain, lp, noise;
function audio() {
  if (ac) { if (ac.state === 'suspended') ac.resume(); return; }
  const A = window.AudioContext || window.webkitAudioContext; if (!A) return;
  ac = new A(); engine = ac.createOscillator(); engine.type = 'sawtooth'; lp = ac.createBiquadFilter(); egain = ac.createGain(); egain.gain.value = 0; lp.frequency.value = 400;
  engine.connect(lp).connect(egain).connect(ac.destination); engine.start();
  noise = ac.createBuffer(1, ac.sampleRate, ac.sampleRate); const d = noise.getChannelData(0); for (let i = 0; i < d.length; i++) d[i] = Math.random() * 2 - 1;
}
function crash(v, f = 900, len = .35) {
  if (!ac || save.mute) return; const s = ac.createBufferSource(), g = ac.createGain(), q = ac.createBiquadFilter(), t = ac.currentTime;
  s.buffer = noise; q.frequency.setValueAtTime(f, t); q.frequency.exponentialRampToValueAtTime(80, t + len); g.gain.setValueAtTime(v, t); g.gain.exponentialRampToValueAtTime(.001, t + len);
  s.connect(q).connect(g).connect(ac.destination); s.start(t, Math.random() * .5, len);
}
function notes(list, gap = .09, v = .12) {
  if (!ac || save.mute) return; list.forEach((f, i) => { const o = ac.createOscillator(), g = ac.createGain(), t = ac.currentTime + i * gap; o.type = 'triangle'; o.frequency.value = f;
    g.gain.setValueAtTime(v, t); g.gain.exponentialRampToValueAtTime(.001, t + .25); o.connect(g).connect(ac.destination); o.start(t); o.stop(t + .26); });
}

/* ---------- Screens ---------- */
let mode = 'home', level = 0, hold = false, shake = 0, slow = 0, acc = 0, wreck = null, endT = 0, shown = 0, coinRun = 0, coinT = 0;
level = Math.min(save.open, LEVELS.length) - 1;
let look = Math.max(0, CARS.findIndex(c => c.id === save.car));
const owned = c => save.owned.includes(c.id);

function home() {
  mode = 'home'; hold = false; wreck = null; carDef = CARS[look]; load(level);
  $('home').hidden = false; $('hud').hidden = $('result').hidden = true; drawHome(); snap = true;
  const b = $('levels').children[level], l = $('levels'); l.scrollLeft = b.offsetLeft - l.offsetLeft - l.clientWidth / 2 + 29;
}
function drawHome() {
  const c = CARS[look];
  $('bank').textContent = save.coins; $('cname').textContent = c.name; $('sound').classList.toggle('off', save.mute);
  $('sound').setAttribute('aria-pressed', !save.mute);
  $('stats').innerHTML = [['Power', c.pow / 19], ['Speed', (c.top - 24) / 15], ['Weight', .15 + Math.log2(c.m) / 3.6], ['Spin', (c.spin - 3) / 2.6]]
    .map(([n, v]) => `<div><dt>${n}</dt><dd><i style="width:${Math.round(Math.min(1, v) * 100)}%"></i></dd></div>`).join('');
  $('levels').innerHTML = LEVELS.map((l, i) => { const st = save.stars[i] || [];
    return `<button class="lv" data-i="${i}" aria-pressed="${i === level}" aria-label="Level ${i + 1}, ${l.name}${i >= save.open ? ', locked' : ''}" ${i >= save.open ? 'disabled' : ''}>${i + 1}<small>${i >= save.open ? 'Locked' : [0, 1, 2].map(k => `<u class="${st[k] ? 'y' : ''}"></u>`).join('')}</small></button>`; }).join('');
  const p = $('play'), own = owned(c); p.className = own ? 'big' : 'big buy'; p.disabled = !own && save.coins < c.price;
  p.textContent = own ? 'Play' : save.coins < c.price ? `Costs ${c.price} coins` : `Buy for ${c.price} coins`;
}
function start() {
  carDef = owned(CARS[look]) ? CARS[look] : CARS.find(c => c.id === save.car);
  load(level); mode = 'play'; hold = false; wreck = null; endT = 0; acc = 0; slow = 0; shake = 0; shown = 0; snap = true;
  $('home').hidden = $('result').hidden = true; $('hud').hidden = false;
  $('lname').textContent = `${level + 1}. ${LEVELS[level].name}`; $('call').className = '';
  hint(level < 2 && !save.stars[level] ? 'Hold to drive. In the air, hold to spin back and let go to tip forward.' : 'Hold to drive');
}
const hint = t => { $('hint').innerHTML = ''; if (t) { const s = document.createElement('span'); s.textContent = t; $('hint').append(s); } };
function call(t) { const c = $('call'); c.textContent = t; c.className = ''; void c.offsetWidth; c.className = 'go'; }
const STAR = '<svg viewBox="0 0 24 24"><path d="M12 2.6l2.9 6 6.6.9-4.8 4.6 1.2 6.5L12 17.4l-5.9 3.2 1.2-6.5L2.5 9.5l6.6-.9z"/></svg>';
const TIPS = { 'Bad landing': 'Match the car to the slope before it touches down.', 'Came up short': 'Keep the gas on until the end of the ramp.', 'Missed the road': 'Keep the gas on until the end of the ramp.', 'Out of fuel': 'Fuel only burns on the road. A heavier car keeps more speed.', 'Stuck': 'Take a run-up with more speed.' };
function finish() {
  mode = 'end'; hold = false; const won = run.state === 'won', st = run.stars();
  save.coins += run.coins;
  if (won) { const old = save.stars[level] || []; save.stars[level] = st.map((s, i) => s || !!old[i]); save.open = Math.max(save.open, Math.min(LEVELS.length, level + 2)); }
  store();
  $('rtitle').textContent = won ? 'Level cleared!' : run.why;
  $('goals').innerHTML = won ? ['Reach the finish', 'Make a clean landing', 'Land a flip'].map((g, i) => `<li class="${st[i] ? 'y' : ''}">${STAR}${g}</li>`).join('') : `<li>${TIPS[run.why] || ''}</li>`;
  $('rcoins').textContent = '+' + run.coins;
  $('rgo').textContent = won ? (level < LEVELS.length - 1 ? 'Next level' : 'Play again') : 'Try again';
  $('result').hidden = false; $('hud').hidden = true;
}
function go() { if (run.state === 'won' && level < LEVELS.length - 1) level++; start(); }

/* ---------- Game events ---------- */
const FIRE = [0xffd23c, 0xff7a1a, 0xe8322c, 0x3a3340];
function boom(x, y, power) {
  burst(46, x, y + 1, 0, FIRE, { speed: 13, size: 2.6, life: 1.1, g: 1 }); shake = Math.max(shake, .9); crash(.6, 700, .8);
  run.T.things.forEach(o => { if (!o.hit && Math.abs(o.x - x) < 7) o.parts.forEach(m => fling(m, 4, power, 1)); });
}
function events() {
  for (const e of run.events) {
    if (e.type === 'smash') {
      const o = e.o, v = Math.max(8, e.speed); o.parts.forEach(m => fling(m, v * 1.05, 5 + v * .22, 1.6 + v * .05));
      if (o.type === 'tnt') { o.parts.forEach(m => m.visible = false); boom(o.x, o.y, 12); call('Boost!'); }
      else { const h = THINGS[o.type].m; burst(8 + h * 6, o.x, o.y + 1, 0, [0xffffff, 0xe9dcc8, 0xc9c2d6], { speed: 7, size: .9, vx: v * .5 }); shake = Math.max(shake, .15 + h * .2); crash(.18 + h * .1, 600 + 900 / (h + .3), .3 + h * .1); if (h > 1) call('Smash!'); }
      if (o.type === 'pins') call('Strike!');
    } else if (e.type === 'coin') { e.c.m.visible = false; coinRun = run.t - coinT < .6 ? coinRun + 1 : 0; coinT = run.t; notes([880 * 2 ** (coinRun / 12), 1320 * 2 ** (coinRun / 12)], .05, .07); }
    else if (e.type === 'jump') slow = 0;
    else if (e.type === 'land' && e.airT > .5) { burst(16, run.x, run.y, 0, [0xffffff, 0xd8d2e0], { speed: 5, size: .9, g: 2, vx: run.vx * .4 }); shake = Math.max(shake, Math.min(.5, e.hard * .03)); crash(.2, 260, .2); }
    else if (e.type === 'flip') { call(e.n > 1 ? (e.n === 2 ? 'Double flip!' : e.n + ' flips!') : 'Flip!'); notes([523, 659, 784, 1047]); }
    else if (e.type === 'perfect') { call('Clean landing!'); notes([659, 988]); }
    else if (e.type === 'won') { burst(110, run.x + 14, run.y + 5, 0, [0xffc61a, 0xe8322c, 0x2457d6, 0x40b36b, 0xffffff], { speed: 14, size: .7, life: 2.2, vx: 14 }); notes([523, 659, 784, 1047, 1319], .1, .16); hint(''); hold = false; }
    else if (e.type === 'splash') { burst(50, run.x, run.T.water, 0, theme.kind === 'canyon' ? [0xe89a5a, 0xcf6b3b] : [0xffffff, 0xbfeaf2], { speed: 12, size: 1.6 }); crash(.4, 500, .7); }
    else if (e.type === 'lost' && e.why !== 'Out of fuel' && e.why !== 'Stuck') {
      if (e.why !== 'Missed the road') { burst(40, run.x, run.y + 1, 0, FIRE, { speed: 10, size: 1.9, g: 2 }); crash(.5, 800, .6); shake = 1; }
      wreck = { v: new THREE.Vector3(e.why === 'Came up short' ? -6 : run.vx * .6, e.why === 'Missed the road' ? -5 : 8, rnd(-2, 2)), w: e.why === 'Missed the road' ? -1 : -5 };
      car.wheels.slice(0, 2).forEach(w => { if (e.why === 'Bad landing') { scene.attach(w); world.attach(w); w.v = new THREE.Vector3(); w.w = new THREE.Vector3(); fling(w, run.vx, 9, 2); } });
    }
  }
}

/* ---------- Camera and loop ---------- */
const eye = new THREE.Vector3(), aim = new THREE.Vector3(), want = new THREE.Vector3(), wantAim = new THREE.Vector3();
let snap = true, clock = performance.now(), orbit = .5;
function camera(dt) {
  const tall = innerWidth / innerHeight < .9, p = car.position, wide = innerWidth >= 900 || (innerWidth > innerHeight && innerHeight <= 620);
  if (mode === 'home') {
    if (!calm) orbit = .55 + Math.sin(performance.now() / 4000) * .35;
    const d = tall ? 13 : 9.5; want.set(p.x + Math.cos(orbit) * d, p.y + 3.6, Math.sin(orbit) * d); wantAim.set(p.x, p.y + 1, 0);
    // Shift the picture so that the car sits clear of the garage panel.
    if (wide) cam.setViewOffset(innerWidth, innerHeight, Math.min(400, innerWidth * .46) / 2, 0, innerWidth, innerHeight);
    else cam.setViewOffset(innerWidth, innerHeight, 0, Math.min(150, innerHeight * .17), innerWidth, innerHeight);
  } else {
    cam.clearViewOffset(); const lift = run.air ? Math.min(6, run.airT * 5) : 0, sp = run.vx * .12;
    want.set(p.x - (tall ? 17 : 11) - sp, p.y + (tall ? 9 : 6) + lift * .4, (tall ? 11 : 13) + lift); wantAim.set(p.x + (tall ? 9 : 11) + sp, p.y + (tall ? 0 : .5) - lift * .3, tall ? -.5 : 0);
    if (wreck) want.y = Math.max(want.y, run.T.water + 8);
  }
  const k = snap ? 1 : 1 - Math.exp(-dt * (mode === 'home' ? 3 : 7)); snap = false;
  eye.lerp(want, k); if (mode !== 'home') eye.x += (want.x - eye.x) * (1 - Math.exp(-dt * 10)); aim.lerp(wantAim, Math.min(1, k * 1.6));
  cam.position.copy(eye); shake *= Math.exp(-dt * 5);
  if (!calm && shake > .01) cam.position.add(new THREE.Vector3(rnd(-1, 1), rnd(-1, 1), rnd(-1, 1)).multiplyScalar(shake * .7));
  cam.lookAt(aim); sun.target.position.set(p.x + 8, p.y, 0); sun.position.set(p.x - 14, p.y + 50, 28);
}
function hud() {
  $('speed').firstChild.textContent = Math.round(Math.abs(run.air ? run.vx : run.v) * 3.6);
  $('prog').firstChild.style.width = Math.min(100, run.x / run.T.finish * 100) + '%';
  const f = run.fuel / carDef.fuel; $('fuel').querySelector('i').style.width = f * 100 + '%'; $('fuel').classList.toggle('low', f < .25);
  if (shown !== run.coins) { shown = run.coins; $('runcoins').textContent = shown; } else if (!shown) $('runcoins').textContent = 0;
}
function frame(now) {
  requestAnimationFrame(frame);
  const real = Math.min(.05, (now - clock) / 1000); clock = now; let dt = real;
  if (mode === 'play') {
    // Long jumps play out in slight slow motion around the peak.
    const wantSlow = !calm && run.air && run.airT > .5 && Math.abs(run.vy) < 7 && run.state === 'play' ? .35 : 0; slow += (wantSlow - slow) * Math.min(1, real * 8); dt *= 1 - slow;
    acc += dt; while (acc >= STEP) { acc -= STEP; if (run.state !== 'lost') { run.step(hold); events(); } }
    if ($('hint').firstChild && (level < 2 && !save.stars[level] ? run.airT > 1 : run.x > 24)) hint('');
    if (run.state === 'lost' || run.after > 2.4) { endT += real; if (endT > (run.state === 'lost' ? 1.3 : .1)) finish(); }
    hud();
  }
  if (wreck) {
    wreck.v.y -= G * dt; car.position.addScaledVector(wreck.v, dt); car.rotation.z += wreck.w * dt; car.rotation.x += wreck.w * .4 * dt;
    const h = run.T.h(car.position.x); if (h !== null && car.position.y < h + .8 && car.position.y > h - 2) { car.position.y = h + .8; wreck.v.y = Math.abs(wreck.v.y) * .4; wreck.v.x *= .8; wreck.w *= .7; }
    if (car.position.y < run.T.water - 5) { wreck.v.set(0, 0, 0); wreck.w = 0; }
    if (Math.random() < .5) burst(1, car.position.x, car.position.y + 1, 0, [0x3a3340, 0x6a6472], { speed: 1.5, size: 1.6, g: -4, life: 1.4 });
  } else if (run.state !== 'lost') {
    car.position.set(run.x, run.y, 0); car.rotation.z = run.a;
    const v = run.air ? run.vx : run.v; car.wheels.forEach(w => w.rotation.z -= v * dt / carDef.wr);
    if (mode === 'play' && hold && !run.air && run.fuel > 0 && Math.random() < .5) burst(1, run.x - 2, run.y + .2, rnd(-.6, .6), [0xffffff, 0xd8d2e0], { speed: 1.5, size: .7, g: -1, life: .5 });
  }
  moveLoose(dt); drawBits(dt);
  run.T.coins.forEach(c => { if (c.m.visible) c.m.rotation.z += dt * 3; });
  if (ac) { const on = mode === 'play' && run.state === 'play' && !save.mute, sp = Math.abs(run.v), g = on ? (hold && run.fuel > 0 ? .055 : .025) : 0, t = ac.currentTime;
    egain.gain.setTargetAtTime(g, t, .06); engine.frequency.setTargetAtTime(45 + sp * 4.2 + (hold ? 25 : 0), t, .08); lp.frequency.setTargetAtTime(260 + sp * 22 + (hold ? 300 : 0), t, .08); }
  camera(real); renderer.render(scene, cam);
}
function size() { renderer.setSize(innerWidth, innerHeight, false); cam.aspect = innerWidth / innerHeight; cam.fov = cam.aspect < .9 ? 62 : 52; cam.updateProjectionMatrix(); snap = true; }

/* ---------- Input ---------- */
$('view').addEventListener('pointerdown', e => { if (mode === 'play') { hold = true; audio(); e.preventDefault(); } });
for (const t of ['pointerup', 'pointercancel', 'blur']) addEventListener(t, () => hold = false);
document.addEventListener('visibilitychange', () => { hold = false; if (ac) document.hidden ? ac.suspend() : ac.resume(); });
addEventListener('contextmenu', e => e.preventDefault());
const GAS = ['Space', 'ArrowUp', 'ArrowRight', 'KeyW', 'KeyD'];
addEventListener('keydown', e => {
  if (mode === 'play' && GAS.includes(e.code)) { if (document.activeElement !== document.body) document.activeElement.blur(); hold = true; audio(); e.preventDefault(); }
  else if (mode === 'play' && e.code === 'KeyR') start();
  else if (mode !== 'home' && e.code === 'Escape') home();
  else if (e.code === 'Enter' && !e.repeat && e.target.tagName !== 'BUTTON') { if (mode === 'home') $('play').click(); else if (mode === 'end') $('rgo').click(); }
});
addEventListener('keyup', e => { if (GAS.includes(e.code)) hold = false; });
const swap = d => { look = (look + d + CARS.length) % CARS.length; carDef = CARS[look]; run.car = carDef; setCar(); if (owned(carDef)) { save.car = carDef.id; store(); } drawKeep(); };
const drawKeep = () => { const l = $('levels').scrollLeft; drawHome(); $('levels').scrollLeft = l; };
$('prev').onclick = () => swap(-1); $('next').onclick = () => swap(1);
$('levels').onclick = e => { const b = e.target.closest('.lv'); if (b && !b.disabled) { level = +b.dataset.i; load(level); drawKeep(); $('levels').children[level].focus({ preventScroll: true }); snap = true; } };
$('play').onclick = () => { audio(); const c = CARS[look]; if (owned(c)) { save.car = c.id; store(); $('play').blur(); start(); } else if (save.coins >= c.price) { save.coins -= c.price; save.owned.push(c.id); save.car = c.id; store(); notes([523, 784, 1047]); drawKeep(); } };
$('sound').onclick = () => { save.mute = !save.mute; store(); drawKeep(); };
$('quit').onclick = $('rhome').onclick = home; $('again').onclick = start; $('rgo').onclick = go;

addEventListener('resize', size); size(); home(); requestAnimationFrame(frame);
window.game = { get run() { return run; }, get mode() { return mode; } }; // for browser tests
}
