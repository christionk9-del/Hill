// Procedural cars: smooth lofted bodies with cut wheel arches, glass, lights and wheels. Nose points to +z.
(function () {
const cr = (a, b, c, d, t) => .5 * (2 * b + (c - a) * t + (2 * a - 5 * b + 4 * c - d) * t * t + (3 * b - a - 3 * c + d) * t * t * t);
const curve = (rows, f) => { const n = rows.length, i = Math.min(n - 2, Math.floor(f)), t = f - i, g = k => rows[Math.max(0, Math.min(n - 1, k))]; return rows[0].map((_, j) => cr(g(i - 1)[j], g(i)[j], g(i + 1)[j], g(i + 2)[j], t)); };
const lin = c => new THREE.Color(c).convertSRGBToLinear();
const lerp = (a, b, t) => a + (b - a) * t;

// Builds a mirrored skin from station rows (first value is z) and a half-profile function.
function loft(rows, profile, nz, nx, pick, tweak) {
  const pos = [], uv = [], buckets = {}, w = nx * 2 + 1;
  const rowAt = z => { let i = 0; while (i < rows.length - 2 && rows[i + 1][0] < z) i++; const t = (z - rows[i][0]) / (rows[i + 1][0] - rows[i][0]); const r = curve(rows, i + t); r[0] = z; return r; };
  const z0 = rows[0][0], z1 = rows[rows.length - 1][0];
  for (let i = 0; i <= nz; i++) {
    const z = lerp(z0, z1, i / nz), pts = profile(rowAt(z));
    for (let j = 0; j < w; j++) { const a = (j - nx) / nx, q = curve(pts, (1 - Math.abs(a)) * (pts.length - 1)); const v = [q[0] * Math.sign(a), q[1], z]; if (tweak) tweak(v, 1 - Math.abs(a)); pos.push(...v); uv.push(j / w, i / nz); }
  }
  for (let i = 0; i < nz; i++) for (let j = 0; j < w - 1; j++) {
    const t = 1 - Math.abs((j + .5 - nx) / nx), z = lerp(z0, z1, (i + .5) / nz), m = pick ? pick(t, z) : 0, a = i * w + j, b = a + 1, c = a + w, d = c + 1;
    (buckets[m] = buckets[m] || []).push(a, c, b, b, c, d);
  }
  const g = new THREE.BufferGeometry(); g.setAttribute('position', new THREE.Float32BufferAttribute(pos, 3)); g.setAttribute('uv', new THREE.Float32BufferAttribute(uv, 2));
  const idx = []; Object.keys(buckets).forEach(m => { g.addGroup(idx.length, buckets[m].length, +m); idx.push(...buckets[m]); }); g.setIndex(idx); g.computeVertexNormals(); return g;
}

const SHAPES = {
  stiletto: { tail: 'rings', wing: .95, wr: .36, wz: [1.38, -1.32],
    //      z     half-w bottom shoulder deck
    body: [[-2.24, .9, .36, .8, .86], [-2, .98, .24, .86, .94], [-1.32, 1.03, .15, .87, .95], [-.6, .96, .13, .74, .86], [.2, .92, .12, .67, .8], [.9, .96, .12, .71, .76], [1.38, .99, .13, .72, .73], [1.9, .94, .14, .57, .58], [2.2, .8, .17, .43, .45], [2.34, .62, .21, .35, .37]],
    //      z    base-w base-y top-y  top-w
    top: [[-2.05, .7, .88, .93, .4], [-1.5, .78, .88, 1.0, .5], [-.9, .81, .84, 1.09, .55], [-.35, .82, .78, 1.15, .58], [.05, .81, .75, 1.12, .58], [.5, .78, .72, .95, .58], [.98, .72, .7, .75, .55]],
    glass: { side: [-.95, .7], front: [.12, .92], rear: [-1.8, -.62] } },
  ronin: { tail: 'quad', wing: 1.12, wr: .36, wz: [1.38, -1.3],
    body: [[-2.26, .9, .4, .92, .98], [-2.05, .95, .27, .98, 1.02], [-1.3, .99, .18, .93, 1.0], [-.6, .93, .16, .85, .93], [.3, .92, .16, .83, .92], [.9, .95, .15, .84, .9], [1.38, .98, .15, .82, .86], [1.95, .93, .15, .7, .76], [2.2, .85, .17, .58, .62], [2.3, .72, .2, .48, .5]],
    top: [[-1.85, .68, .98, 1.02, .5], [-1.4, .74, .96, 1.17, .56], [-.8, .78, .93, 1.32, .58], [-.2, .79, .9, 1.36, .59], [.2, .79, .89, 1.31, .59], [.6, .77, .88, 1.1, .6], [.98, .74, .85, .9, .58]],
    glass: { side: [-1.05, .72], front: [.26, .94], rear: [-1.72, -.92] } },
  brawler: { tail: 'bar', wing: 0, wr: .37, wz: [1.42, -1.34],
    body: [[-2.38, .9, .42, .9, .97], [-2.15, .96, .28, 1.0, 1.04], [-1.34, 1.0, .19, .98, 1.02], [-.6, .95, .17, .87, .94], [.3, .94, .17, .86, .93], [.95, .96, .17, .88, .95], [1.42, .99, .17, .88, .94], [2.0, .96, .18, .82, .88], [2.28, .92, .2, .74, .8], [2.36, .84, .24, .62, .68]],
    top: [[-1.9, .7, .98, 1.03, .48], [-1.4, .75, .97, 1.14, .54], [-.8, .79, .94, 1.29, .57], [-.25, .8, .92, 1.34, .59], [.1, .8, .91, 1.29, .59], [.45, .78, .91, 1.1, .6], [.8, .75, .9, .95, .58]],
    glass: { side: [-1, .55], front: [.14, .76], rear: [-1.78, -.86] } },
  // Low, round and very wide, with a long nose and flared arches
  kitsune: { tail: 'strip', wing: 1.02, wr: .37, wz: [1.36, -1.3], glow: 0xff2a9a, mark: '狐',
    body: [[-2.2, .92, .36, .84, .9], [-1.98, 1.03, .22, .9, .97], [-1.3, 1.1, .12, .9, .97], [-.62, .95, .1, .74, .86], [.2, .92, .1, .69, .82], [.85, 1.0, .1, .76, .8], [1.36, 1.06, .1, .77, .79], [1.85, .99, .11, .62, .66], [2.18, .86, .13, .46, .5], [2.34, .66, .17, .36, .39]],
    top: [[-1.75, .66, .92, .96, .4], [-1.35, .74, .9, 1.07, .48], [-.85, .79, .86, 1.19, .54], [-.35, .8, .83, 1.23, .57], [.05, .79, .81, 1.18, .57], [.45, .76, .8, 1.0, .58], [.85, .7, .79, .84, .55]],
    glass: { side: [-.85, .6], front: [.12, .8], rear: [-1.6, -.72] } },
  // Boxier, muscular shoulders, tall wing
  oni: { tail: 'blades', wing: 1.08, tall: .16, wr: .37, wz: [1.4, -1.32], glow: 0x19d8ff, mark: '鬼',
    body: [[-2.28, .93, .38, .94, 1.0], [-2.06, 1.01, .24, 1.0, 1.05], [-1.32, 1.07, .14, .96, 1.03], [-.6, .95, .12, .82, .92], [.25, .93, .12, .8, .9], [.9, .99, .12, .85, .89], [1.4, 1.05, .12, .84, .87], [1.95, 1.0, .12, .74, .78], [2.24, .92, .14, .62, .66], [2.36, .8, .18, .5, .54]],
    top: [[-1.72, .68, .99, 1.03, .5], [-1.3, .75, .97, 1.2, .56], [-.8, .79, .93, 1.32, .59], [-.25, .8, .9, 1.35, .6], [.15, .79, .89, 1.29, .6], [.55, .77, .88, 1.08, .6], [.95, .73, .87, .92, .57]],
    glass: { side: [-1, .68], front: [.22, .9], rear: [-1.6, -.86] } },
  sedan: { tail: 'plain', wing: 0, wr: .33, wz: [1.4, -1.35], low: 1,
    body: [[-2.3, .82, .42, .92, .98], [-2.1, .89, .3, .97, 1.03], [-1.35, .92, .22, .92, 1.0], [0, .91, .2, .88, .96], [1.4, .92, .2, .86, .94], [2.1, .87, .22, .74, .8], [2.3, .74, .28, .6, .64]],
    top: [[-1.85, .7, .98, 1.02, .55], [-1.2, .76, .96, 1.36, .6], [-.6, .78, .93, 1.45, .62], [.1, .78, .92, 1.43, .62], [.6, .77, .91, 1.2, .62], [1.15, .74, .9, .95, .6]],
    glass: { side: [-1.3, .85], front: [.2, 1.08], rear: [-1.75, -1.05] } }
};
const cache = {}, shared = {};
const basic = (c, k = 1) => { const m = new THREE.MeshBasicMaterial({ color: lin(c).multiplyScalar(k) }); return m; };
// Soft-edged rectangle, worked out per pixel because some phones lack canvas blur
const soft = (hw, hh, edge, dark) => { const n = 64, d = new Uint8Array(n * n * 4), f = (v, h) => { const t = Math.max(0, Math.min(1, (h + edge / 2 - Math.abs(v)) / edge)); return t * t * (3 - 2 * t); }; for (let i = 0; i < n * n; i++) { const a = f((i % n + .5) / n - .5, hw) * f((Math.floor(i / n) + .5) / n - .5, hh) * 255; d.set(dark ? [0, 0, 0, a] : [a, a, a, 255], i * 4); } const t = new THREE.DataTexture(d, n, n, THREE.RGBAFormat); t.magFilter = t.minFilter = THREE.LinearFilter; t.needsUpdate = true; return t; };
function mats() {
  if (shared.glass) return shared;
  Object.assign(shared, {
    glass: new THREE.MeshStandardMaterial({ color: lin(0x05070a), roughness: .04, metalness: .5, envMapIntensity: 1.6 }),
    black: new THREE.MeshStandardMaterial({ color: lin(0x0b0c0e), roughness: .55, metalness: .2 }), carbon: new THREE.MeshStandardMaterial({ color: lin(0x16181b), roughness: .3, metalness: .4 }),
    tyre: new THREE.MeshStandardMaterial({ color: lin(0x111214), roughness: .85 }), rim: new THREE.MeshStandardMaterial({ color: lin(0x9ba1a8), roughness: .22, metalness: 1 }), chrome: new THREE.MeshStandardMaterial({ color: lin(0xd0d4d8), roughness: .14, metalness: 1 }),
    red: basic(0xff1a08, 1.6), redHot: basic(0xff2410, 7), dim: basic(0x5a0804, 1), head: basic(0xf2f6ff, 6), amber: basic(0xff8a1c, 2)
  });
  const c = document.createElement('canvas'); c.width = 128; c.height = 64; const x = c.getContext('2d'); x.fillStyle = '#e9edf2'; x.fillRect(0, 0, 128, 64); x.fillStyle = '#1b4fc0'; x.fillRect(0, 0, 128, 12); x.fillStyle = '#16214d'; x.font = '700 38px Arial Narrow,Arial'; x.textAlign = 'center'; x.fillText('HONSHU', 64, 52, 116);
  const t = new THREE.CanvasTexture(c); t.encoding = THREE.sRGBEncoding; shared.plate = new THREE.MeshStandardMaterial({ map: t, roughness: .5, emissive: 0xffffff, emissiveMap: t, emissiveIntensity: .22 });
  return shared;
}
function shell(id, lo) {
  const key = id + (lo ? '-' : ''); if (cache[key]) return cache[key];
  const S = SHAPES[id], q = lo ? .36 : S.low ? .45 : 1, R = S.wr + .055;
  const body = loft(S.body, ([z, w, b, s, d]) => [[0, b], [w * .55, b], [w * .9, b + .01], [w * .985, lerp(b, s, .22)], [w * .955, lerp(b, s, .5)], [w, lerp(b, s, .82)], [w * .95, lerp(s, d, .35) + .015], [w * .72, d], [w * .36, d + .012], [0, d + .02]],
    Math.round(112 * q), Math.round(24 * q), t => t < .24 ? 1 : 0, (v, t) => { // lift the sill over each wheel to cut the arch
      for (const wz of S.wz) { const dz = v[2] - wz; if (Math.abs(dz) < R && t < .75) { const y = S.wr + Math.sqrt(R * R - dz * dz); if (v[1] < y) { v[1] = y; if (t > .3) v[0] = Math.sign(v[0]) * Math.max(Math.abs(v[0]), .93); } } } });
  const G = S.glass, top = loft(S.top, ([z, bw, by, ty, tw]) => [[bw + .03, by - .08], [lerp(bw, tw, .42), lerp(by, ty, .5)], [tw, ty - .045], [tw * .55, ty], [0, ty + .012]],
    Math.round(80 * q), Math.round(21 * q), (t, z) => t > .16 && t < .43 && z > G.side[0] && z < G.side[1] && !(z > -.3 && z < -.24) || t > .54 && (z > G.front[0] && z < G.front[1] || z > G.rear[0] && z < G.rear[1]) ? 1 : 0);
  return cache[key] = { S, body, top };
}
const add = (g, geo, m, x, y, z, sx = 1, sy = 1, sz = 1) => { const o = new THREE.Mesh(geo, m); o.position.set(x, y, z); o.scale.set(sx, sy, sz); g.add(o); return o; };
const BOX = new THREE.BoxGeometry(1, 1, 1), CYL = new THREE.CylinderGeometry(1, 1, 1, 28), RING = new THREE.TorusGeometry(1, .2, 10, 32), DISC = new THREE.CircleGeometry(1, 28);
let tyreGeo;
function wheel(r, low) {
  const M = mats(), g = new THREE.Group();
  tyreGeo = tyreGeo || new THREE.LatheGeometry([[.7, -.5], [.9, -.5], [.98, -.42], [1, -.3], [1, .3], [.98, .42], [.9, .5], [.7, .5]].map(p => new THREE.Vector2(...p)), 36);
  const t = add(g, tyreGeo, M.tyre, 0, 0, 0, r, .27, r); t.rotation.z = Math.PI / 2;
  const b = add(g, CYL, M.black, 0, 0, 0, r * .72, .17, r * .72); b.rotation.z = Math.PI / 2;
  for (const s of [-1, 1]) { const l = add(g, RING, M.rim, s * .125, 0, 0, r * .68, r * .68, .06); l.rotation.y = Math.PI / 2;
    if (!low) for (let i = 0; i < 10; i++) { const a = (Math.floor(i / 2) + (i % 2 ? .13 : -.13)) * Math.PI * 2 / 5, p = add(g, BOX, M.rim, s * .115, Math.cos(a) * r * .35, Math.sin(a) * r * .35, .03, r * .64, .035); p.rotation.x = a; }
    else { const p = add(g, DISC, M.rim, s * .1, 0, 0, r * .62, r * .62, 1); p.rotation.y = s * Math.PI / 2; } }
  return g;
}
function flat(pts, depth = .03) { const s = new THREE.Shape(); pts.forEach(([x, y], i) => i ? s.lineTo(x, y) : s.moveTo(x, y)); return new THREE.ExtrudeGeometry(s, { depth, bevelEnabled: false }); }

// Joins all fixed parts into one mesh per material, so a car costs a handful of draw calls.
const joined = {};
function join(group, key, skip = []) {
  const list = group.children.filter(o => o.isMesh && !skip.includes(o));
  if (!joined[key]) {
    const by = new Map();
    list.forEach(o => { o.updateMatrix(); const g = o.geometry.index ? o.geometry.toNonIndexed() : o.geometry.clone(), multi = Array.isArray(o.material), n = g.attributes.position.count; g.applyMatrix4(o.matrix);
      (multi ? o.geometry.groups : [{ start: 0, count: n, materialIndex: 0 }]).forEach(r => { const m = multi ? o.material[r.materialIndex] : o.material; if (!by.has(m)) by.set(m, { p: [], n: [], u: [] }); const t = by.get(m), cut = (a, k) => Array.from(a.array.subarray(r.start * k, (r.start + r.count) * k)); t.p.push(cut(g.attributes.position, 3)); t.n.push(cut(g.attributes.normal, 3)); t.u.push(g.attributes.uv ? cut(g.attributes.uv, 2) : new Array(r.count * 2).fill(0)); }); });
    joined[key] = [...by.values()].map(t => { const g = new THREE.BufferGeometry(); for (const [k, v, s] of [['position', t.p, 3], ['normal', t.n, 3], ['uv', t.u, 2]]) g.setAttribute(k, new THREE.Float32BufferAttribute(v.flat(), s)); return g; });
  }
  const ms = []; list.forEach(o => (Array.isArray(o.material) ? o.geometry.groups.map(r => o.material[r.materialIndex]) : [o.material]).forEach(m => ms.includes(m) || ms.push(m)));
  list.forEach(o => group.remove(o)); return ms.map((m, i) => { const o = new THREE.Mesh(joined[key][i], m); o.castShadow = !m.isMeshBasicMaterial; group.add(o); return o; });
}

window.makeCar = function (id, color, opt = {}) {
  const M = mats(), { S, body, top } = shell(id, opt.lo), g = new THREE.Group(), inner = new THREE.Group(); g.add(inner); g.inner = inner;
  const paint = new THREE.MeshPhysicalMaterial({ color: lin(color), metalness: .62, roughness: .3, clearcoat: 1, clearcoatRoughness: .03, envMapIntensity: 1.5 }); g.paint = paint;
  for (const [geo, m] of [[body, [paint, M.carbon]], [top, [paint, M.glass]]]) { const o = new THREE.Mesh(geo, m); o.castShadow = true; inner.add(o); }
  const T = S.body[0], N = S.body[S.body.length - 1], z = T[0], w = T[1], b = T[2], s = T[3], d = T[4];
  // Chassis fills the inside so that the arches read as dark wells
  add(inner, BOX, M.black, 0, .42, 0, 1.3, .5, 4.1);
  // Tail panel, lights, plate, diffuser and pipes
  const tail = flat([[-w * .97, lerp(b, s, .82)], [-w * .8, d + .005], [w * .8, d + .005], [w * .97, lerp(b, s, .82)], [w * .95, lerp(b, s, .25)], [w * .75, b], [-w * .75, b], [-w * .95, lerp(b, s, .25)]]);
  add(inner, tail, paint, 0, 0, z - .02);
  const mid = lerp(b, s, .72), inset = flat([[-w * .9, mid + .1], [w * .9, mid + .1], [w * .84, mid - .13], [-w * .84, mid - .13]]); add(inner, inset, M.black, 0, 0, z - .035);
  g.lights = [];
  const lamp = (geo, x, y, sx, sy, sz, rot) => { const o = add(inner, geo, M.red, x, y, z - .05, sx, sy, sz); if (rot) o.rotation.y = rot; g.lights.push(o); return o; };
  for (const k of [-1, 1]) {
    if (S.tail === 'rings') { lamp(RING, k * .68, mid, .105, .105, .12); add(inner, CYL, M.dim, k * .68, mid, z - .04, .07, .02, .07).rotation.x = Math.PI / 2; }
    if (S.tail === 'quad') { lamp(RING, k * .7, mid, .085, .085, .12); lamp(RING, k * .44, mid, .072, .072, .12); }
    if (S.tail === 'bar') for (let i = 0; i < 3; i++) lamp(BOX, k * (.42 + i * .15), mid, .1, .17, .03);
    if (S.tail === 'strip') { lamp(BOX, k * .47, mid + .02, .8, .045, .03); lamp(BOX, k * .8, mid - .05, .14, .1, .03); }
    if (S.tail === 'blades') for (let i = 0; i < 3; i++) lamp(BOX, k * (.5 + i * .13), mid + .05 - i * .05, .3, .03, .03);
    if (S.tail === 'plain') lamp(BOX, k * .62, mid, .32, .14, .03);
    add(inner, BOX, M.head, k * N[1] * 1.02, N[3] + .1, N[0] - .24, .24, .045, .16).rotation.set(.5, k * .55, k * -.1);
    // Mirrors, side skirts and the intake behind the door
    const my = S.top[S.top.length - 2][2] + .1, mz = S.glass.side[1] - .12; add(inner, BOX, M.black, k * .88, my, mz, .16, .03, .05);
    const mi = add(inner, new THREE.SphereGeometry(1, 14, 10), paint, k * 1.0, my + .04, mz, .1, .065, .075); mi.castShadow = true;
    if (!S.low) { add(inner, BOX, M.carbon, k * .95, .16, 0, .1, .05, 1.7); }
  }
  if (S.tail !== 'plain') {
    if (S.tail === 'bar') lamp(BOX, 0, mid + .07, .62, .015, .03);
    add(inner, flat([[-w * .72, b + .16], [w * .72, b + .16], [w * .62, b - .1], [-w * .62, b - .1]]), M.carbon, 0, 0, z - .04);
    for (let i = -3; i <= 3; i++) if (S.tail !== 'rings' || Math.abs(i) > 1) add(inner, BOX, M.black, i * .17, b + .02, z - .02, .015, .12, .26);
    const px = S.tail === 'rings' ? [-.13, .13] : [-.6, -.44, .44, .6], py = S.tail === 'rings' ? mid - .02 : b + .06;
    px.forEach(x => { const p = add(inner, CYL, M.chrome, x, py, z - .06, .062, .14, .062), h = add(inner, CYL, M.black, x, py, z - .075, .048, .14, .048); p.rotation.x = h.rotation.x = Math.PI / 2; }); g.pipes = px.map(x => [x, py, z - .14]);
  }
  if (S.tail !== 'plain') { // shut lines, bumper seam, reflectors and a high brake light
    add(inner, BOX, M.black, 0, mid - .165, z - .036, w * 1.84, .011, .02); for (const k of [-1, 1]) { add(inner, BOX, M.black, k * w * .8, (mid + d) / 2 + .05, z - .034, .01, d - mid - .1, .02); lamp(BOX, k * w * .78, b + .13, .17, .028, .02); } lamp(BOX, 0, d - .035, .34, .018, .02);
  }
  add(inner, BOX, M.plate, 0, S.tail === 'rings' ? b + .07 : mid - .02, z - .062, .34, .16, .02);
  if (S.wing) {
    const y = d + (S.tail === 'rings' ? .16 : .3) + (S.tall || 0), a = add(inner, BOX, M.carbon, 0, y, z + .16, S.wing * 1.9, .028, .34); a.rotation.x = .12; a.castShadow = true; add(inner, BOX, paint, 0, y + .035, z + .005, S.wing * 1.9, .02, .03);
    for (const k of [-1, 1]) { add(inner, BOX, M.carbon, k * S.wing * .95, y, z + .16, .025, .13, .38); add(inner, BOX, M.carbon, k * .5, (y + d) / 2 - .02, z + .2, .035, y - d + .08, .14); }
  } else add(inner, BOX, paint, 0, d + .03, z + .1, w * 1.7, .05, .16).rotation.x = .25;
  add(inner, BOX, M.black, 0, N[2] + .06, N[0] - .015, N[1] * 1.7, .12, .06);
  if (opt.stripes) for (const k of [-1, 1]) { // twin stripes hug the body by reusing a thin slice of its skin
    const strip = (rows, f, lift) => { const p = [], ix = []; for (let i = 0; i <= 60; i++) { const zz = lerp(rows[0][0], rows[rows.length - 1][0], i / 60); let j = 0; while (j < rows.length - 2 && rows[j + 1][0] < zz) j++; const r = curve(rows, j + (zz - rows[j][0]) / (rows[j + 1][0] - rows[j][0])), y = r[f] + lift; p.push(k * .07, y, zz, k * .24, y - .004, zz); if (i) { const n = i * 2; ix.push(n - 2, n, n - 1, n - 1, n, n + 1); } } const q = new THREE.BufferGeometry(); q.setAttribute('position', new THREE.Float32BufferAttribute(p, 3)); q.setIndex(ix); q.computeVertexNormals(); return q; };
    const m = g.stripe = g.stripe || Object.assign(paint.clone(), { color: lin(opt.stripes), side: THREE.DoubleSide }); inner.add(new THREE.Mesh(strip(S.body, 4, .026), m)); inner.add(new THREE.Mesh(strip(S.top.slice(2, 5), 3, .02), m));
  }
  if (opt.police) { // white doors and roof; the light bar is added after the parts are joined
    const white = new THREE.MeshPhysicalMaterial({ color: lin(0xe8ebee), roughness: .3, clearcoat: 1 });
    for (const k of [-1, 1]) add(inner, BOX, white, k * .915, .66, -.05, .05, .46, 1.9); add(inner, BOX, white, 0, 1.455, -.35, 1.1, .03, .9); add(inner, BOX, M.black, 0, 1.52, -.35, 1.15, .06, .3); add(inner, BOX, M.black, 0, .55, N[0] + .06, 1.2, .4, .08);
  }
  if (S.mark) { // painted door emblem and front canards
    const c = document.createElement('canvas'); c.width = 256; c.height = 128; const x = c.getContext('2d'), hue = '#' + S.glow.toString(16).padStart(6, '0'); x.fillStyle = hue; x.beginPath(); x.moveTo(0, 96); x.lineTo(256, 58); x.lineTo(256, 70); x.lineTo(0, 118); x.fill(); x.fillStyle = '#fff'; x.beginPath(); x.moveTo(20, 90); x.lineTo(256, 48); x.lineTo(256, 53); x.lineTo(20, 97); x.fill(); x.font = '900 92px "Hiragino Mincho ProN","Yu Mincho","Noto Serif CJK JP",serif'; x.lineWidth = 8; x.strokeStyle = '#0a0a0c'; x.textAlign = 'center'; x.strokeText(S.mark, 128, 94); x.fillText(S.mark, 128, 94);
    const m = shared['mark' + id] = shared['mark' + id] || new THREE.MeshStandardMaterial({ map: Object.assign(new THREE.CanvasTexture(c), { encoding: THREE.sRGBEncoding }), transparent: true, roughness: .3, side: THREE.DoubleSide, depthWrite: false });
    for (const k of [-1, 1]) { const o = add(inner, new THREE.PlaneGeometry(1.5, .75), m, k * .985, .55, -.02); o.rotation.y = k * Math.PI / 2; for (const h of [.34, .5]) { const f = add(inner, BOX, M.carbon, k * 1.0, h, 1.98, .16, .02, .3); f.rotation.x = -.2; } }
  }
  g.wheels = [];
  for (const [i, wz] of S.wz.entries()) for (const k of [-1, 1]) { const p = new THREE.Group(), q = wheel(S.wr, S.low || opt.lo); p.position.set(k * .84, S.wr, wz); join(q, 'wheel' + S.wr + !!(S.low || opt.lo)); p.add(q); g.add(p); p.spin = q; p.front = i === 0; g.wheels.push(p); }
  const glowing = new THREE.Group(); g.lights.forEach(l => glowing.add(l)); g.lights = join(glowing, id + 'lights' + (opt.lo ? '-' : '')); join(inner, id + (opt.lo ? '-' : '') + (opt.stripes ? 's' : '') + (opt.police ? 'p' : '')); inner.add(...g.lights);
  if (opt.police) { shared.bar = shared.bar || { r: basic(0xff1020, 11), b: basic(0x1a50ff, 13), r0: basic(0x40060a), b0: basic(0x060c40) }; const l = add(inner, BOX, shared.bar.r, .3, 1.6, -.35, .5, .11, .24), q = add(inner, BOX, shared.bar.b, -.3, 1.6, -.35, .5, .11, .24); g.flash = on => { l.material = on ? shared.bar.r : shared.bar.r0; q.material = on ? shared.bar.b0 : shared.bar.b; }; }
  // Neon under the sills
  if (S.glow) { if (!shared.halo) shared.halo = soft(.3, .34, .22);
    const c = lin(S.glow).multiplyScalar(.6); g.neon = add(g, new THREE.PlaneGeometry(1, 1), new THREE.MeshBasicMaterial({ map: shared.halo, color: c, transparent: true, blending: THREE.AdditiveBlending, depthWrite: false }), 0, .045, 0, 4.4, 7, 1); g.neon.rotation.x = -Math.PI / 2; g.neon.renderOrder = 3; }
  // Soft contact shadow
  if (!shared.blob) shared.blob = new THREE.MeshBasicMaterial({ map: soft(.3, .36, .13, true), transparent: true, opacity: .85, depthWrite: false });
  g.blob = add(g, new THREE.PlaneGeometry(1, 1), shared.blob, 0, .03, 0, 3.1, 6, 1); g.blob.rotation.x = -Math.PI / 2; g.blob.renderOrder = 2;
  // A light version of the car stands in when it is far away or only seen as a reflection
  if (opt.lod) { const lo = makeCar(id, color, Object.assign({}, opt, { lod: 0, lo: 1 })); lo.blob.visible = false; if (lo.neon) lo.neon.visible = false; g.add(lo); g.lod = far => { if (g.isFar !== far) { g.isFar = far; inner.visible = !far; g.wheels.forEach(w => w.visible = !far); lo.visible = far; } }; g.lo = lo; g.lod(false); }
  g.brake = on => { if (g.lo) g.lo.brake(on); if (on !== g.hot) { g.hot = on; g.lights.forEach(l => l.material = on ? M.redHot : M.red); } };
  return g;
};
})();
