{
const { TRACKS, CARS, STEP, HW, Race, clamp, mix, tune, UPGRADES, PRICES, TOKEN, BRIBE } = Racing, $ = id => document.getElementById(id);
const calm = matchMedia('(prefers-reduced-motion:reduce)').matches, rnd = (a, b) => a + Math.random() * (b - a), lin = c => new THREE.Color(c).convertSRGBToLinear();
const PAINTS = [0xc41420, 0x8b9299, 0x557a12, 0xf0a808, 0x1446b8, 0x101216, 0xe9ebec], RIVAL = [0xe0a512, 0x9c1420, 0x1d5fb8, 0xd8dbdd, 0x4b2a86], CIV = [0x7d8286, 0xb9b6ae, 0x3a4a5c, 0x6d2a25, 0x23262a];
const KEY = 'big-air-street-1', save = { car: 0, paint: 0, track: 0, times: {}, cash: 500, up: {}, mute: false, music: true, song: 0, v: 0 }; // times: best per track
try { Object.assign(save, JSON.parse(localStorage.getItem(KEY)) || {}); } catch (e) {}
if (save.v < 2) save.track = 0; // Neon Tokyo joined at the front of the list
if (save.v < 3) { save.v = 3; save.music = true; } // the first tap on the music button used to switch it off by mistake
const store = () => { try { localStorage.setItem(KEY, JSON.stringify(save)); } catch (e) {} };

save.song = 0; // every visit opens with the first song in the playlist

/* ---------- Renderer and film-style post effects ---------- */
const R = new THREE.WebGLRenderer({ canvas: $('view'), antialias: false, powerPreference: 'high-performance' }), gl2 = R.capabilities.isWebGL2;
R.shadowMap.enabled = true; R.shadowMap.type = THREE.PCFSoftShadowMap; R.autoClear = true;
const scene = new THREE.Scene(), cam = new THREE.PerspectiveCamera(60, 1, .3, 1800), mirror = new THREE.PerspectiveCamera(), pm = new THREE.PMREMGenerator(R);
const half = R.extensions.get(gl2 ? 'EXT_color_buffer_float' : 'EXT_color_buffer_half_float') || R.extensions.get('EXT_color_buffer_half_float') ? THREE.HalfFloatType : THREE.UnsignedByteType;
const RT = (ms, depth) => { const o = { type: half, minFilter: THREE.LinearFilter, magFilter: THREE.LinearFilter, depthBuffer: depth, stencilBuffer: !!depth /* gives a 24-bit depth buffer, so far-off details do not flicker */ }; const t = ms && gl2 ? new THREE.WebGLMultisampleRenderTarget(4, 4, o) : new THREE.WebGLRenderTarget(4, 4, o); if (t.samples) t.samples = 4; return t; };
const main = RT(true, true), refl = RT(false, true), B = [0, 1, 2].map(() => [RT(), RT()]), quad = new THREE.Mesh(new THREE.PlaneGeometry(2, 2)), qs = new THREE.Scene(), qc = new THREE.OrthographicCamera(-1, 1, 1, -1, 0, 1); quad.frustumCulled = false; qs.add(quad);
const VS = 'varying vec2 u;void main(){u=uv;gl_Position=vec4(position.xy,0.,1.);}', shader = (un, fs) => new THREE.ShaderMaterial({ uniforms: Object.fromEntries(Object.entries(un).map(([k, v]) => [k, { value: v }])), vertexShader: VS, fragmentShader: 'varying vec2 u;' + fs, depthTest: false, depthWrite: false });
const mBright = shader({ t: null, th: 1 }, 'uniform sampler2D t;uniform float th;void main(){vec3 c=min(texture2D(t,u).rgb,vec3(12.));float l=max(c.r,max(c.g,c.b));gl_FragColor=vec4(c*smoothstep(th,th*2.2,l),1.);}');
const mBlur = shader({ t: null, d: new THREE.Vector2() }, 'uniform sampler2D t;uniform vec2 d;void main(){vec3 c=texture2D(t,u).rgb*.227;c+=(texture2D(t,u+d*1.385).rgb+texture2D(t,u-d*1.385).rgb)*.316;c+=(texture2D(t,u+d*3.23).rgb+texture2D(t,u-d*3.23).rgb)*.0703;gl_FragColor=vec4(c,1.);}');
const mOut = shader({ t: null, a: null, b: null, c: null, sp: 0, ex: 1, bl: .5, tm: 0, sat: 1, gr: new THREE.Vector3(1, 1, 1), ctr: new THREE.Vector2(.5, .55), px: new THREE.Vector2(), wet: 0, asp: 1 }, `uniform sampler2D t,a,b,c;uniform float sp,ex,bl,tm,sat,wet,asp;uniform vec3 gr;uniform vec2 ctr,px;
float h(vec2 p){return fract(sin(dot(p,vec2(12.9898,78.233)))*43758.5453);}
void main(){vec2 q=u,d=q-ctr;float r=length(d*vec2(min(asp,1.4),1.));float m=smoothstep(.2,.85,r)*sp;vec3 s=vec3(0.);float j=h(u+tm)*.6;
if(m>.002){for(int i=0;i<8;i++){float k=1.-m*.16*(float(i)+j)/8.;s+=min(texture2D(t,ctr+d*k).rgb,vec3(14.));}s/=8.;}else{s=texture2D(t,q).rgb;vec3 lo=min(s,vec3(2.)),av=(min(texture2D(t,q+px).rgb,vec3(2.))+min(texture2D(t,q-px).rgb,vec3(2.))+min(texture2D(t,q+vec2(px.x,-px.y)).rgb,vec3(2.))+min(texture2D(t,q+vec2(-px.x,px.y)).rgb,vec3(2.)))*.25;s=max(s+(lo-av)*.38,vec3(0.));}
float ca=.0022*r;s.r=mix(s.r,texture2D(t,q-d*ca*(1.+sp*2.)).r,.6*(1.-min(m*4.,1.)));
s+=(texture2D(a,u).rgb*.5+texture2D(b,u).rgb*.7+texture2D(c,u).rgb*.9)*bl;s*=ex*gr;
s=(s*(2.51*s+.03))/(s*(2.43*s+.59)+.14);float l=dot(s,vec3(.3,.59,.11));s=clamp(mix(vec3(l),s,sat),0.,1.);
s=mix(s*12.92,1.055*pow(s,vec3(1./2.4))-.055,step(.0031308,s));s*=1.-.42*smoothstep(.45,1.1,length(u-.5)*1.25);s+=(h(u*1.7+tm)-.5)*.028;gl_FragColor=vec4(s,1.);}`);
const pass = (m, to) => { quad.material = m; R.setRenderTarget(to || null); R.render(qs, qc); };

/* ---------- Lights ---------- */
const hemi = new THREE.HemisphereLight(), sun = new THREE.DirectionalLight(); sun.castShadow = true; sun.shadow.mapSize.set(2048, 2048); sun.shadow.bias = -.0006; sun.shadow.normalBias = .05;
Object.assign(sun.shadow.camera, { left: -42, right: 42, top: 60, bottom: -42, near: 1, far: 260 });
const lampA = new THREE.PointLight(0xffb469, 0, 24, 2), lampB = new THREE.PointLight(0xffb469, 0, 24, 2), beam = new THREE.SpotLight(0xe6eeff, 0, 95, .52, .75, 1.3), under = new THREE.PointLight(0xff2a10, 0, 7, 2), blues = new THREE.PointLight(0xff1020, 0, 34, 2);
scene.add(hemi, sun, sun.target, lampA, lampB, beam, beam.target, under, blues);

/* ---------- World state ---------- */
let W, race, me, cops = [], cin = 0, cinSide = 1, told = {}, rivals = [], civs = [], demo, state = 'menu', acc = 0, clock = performance.now(), steer = 0, keys = {}, touch = 0, brakeOn = false, boostOn = false, shake = 0, endT = 0, slow = 0, fov = 60, snap = true, orbit = .6, gear = 1, rpm = 0, quality = 5, times = [], lastMed = 0, tries = 0, steady = false, hudN = 0, loose = [], heat = 0;
const tuned = () => tune(CARS[save.car], save.up[CARS[save.car].id]);
function load() {
  if (W) { scene.remove(W.group); W.dispose(); } [me, ...rivals, ...civs, ...cops].forEach(c => c && scene.remove(c));
  const def = TRACKS[save.track]; race = Race(def, tuned(), 1 + Math.floor(Math.random() * 1e6)); W = World(race.T, pm); const th = W.th; loose = []; told = {}; cin = 0; skp.fill(0); skl[0] = skl[1] = null; skid.geometry.attributes.position.needsUpdate = true; skid.material.opacity = def.wet > .8 ? .24 : .42;
  scene.add(W.group); scene.environment = W.env; scene.fog = new THREE.FogExp2(lin(th.fog), th.dens); scene.background = lin(th.fog);
  hemi.color.copy(lin(th.hemi[0])); hemi.groundColor.copy(lin(th.hemi[1])); hemi.intensity = th.hemi[2]; sun.color.copy(lin(th.sun[0])); sun.intensity = th.sun[1];
  Object.assign(mOut.uniforms.gr.value, { x: th.grade[0], y: th.grade[1], z: th.grade[2] }); mOut.uniforms.ex.value = th.expo; mOut.uniforms.sat.value = th.sat; mOut.uniforms.bl.value = th.night ? .42 : .16; mBright.uniforms.th.value = th.night ? 1.1 : 1.5;
  R.shadowMap.needsUpdate = true; paintMe();
  const kinds = CARS.map(c => c.id); rivals = race.rivals.map((c, i) => { const m = makeCar(kinds[(i + save.car + 1) % kinds.length], RIVAL[i], { stripes: i === 3 ? 0x9c1420 : 0, lod: 1 }); scene.add(m); return m; });
  civs = race.traffic.map((c, i) => { const m = makeCar('sedan', CIV[i % 5]); m.visible = false; scene.add(m); return m; });
  cops = race.cops.map(() => { const m = makeCar('sedan', 0x0b0d10, { police: true }); scene.add(m); return m; });
  weather.visible = !!(th.rain || th.snow); weather.material.color.copy(lin(th.rain ? 0x9fc4d6 : 0xffffff)); weather.material.opacity = th.rain ? .22 : .8; weather.scaleY = th.rain ? .9 : .06; snap = true; drawMapBase(); place(0);
  sun.castShadow = !th.night; // night scenes use the soft contact shadows only
  // Prepare every shader and texture now, so nothing hitches the first time it comes into view
  R.compile(scene, cam); scene.traverse(o => { for (const m of [].concat(o.material || [])) for (const k of ['map', 'emissiveMap', 'normalMap', 'roughnessMap']) if (m[k] && m[k].image) R.initTexture(m[k]); });
}
function paintMe() { if (me) scene.remove(me); me = makeCar(CARS[save.car].id, PAINTS[save.paint], { stripes: save.car === 2 ? (save.paint === 5 ? 0xc9ccd0 : 0x101216) : 0 }); scene.add(me); }

/* ---------- Particles: soft sprites plus rain or snow lines ---------- */
const PN = 220, pg = new THREE.BufferGeometry(), ppos = new Float32Array(PN * 3), pdat = new Float32Array(PN * 2), pcol = new Float32Array(PN * 3), ps = Array.from({ length: PN }, () => ({ l: 0, m: 1, v: [0, 0, 0] })); let pi = 0;
pg.setAttribute('position', new THREE.BufferAttribute(ppos, 3)); pg.setAttribute('dat', new THREE.BufferAttribute(pdat, 2)); pg.setAttribute('col', new THREE.BufferAttribute(pcol, 3));
const smoke = new THREE.Points(pg, new THREE.ShaderMaterial({ uniforms: { h: { value: 800 } }, transparent: true, depthWrite: false, blending: THREE.CustomBlending, blendSrc: THREE.OneFactor, blendDst: THREE.OneMinusSrcAlphaFactor, vertexShader: 'attribute vec2 dat;attribute vec3 col;uniform float h;varying float a;varying vec3 c;void main(){a=dat.y;c=col;vec4 p=modelViewMatrix*vec4(position,1.);gl_Position=projectionMatrix*p;gl_PointSize=min(dat.x*h/max(.5,-p.z),420.);}', fragmentShader: 'varying float a;varying vec3 c;void main(){float r=length(gl_PointCoord-.5)*2.;float k=smoothstep(1.,0.,r);bool hot=max(c.r,max(c.g,c.b))>1.05;float o=k*k*a;gl_FragColor=vec4(c*o,hot?0.:o);}' })); smoke.frustumCulled = false; smoke.renderOrder = 5; scene.add(smoke);
function puff(p, v, size, life, col, a, grow = 2, g = 0) { const q = ps[pi]; Object.assign(q, { p: [...p], v, s: size, l: life, m: life, a, grow, g }); pcol.set(col, pi * 3); pi = (pi + 1) % PN; }
function drawPuffs(dt) { ps.forEach((q, i) => { if (q.l > 0) { q.l -= dt; q.v[1] -= q.g * dt; for (let k = 0; k < 3; k++) { q.p[k] += q.v[k] * dt; ppos[i * 3 + k] = q.p[k]; } const t = Math.max(0, q.l / q.m); pdat[i * 2] = q.s * (1 + q.grow * (1 - t)); pdat[i * 2 + 1] = q.a * t; } else pdat[i * 2] = pdat[i * 2 + 1] = 0; }); for (const k of ['position', 'dat', 'col']) pg.attributes[k].needsUpdate = true; }
const RN = 900, rp = new Float32Array(RN * 6), rs = Array.from({ length: RN }, () => [rnd(-16, 16), rnd(-3, 9), rnd(-16, 16)]), weather = new THREE.LineSegments(new THREE.BufferGeometry().setAttribute('position', new THREE.BufferAttribute(rp, 3)), new THREE.LineBasicMaterial({ transparent: true, depthWrite: false })); weather.frustumCulled = false; scene.add(weather);
const lastCam = new THREE.Vector3(), camV = new THREE.Vector3();
function drawWeather(dt) { if (!weather.visible) return; const rain = W.th.rain, c = cam.position; camV.subVectors(c, lastCam).divideScalar(Math.max(.001, dt)); if (camV.length() > 140) camV.set(0, 0, 0); lastCam.copy(c); const fall = rain ? -13 : -2.4, w = (v, r) => ((v + r) % (2 * r) + 2 * r) % (2 * r) - r, L = rain ? .028 : .012;
  rs.forEach((q, i) => { q[1] += fall * dt; if (!rain) q[0] += Math.sin(q[2] + clock / 900) * dt; const x = c.x + w(q[0] - c.x, 16), y = c.y + w(q[1] - c.y, 7), z = c.z + w(q[2] - c.z, 16); rp.set([x, y, z, x - camV.x * L, y - (fall + camV.y) * L + (rain ? 0 : .03), z - camV.z * L], i * 6); }); weather.geometry.attributes.position.needsUpdate = true; }

/* ---------- Tyre marks ---------- */
const SK = 260, skp = new Float32Array(SK * 12), skid = new THREE.Mesh(new THREE.BufferGeometry(), new THREE.MeshBasicMaterial({ color: 0x050506, transparent: true, opacity: .42, depthWrite: false, polygonOffset: true, polygonOffsetFactor: -2, side: THREE.DoubleSide })); let ski = 0; const skl = [null, null];
{ const g = skid.geometry; g.setAttribute('position', new THREE.BufferAttribute(skp, 3)); const ix = []; for (let i = 0; i < SK; i++) ix.push(i * 4, i * 4 + 1, i * 4 + 2, i * 4 + 1, i * 4 + 3, i * 4 + 2); g.setIndex(ix); skid.frustumCulled = false; skid.renderOrder = 1; scene.add(skid); }
function mark(j, p) { const l = skl[j]; if (!p) { skl[j] = null; return; } if (!l) { skl[j] = { p, a: null }; return; } const dx = p[0] - l.p[0], dz = p[2] - l.p[2], n = Math.hypot(dx, dz); if (n < .5) return; if (n > 9) { skl[j] = { p, a: null }; return; } const w = .13 / n, e = [p[0] - dz * w, p[1], p[2] + dx * w, p[0] + dz * w, p[1], p[2] - dx * w], a = l.a || [l.p[0] - dz * w, l.p[1], l.p[2] + dx * w, l.p[0] + dz * w, l.p[1], l.p[2] - dx * w]; skp.set([...a, ...e], ski * 12); ski = (ski + 1) % SK; skid.geometry.attributes.position.needsUpdate = true; skl[j] = { p, a: e }; }

/* ---------- Placing cars ---------- */
const E = new THREE.Euler(0, 0, 0, 'YXZ'), V = new THREE.Vector3();
function pose(m, c, dt, mine) {
  const T = race.T, p = T.pos(c.s, c.d), H = T.yaw(c.s), back = c.traffic !== undefined && c.dir < 0;
  const g0 = T.ground(c.s - 1.3, c.d), g1 = T.ground(c.s + 1.3, c.d); let pitch = c.air ? -Math.atan2(c.vy, Math.max(20, c.v)) * .55 : g0 !== null && g1 !== null ? -Math.atan2(g1 - g0, 2.6) : m.rotation.x;
  m.rotation.order = 'YXZ'; m.position.set(p[0], c.y, p[2]); const k = Math.min(1, dt * (c.air ? 3 : 14)) || 1; m.rotation.set(m.rotation.x + (pitch - m.rotation.x) * k, H - c.psi - (c.slip || 0) + (back ? Math.PI : 0), 0);
  const roll = mine ? clamp((c.g || 0) * .0017 + (c.slipV || 0) * .02, -.09, .09) : clamp((c.psi || 0) * .3 + (c.slip || 0) * .08, -.07, .07); m.inner.rotation.z += (roll - m.inner.rotation.z) * Math.min(1, dt * 8); m.bump = (m.bump || 0) * Math.exp(-dt * 7); if (c.landed > .3) m.bump = .1; m.inner.position.y = -m.bump + (c.air ? .05 : 0) + (state === 'race' && c.v > 8 ? Math.sin(clock * .05 + c.s) * .003 : 0);
  if (c.roll || c.spin > 0) { const a = (c.roll || 0) * Math.PI * 2 * (c.rollSide || 1); m.rotation.z = a; m.position.y += .7 * (1 - Math.cos(a)); m.position.x += Math.cos(H) * .7 * Math.sin(a); m.position.z -= Math.sin(H) * .7 * Math.sin(a); if (c.spin > 0) m.rotation.y -= c.spinSide * (1 - c.spin / c.spinT) * Math.PI * 2; }
  m.wheels.forEach(w => { w.spin.rotation.x += c.v * dt / .36; if (w.front) w.rotation.y = mine ? -steer * .35 + (c.slip || 0) : -(c.psi || 0) * 2; });
  const gr = T.ground(c.s, c.d); m.blob.visible = gr !== null && !c.roll; if (m.neon) m.neon.visible = !c.air; if (gr !== null) { m.blob.position.y = gr - c.y + .035; m.blob.scale.set(3.1, 6, 1); }
}
function place(dt) {
  pose(me, race.p, dt, true); race.rivals.forEach((c, i) => { pose(rivals[i], c, dt); rivals[i].visible = Math.abs(c.s - race.p.s) < 420; rivals[i].lod(state !== 'menu' && Math.abs(c.s - race.p.s) > 26); rivals[i].brake(Math.abs(race.T.curve(c.s)) > .005); });
  race.traffic.forEach((c, i) => { const m = civs[i]; if (c.out) { tumble(m, c, dt); return; } m.fly = null; m.visible = c.s > 0 && Math.abs(c.s - race.p.s) < 420; if (m.visible) pose(m, c, dt); });
  race.cops.forEach((c, i) => { const m = cops[i]; if (c.out) { m.visible = !!m.fly; tumble(m, c, dt); return; } m.fly = null; m.visible = Math.abs(c.s - race.p.s) < 420; if (m.visible) { pose(m, c, dt); m.flash((clock / 130 + i | 0) % 2); } });
  W.update(race, dt, me.position.x, me.position.z);
}
function tumble(m, c, dt) { if (m.fly) { m.fly[1] -= 16 * dt; m.position.x += m.fly[0] * dt; m.position.y += m.fly[1] * dt; m.position.z += m.fly[2] * dt; m.rotation.y += m.fly[3] * dt; m.rotation.z += m.fly[4] * dt; const y = race.T.at(race.T.y, c.s); m.blob.visible = false; if (m.position.y < y + .3 && m.fly[1] < 0 && Math.abs(c.d) < 9) { m.position.y = y + .3; m.fly[1] *= -.3; m.fly[0] *= .8; m.fly[2] *= .8; m.fly[3] *= .7; m.fly[4] *= .4; } } }

/* ---------- Sound ---------- */
let ac, fx, snd, music, siren, sg, nb, revT = 0, lastGear = 1, wasDrift = false;
// iPhones mute web sound while the ringer is on silent unless the page counts as media playback
let quiet; function asMedia() { try { if (navigator.audioSession) navigator.audioSession.type = 'playback'; } catch (e) {}
  if (/iP(hone|ad|od)|Macintosh/.test(navigator.userAgent) && navigator.maxTouchPoints > 0) { if (!quiet) { const n = 8000, b = new Uint8Array(44 + n).fill(128), v = new DataView(b.buffer), w = (o, t) => [...t].forEach((c, i) => b[o + i] = c.charCodeAt(0)); w(0, 'RIFF'); v.setUint32(4, 36 + n, true); w(8, 'WAVEfmt '); v.setUint32(16, 16, true); v.setUint16(20, 1, true); v.setUint16(22, 1, true); v.setUint32(24, 8000, true); v.setUint32(28, 8000, true); v.setUint16(32, 1, true); v.setUint16(34, 8, true); w(36, 'data'); v.setUint32(40, n, true); quiet = new Audio('data:audio/wav;base64,' + btoa(String.fromCharCode(...b))); quiet.loop = true; quiet.setAttribute('playsinline', ''); } if (quiet.paused) quiet.play().catch(() => {}); } }
function audio() { asMedia(); if (ac) { if (ac.state !== 'running') ac.resume().catch(() => {}); return; } const A = window.AudioContext || window.webkitAudioContext; if (!A) return; ac = new A(); if (ac.state !== 'running') ac.resume().catch(() => {}); fx = ac.createDynamicsCompressor(); fx.threshold.value = -9; fx.ratio.value = 8; fx.attack.value = .003; fx.release.value = .16; const master = ac.createDynamicsCompressor(), fg = ac.createGain(); master.threshold.value = -4; master.ratio.value = 20; master.knee.value = 2; master.attack.value = .002; master.release.value = .1; master.connect(ac.destination); fg.gain.value = .66; fx.connect(fg).connect(master); // effects, then a limiter shared with the music
  siren = ac.createOscillator(); siren.type = 'triangle'; sg = ac.createGain(); sg.gain.value = 0; siren.connect(sg).connect(fx); siren.start();
  nb = ac.createBuffer(1, ac.sampleRate * 2, ac.sampleRate); const d = nb.getChannelData(0); for (let i = 0; i < d.length; i++) d[i] = Math.random() * 2 - 1;
  snd = CarSound(ac, fx); snd.car(CARS[save.car].id);
  const mg = ac.createGain(); mg.gain.value = .74; mg.connect(master); music = Beats(ac, mg); music.onsong = n => { save.song = music.i; store(); $('mname').textContent = n; if (state !== 'menu') { const t = $('track'); t.textContent = n; t.className = ''; void t.offsetWidth; t.className = 'go'; } }; tune2(); }
// Start or stop the playlist to match the settings
function tune2() { if (!music) return; const want = save.music && !save.mute; if (want && !music.on) music.play(save.song); else if (!want && music.on) music.stop(); }
// Phones that support vibration also get the rumble in the hand
let buzzT = 0; const buzz = ms => { if (!calm && !save.mute && navigator.vibrate && clock > buzzT) { buzzT = clock + ms + 60; navigator.vibrate(ms); } };
function hit(v, f, len) { if (!ac || save.mute) return; const s = ac.createBufferSource(), g = ac.createGain(), q = ac.createBiquadFilter(), t = ac.currentTime; s.buffer = nb; q.frequency.setValueAtTime(f, t); q.frequency.exponentialRampToValueAtTime(70, t + len); g.gain.setValueAtTime(v, t); g.gain.exponentialRampToValueAtTime(.001, t + len); s.connect(q).connect(g).connect(fx); s.start(t, Math.random(), len); }
function beep(f, len = .18) { if (!ac || save.mute) return; const o = ac.createOscillator(), g = ac.createGain(), t = ac.currentTime; o.frequency.value = f; g.gain.setValueAtTime(.16, t); g.gain.exponentialRampToValueAtTime(.001, t + len); o.connect(g).connect(fx); o.start(); o.stop(t + len); }
function sound(p) { if (!ac) return; const t = ac.currentTime, on = state === 'race' && !save.mute; { const d = Math.min(...race.cops.filter(c => !c.out && c.mode !== 'gone').map(c => Math.abs(c.s - p.s)), 999), live = race.police === 'offer' || race.police.startsWith('chas'); sg.gain.setTargetAtTime(on && live ? .05 * clamp(1.2 - d / 200, 0, 1) : 0, t, .1); siren.frequency.setTargetAtTime(clock % 900 < 450 ? 980 : 640, t, .09); }
  const menu = state === 'menu'; if (menu) { if (revT > 0) revT -= 1 / 60; rpm += ((revT > .75 ? .95 : revT > .5 ? .35 : revT > .15 ? 1 : .1) - rpm) * .13; }
  const run = !save.mute && (state === 'race' || state === 'end' && endT < 4 || menu && revT > 0), live = state === 'race';
  if (live && race.t > 0) { if (gear !== lastGear && !p.air) snd.shift(t, gear > lastGear); lastGear = gear; if (brakeOn && !wasBrake && p.v > 20 && !p.air) snd.pops(t, 2, .7); wasBrake = brakeOn; }
  const other = (c, key, rival) => { const ds = c.s - p.s, v = c.v * (c.dir || 1); return { key, ds, dd: c.d - p.d, close: (p.v - v) * Math.sign(ds), rival, v: c.v }; };
  const cars = menu ? [] : [...race.traffic.filter(c => c.s > 0 && !c.out).map(c => other(c, 't' + c.traffic + '-' + (c.trip || 0), false)), ...race.rivals.map(c => other(c, 'r' + c.rival, true))];
  if (live && !save.mute) for (const c of race.traffic) { const a = c.s - p.s; if (c.dir < 0 && !c.out && a > 12 && a < 75 && Math.abs(c.d - p.d) < 2.6 && c.honk !== c.look + c.d) { c.honk = c.look + c.d; snd.horn(t, .3, (c.d - p.d) / 5); } }
  snd.update(t, { on: run, rpm, load: menu ? (revT > .75 || revT > .15 && revT <= .5 ? 1 : .1) : !live ? .1 : race.t < 0 ? (revving() ? 1 : .1) : brakeOn && !race.drift ? .08 : 1, v: menu ? 0 : p.v, slide: live ? race.slide || 0 : 0, wet: race.T.def.wet || 0, rough: rough(p), air: p.air, boost: (race.boosting || race.surge > .5) && live, scrape: race.scrape && live, city: menu ? 0 : W.th.tokyo ? 1 : W.th.night ? .75 : .15, cars }); }
let wasBrake = false; const revving = () => { const f = ((race.t % 1) + 1) % 1; return f > .08 && f < .5; }; // throttle blips on the start line
// How violently the car is sliding, 0 to 1. Rain brings it on sooner.
const rough = p => state !== 'race' || p.air ? 0 : clamp(((race.slide || 0) - mix(.5, .38, race.T.def.wet || 0)) * 2.2, 0, 1) * (1 + .5 * (race.T.def.wet || 0)) / 1.5;

/* ---------- Events ---------- */
// The rush when a shape gives a kick of speed
function whoosh(k) { hit(.25 + k * .45, 900 + k * 700, .3 + k * .5); shake = Math.max(shake, k * .45); if (k > .9) buzz(40); }
function call(t, n) { const c = $('call'); c.textContent = t; if (n) { const s = document.createElement('small'); s.textContent = '+' + n.toLocaleString('en-US'); c.append(s); } c.className = ''; void c.offsetWidth; c.className = 'go'; }
const hint = t => { $('hint').textContent = ''; if (t) { const s = document.createElement('span'); s.textContent = t; $('hint').append(s); } };
const sparks = (x, n, k = 1) => { for (let i = 0; i < n; i++) { const H = race.T.yaw(race.p.s); puff([x[0], x[1] + .4, x[2]], [Math.sin(H) * race.p.v * .6 + rnd(-5, 5) * k, rnd(1, 6) * k, Math.cos(H) * race.p.v * .6 + rnd(-5, 5) * k], .16, rnd(.2, .5), [7, 3.4, .9], 1, 0, 14); } };
function events() {
  const p = race.p, T = race.T; for (const e of race.events) {
    if (e.type === 'count') { call(e.n); beep(440); } else if (e.type === 'go') { call('Go!'); beep(880, .4); snd && !save.mute && snd.chirp(ac.currentTime, 1); setTimeout(() => hint(''), 3500); }
    else if (e.type === 'land') { shake = Math.min(1.5, e.air * .6); snd && !save.mute && snd.chirp(ac.currentTime, Math.min(1, e.air * .5)); hit(.4 + e.air * .15, 300, .3 + e.air * .15); call(e.air > 1.6 ? `Huge air! ${e.air.toFixed(1)}s` : e.air > 1 ? `Big air! ${e.air.toFixed(1)}s` : 'Air'); if (e.air > 1.6) { sparks(T.pos(p.s - 1, p.d), 34, 1.8); for (let i = 0; i < 26; i++) { const a = i / 26 * 6.283, q = T.pos(p.s, p.d); puff([q[0] + Math.cos(a), p.y + .3, q[2] + Math.sin(a)], [Math.cos(a) * 13 + Math.sin(T.yaw(p.s)) * p.v * .7, .8, Math.sin(a) * 13 + Math.cos(T.yaw(p.s)) * p.v * .7], 1.4, .9, [.55, .57, .6], .3, 2.5); } } const q = T.pos(p.s, p.d); for (let i = 0; i < 14; i++) puff([q[0] + rnd(-1, 1), p.y + .2, q[2] + rnd(-1, 1)], [rnd(-3, 3), rnd(.5, 2), rnd(-3, 3)], 1, .8, [.5, .52, .55], .22, 2); }
    else if (e.type === 'smash') { const H = T.yaw(p.s); e.o.parts.forEach(m => loose.push({ m, v: [Math.sin(H) * p.v * rnd(.7, 1.2) + rnd(-5, 5), rnd(4, 9), Math.cos(H) * p.v * rnd(.7, 1.2) + rnd(-5, 5)], w: [rnd(-9, 9), rnd(-9, 9), rnd(-9, 9)], t: 0 })); const q = T.pos(e.o.s, e.o.d); for (let i = 0; i < 10; i++) puff([q[0], q[1] + 1, q[2]], [rnd(-4, 4) + Math.sin(H) * p.v * .5, rnd(0, 4), rnd(-4, 4) + Math.cos(H) * p.v * .5], .7, .7, [.42, .36, .28], .4, 2, 2); shake = Math.max(shake, .3); hit(.35, 1500, .35); }
    else if (e.type === 'wall') { const g = e.g, H = g.yaw, base = g.group.position; g.broken = true; g.pieces.forEach(([x, y, w, h, c], i) => { if (i % 3 === 2 && Math.abs(x + p.d) > 6) return; const m = new THREE.Mesh(chunk, tintMat(c)); m.scale.set(w * .92, h * .92, 1.6); m.rotation.y = H; m.position.set(base.x + Math.cos(H) * x, base.y + y, base.z - Math.sin(H) * x); m.castShadow = true; W.group.add(m); const k = e.power * clamp(1.25 - Math.abs(x + p.d) / 9, .15, 1.1), out = x + p.d; loose.push({ m, v: [Math.sin(H) * k + Math.cos(H) * out * 1.4, rnd(3, 10), Math.cos(H) * k - Math.sin(H) * out * 1.4], w: [rnd(-6, 6), rnd(-4, 4), rnd(-6, 6)], t: 0 }); }); const q = T.pos(g.s, p.d); for (let i = 0; i < 26; i++) puff([q[0] + rnd(-3, 3), q[1] + rnd(0, 5), q[2] + rnd(-3, 3)], [rnd(-5, 5) + Math.sin(H) * 12, rnd(0, 5), rnd(-5, 5) + Math.cos(H) * 12], 2, 1.4, [.45, .45, .45], .4, 2.5, 1); sparks(q, 30, 2); shake = 1.7; buzz(180); hit(.95, 1100, 1); call('Crashed!'); }
    else if (e.type === 'thread') { call(e.perfect ? 'Perfect fit!' : 'Through!', e.n); beep(e.perfect ? 1180 : 880, .2); whoosh(e.perfect ? 1 : .35); }
    else if (e.type === 'token') { beep(1320, .12); beep(1760, .16); call(e.gold ? 'Mega boost!' : 'Speed boost', e.n); if (e.gold) { whoosh(1); beep(2093, .3); } else whoosh(.35); } else if (e.type === 'ring') { call('Ring of fire!', e.n); whoosh(1); beep(1046, .3); beep(1568, .4); e.g.ring.m.visible = false; const q = me.position; for (let i = 0; i < 40; i++) puff([q.x, q.y + .6, q.z], [rnd(-9, 9) + Math.sin(T.yaw(p.s)) * 40, rnd(-7, 9), rnd(-9, 9) + Math.cos(T.yaw(p.s)) * 40], .8, .7, [7, 2.6, .5], .8, 1); }
    else if (e.type === 'drift') { call('Drift', e.n); beep(1175, .15); }
    else if (e.type === 'jump') { shake = Math.max(shake, .5); hit(.5, 420, .5); }
    else if (e.type === 'roll') { call('Barrel roll!'); beep(988, .25); } else if (e.type === 'botch') { call('Bad landing!'); shake = 1.4; hit(.8, 700, .8); sparks(T.pos(p.s, p.d), 40, 1.6); }
    else if (e.type === 'offer') offer(); else if (e.type === 'answer') { $('offer').hidden = true; call(e.pay ? 'Paid off' : 'Run!'); if (e.pay) beep(300, .3); }
    else if (e.type === 'pitwarn') { call(e.side > 0 ? 'Cop on your right!' : 'Cop on your left!'); beep(700, .1); } else if (e.type === 'dodge') call('Dodged!');
    else if (e.type === 'pit') { shake = 1.2; buzz(150); hit(.8, 800, .8); sparks(T.pos(p.s - 1.5, p.d), 26, 1.3); call('Spun out!'); } else if (e.type === 'escaped') { call('You lost them!'); beep(784, .3); beep(1175, .5); }
    else if (e.type === 'takedown' || e.type === 'copcrash') { const m = cops[e.c.cop], H = T.yaw(p.s), k = e.side || (Math.random() < .5 ? -1 : 1); m.fly = [Math.sin(H) * e.c.v * .8 - Math.cos(H) * k * 9, 7, Math.cos(H) * e.c.v * .8 + Math.sin(H) * k * 9, -k * 5, k * 4]; if (e.o) civs[e.o.traffic].fly = [Math.sin(H) * 30, 7, Math.cos(H) * 30, 4, 2]; if (e.type === 'takedown') { shake = .8; sparks(T.pos(p.s, p.d + k), 24, 1.5); call('Takedown!'); } hit(.6, 900, .7); }
    else if (e.type === 'wreck') { const m = civs[e.c.traffic], H = T.yaw(p.s), sx = -Math.cos(H) * e.side, sz = Math.sin(H) * e.side; m.fly = [Math.sin(H) * e.power * .75 + sx * 7, 6 + e.power * .05, Math.cos(H) * e.power * .75 + sz * 7, -e.side * rnd(3, 6), e.side * rnd(2, 5)]; shake = .9; hit(.7, 900, .7); sparks(T.pos(p.s + 2, p.d), 26, 1.6); call('Wrecked!'); }
    else if (e.type === 'bump' && e.power > 2 || e.type === 'rub') { shake = Math.max(shake, .25); hit(.3, 700, .25); sparks(T.pos(p.s, p.d + (e.side || 0) * -1), 8); }
    else if (e.type === 'near') { call('Near miss'); if (snd && !save.mute && Math.random() < .6) snd.horn(ac.currentTime, .28, Math.random() - .5); } else if (e.type === 'fell') { snap = true; call('Too slow!'); hit(.5, 400, .8); }
    else if (e.type === 'finish') { state = 'end'; endT = 0; const best = save.times[race.T.def.id]; race.record = !best || race.time < best; if (race.record) save.times[race.T.def.id] = race.time; race.won = race.cash(); race.total = race.won.reduce((a, q) => a + q[1], 0); save.cash += race.total; $('offer').hidden = true; store(); call(race.place === 1 ? 'Winner!' : 'Finish'); beep(1046, .5); }
  }
}
const chunk = new THREE.BoxGeometry(1, 1, 1), tints = {}; chunk.setAttribute('color', new THREE.Float32BufferAttribute(new Array(72).fill(1), 3));
const tintMat = c => { const k = W.th.id + c; if (!tints[k]) { tints[k] = W.wallMat.clone(); tints[k].color.multiply(new THREE.Color(...c)); } return tints[k]; };
function offer() { const n = race.tokens(), ok = n >= BRIBE; $('otext').textContent = ok ? 'Pay all your boost and they wave you through. Run, and they hunt you to the finish.' : `They want at least ${BRIBE} boost tokens and you have ${n}. You have to run.`; $('pay').textContent = ok ? `Pay ${n} boost` : `Need ${BRIBE} boost`; $('pay').disabled = !ok; $('offer').hidden = false; hint(''); beep(520, .3); }
const answer = pay => { if (race.choose(pay)) events(); };
const clockText = t => { t = Math.max(0, t); return `${Math.floor(t / 60)}:${(t % 60).toFixed(2).padStart(5, '0')}`; };

/* ---------- Dials ---------- */
const D = $('dial').getContext('2d'), M = $('map').getContext('2d'); let boardKey, chainKey, mapPts, shownPlace, shownTime;
function drawMapBase() { mapPts = Array.from(race.T.x, (x, i) => [x, race.T.z[i]]); }
// The parts of the dial that never change, drawn once
let face; const dialFace = () => { if (face && face.ok) return face; face = document.createElement('canvas'); face.width = face.height = 360; face.ok = document.fonts ? document.fonts.check('600 21px "Saira Condensed"') : true; const D = face.getContext('2d'), a0 = Math.PI * .78, a1 = Math.PI * 2.02; D.translate(180, 180); const g = D.createRadialGradient(0, 0, 20, 0, 0, 170); g.addColorStop(0, 'rgba(4,7,10,.78)'); g.addColorStop(.75, 'rgba(4,7,10,.5)'); g.addColorStop(1, 'rgba(4,7,10,0)'); D.fillStyle = g; D.beginPath(); D.arc(0, 0, 170, 0, 7); D.fill();
  D.font = '600 21px Saira Condensed,Arial Narrow,Arial'; D.textAlign = 'center'; D.textBaseline = 'middle'; for (let i = 0; i <= 9; i++) { const q = a0 + (a1 - a0) * i / 9, c = Math.cos(q), s = Math.sin(q); D.strokeStyle = D.fillStyle = i > 7 ? '#ff5a66' : '#fff'; D.lineWidth = 3; D.beginPath(); D.moveTo(c * 134, s * 134); D.lineTo(c * 122, s * 122); D.stroke(); D.fillText(i, c * 105, s * 105); } return face; };
function hud(dt) {
  const p = race.p, mph = p.v * 2.237, top = race.car.top * 2.237, bands = [0, .2, .36, .52, .68, .85, 1.35]; const held = race.drift ? 1 : 0; let g1 = 1; while (g1 < 6 && mph > bands[g1] * top * (g1 < gear + held ? .95 : 1)) g1++; gear = Math.max(1, g1 - held); // a drift is held one gear lower
  const want = race.t < 0 ? (revving() ? .97 : .16) : clamp((mph / top - bands[gear - 1] * .55) / (bands[gear] - bands[gear - 1] * .55) + (p.air ? .18 : 0), .12, 1); rpm += (want - rpm) * Math.min(1, dt * (race.t < 0 ? 7 : 11));
  if (shownPlace !== race.place) { shownPlace = race.place; $('place').firstChild.textContent = race.place; } const tt = clockText(state === 'end' ? race.time : race.t); if (tt !== shownTime) $('time').textContent = shownTime = tt;
  if (hudN++ % 2 || snap) {
  const a0 = Math.PI * .78, a1 = Math.PI * 2.02, a = a0 + (a1 - a0) * rpm; D.clearRect(0, 0, 360, 360); D.drawImage(dialFace(), 0, 0); D.save(); D.translate(180, 180);
  const arc = (r, w, c, s, e, sh) => { D.strokeStyle = c; D.lineWidth = w; D.shadowColor = sh || 'transparent'; D.shadowBlur = sh ? 18 : 0; D.beginPath(); D.arc(0, 0, r, s, e); D.stroke(); D.shadowBlur = 0; };
  arc(142, 7, 'rgba(255,255,255,.22)', a0, a1); arc(142, 7, '#2f8dff', a0, Math.max(a0 + .01, a), '#2f8dff'); arc(142, 7, '#ff2f3f', a0 + (a1 - a0) * .86, a1);
  D.textAlign = 'center'; D.textBaseline = 'middle';
  D.save(); D.rotate(a); D.fillStyle = '#ff3b2f'; D.shadowColor = '#ff3b2f'; D.shadowBlur = 12; D.fillRect(62, -2.5, 72, 5); D.restore();
  D.fillStyle = '#fff'; D.font = 'italic 800 74px Saira Condensed,Arial Narrow,Arial'; D.fillText(Math.round(mph), 0, 2); D.font = '600 22px Saira Condensed,Arial Narrow,Arial'; D.globalAlpha = .75; D.fillText('mph', 0, 44); D.globalAlpha = 1; D.font = 'italic 800 38px Saira Condensed,Arial Narrow,Arial'; D.fillText(gear, 0, 80);
  for (let i = 0; i < 5; i++) { const e = .95 - i * .34, w = .3, f = clamp(p.nitro / TOKEN - i, 0, 1); arc(160, 13, 'rgba(255,255,255,.2)', e - w, e); if (f > .02) arc(160, 13, f < .98 ? 'rgba(57,198,255,.45)' : race.boosting ? '#fff' : '#39c6ff', e - w * f, e, f > .97 && '#39c6ff'); } D.restore(); }
  $('heat').hidden = race.police !== 'chasing'; if (race.police === 'offer') $('otime').firstChild.style.width = clamp((race.T.stop - 15 - p.s) / 200, 0, 1) * 100 + '%'; const bl = p.air ? 'Roll' : 'Drift'; if ($('brake').textContent !== bl) $('brake').textContent = bl;
  { const l = race.board(), key = l.map(q => q.name + Math.floor(q.score / 10)).join(); if (key !== boardKey) { boardKey = key; $('board').innerHTML = l.map((q, i) => `<li${q.you ? ' class="you"' : ''}><i>${i + 1}</i><span>${q.name}</span><b>${q.score.toLocaleString('en-US')}</b></li>`).join(''); }
    const ch = race.chain >= 50 ? Math.round(race.chain / 10) * 10 : 0; if (ch !== chainKey) { chainKey = ch; $('chain').textContent = ch ? 'Drift ' + ch.toLocaleString('en-US') : ''; } }
  // Minimap turns with the car
  if (hudN % 2) return;
  const H = race.T.yaw(p.s), c = race.T.pos(p.s, p.d), k = .42, co = Math.cos(H), si = Math.sin(H), m = (x, z) => { const X = x - c[0], Z = z - c[2]; return [(-X * co + Z * si) * k, -(X * si + Z * co) * k + 24]; }; M.clearRect(0, 0, 240, 240); M.save(); M.translate(120, 120); M.beginPath(); M.arc(0, 0, 112, 0, 7); M.fillStyle = 'rgba(6,14,20,.72)'; M.fill(); M.strokeStyle = 'rgba(150,200,220,.6)'; M.lineWidth = 3; M.stroke(); M.clip();
  const i0 = Math.max(0, Math.floor(p.s / 3) - 100), i1 = Math.min(mapPts.length - 1, i0 + 260); for (const [w, col] of [[18, 'rgba(120,160,180,.4)'], [11, '#dfeaf0']]) { M.strokeStyle = col; M.lineWidth = w; M.lineJoin = 'round'; M.beginPath(); for (let i = i0; i <= i1; i += 4) M.lineTo(...m(...mapPts[i])); M.stroke(); }
  const dot = (s, d, col, r) => { const q = race.T.pos(s, d), [x, y] = m(q[0], q[2]); M.fillStyle = col; M.beginPath(); M.arc(x, y, r, 0, 7); M.fill(); }; dot(race.T.finish, 0, '#36e07a', 9); race.rivals.forEach(r => dot(r.s, r.d, '#ff3b4a', 7)); const bc = clock % 400 < 200 ? '#ff2038' : '#2f6bff'; race.cops.forEach(q => { if (!q.out && q.mode !== 'gone') dot(q.s, q.d, bc, 7); }); M.fillStyle = '#1a7bff'; M.strokeStyle = '#fff'; M.lineWidth = 3; M.beginPath(); [[0, 10], [10, 36], [0, 30], [-10, 36]].forEach(q => M.lineTo(...q)); M.closePath(); M.fill(); M.stroke(); M.restore();
}

/* ---------- Camera ---------- */
const eye = new THREE.Vector3(), aim = new THREE.Vector3(), wE = new THREE.Vector3(), wA = new THREE.Vector3(); let wasAir = false, camYaw = 0, camY = 0;
function camera(dt) {
  const p = race.p, T = race.T, asp = innerWidth / innerHeight, tall = asp < .9, m = me.position; let f;
  if (state === 'menu') { if (!calm) orbit += dt * .12; const H = T.yaw(p.s) + Math.PI + .62 + Math.sin(orbit) * .5, wide = innerWidth >= 800 || !tall; f = tall ? 58 : 46;
    // Centre the car in the space the garage panel leaves, far enough back that all of it fits
    const box = $('menu').querySelector('section').getBoundingClientRect(), head = $('menu').querySelector('h1').getBoundingClientRect().bottom, room = wide ? innerWidth - box.width : innerWidth, d = Math.max(5.6, 6.2 * innerHeight / (room * 2 * Math.tan(f * Math.PI / 360)));
    eye.set(m.x + Math.sin(H) * d, m.y + 1.35, m.z + Math.cos(H) * d); aim.set(m.x, m.y + .6, m.z);
    cam.setViewOffset(innerWidth, innerHeight, wide ? box.width / 2 : 0, wide ? 0 : innerHeight / 2 - (head + box.top) / 2, innerWidth, innerHeight); snap = true; }
  else { cam.clearViewOffset(); const H = T.yaw(p.s + 3) - p.psi * .5 - p.slip * .3, k = snap ? 1 : 1 - Math.exp(-dt * 6.5), ky = snap ? 1 : 1 - Math.exp(-dt * (p.air ? 5 : 11)), sp = p.v / 64; let dH = Math.atan2(Math.sin(H - camYaw), Math.cos(H - camYaw)); camYaw += dH * k; camY += (m.y - camY) * ky; snap = false;
    if (state === 'end') { orbit += dt * .5; const a = T.yaw(p.s) + Math.PI - Math.min(2.4, endT * .8), d = 6.5; eye.set(m.x + Math.sin(a) * d, m.y + 1.5, m.z + Math.cos(a) * d); aim.set(m.x, m.y + .7, m.z); f = 55; }
    else { const d = (tall ? 5.9 : 4.9) + sp * .7 + (race.boosting ? .8 : 0), h = (tall ? 2.0 : 1.62) + (p.air ? Math.min(1, p.airT) * .7 : 0); const cy = camYaw + cin * cinSide * .95, cd = d + cin * 2.6, ah = 7 * (1 - cin * .93); eye.set(m.x - Math.sin(cy) * cd, mix(camY + h, m.y - .5, cin * .85), m.z - Math.cos(cy) * cd); aim.set(m.x + Math.sin(camYaw) * ah, camY + (tall ? .05 : .85), m.z + Math.cos(camYaw) * ah); f = (tall ? 72 : 60) + sp * 11 + Math.max(race.boosting ? 8 : 0, (race.surge || 0) * 10) + cin * 8; } }
  fov += (f - fov) * (snap ? 1 : Math.min(1, dt * 4)); if (Math.abs(cam.fov - fov) > .01) { cam.fov = fov; cam.updateProjectionMatrix(); }
  shake *= Math.exp(-dt * 5); cam.position.copy(eye); if (!calm && state === 'race') { const ro = rough(p), s = shake * .22 + Math.max(0, p.v - 45) * .00035 + ro * .02; if (ro > .25) { buzz(20 + 30 * ro); me.bump = Math.max(me.bump || 0, ro * .022 * (1 + Math.sin(clock * .11))); } cam.position.x += rnd(-s, s); cam.position.y += rnd(-s, s); cam.position.z += rnd(-s, s); } cam.lookAt(aim); if (state === 'race' && !calm) cam.rotateZ(-p.psi * .09 - (p.g || 0) * .0009 + cin * cinSide * .1); cam.updateMatrixWorld();
  if (state !== 'menu') [...rivals, ...cops, ...civs].forEach(c => { if (c.visible && c.position.distanceTo(cam.position) < 3.6) c.visible = false; }); // never block the view
  W.sky.position.copy(cam.position); W.sky.position.y -= 6;
  const q = W.th.sun[2]; sun.target.position.copy(m); const F = 18; sun.target.position.x += Math.sin(T.yaw(p.s)) * F; sun.target.position.z += Math.cos(T.yaw(p.s)) * F; sun.position.copy(sun.target.position).add(V.set(q[0] * 2, q[1] * 2, q[2] * 2));
}
// Big jumps swing the camera out to the side and low
function cinema(dt) { const p = race.p, g = race.T.gaps.findIndex(g => p.s > g.s0 - 1 && p.s < g.s1 + 30); if (g >= 0) cinSide = g % 2 ? -1 : 1; const on = !calm && state === 'race' && g >= 0 && p.air && p.vy > -10; cin += ((on ? 1 : 0) - cin) * Math.min(1, dt * (on ? 2.6 : 4.5)); }
function lights(dt) {
  { let c = null, b = 60; race.cops.forEach((q, i) => { const d = Math.abs(q.s - race.p.s); if (!q.out && d < b) { b = d; c = cops[i]; } }); blues.intensity = 0; if (c) { const r = (clock / 130 | 0) % 2; blues.color.set(r ? 0xff1020 : 0x1840ff); blues.intensity = W.th.night ? 26 : 12; blues.position.copy(c.position); blues.position.y += 2.2; } }
  const p = race.p, m = me.position, H = me.rotation.y, night = W.th.night;
  if (night) { const near = W.lamps.map(l => [Math.abs(l[0] - p.s), l]).sort((a, b) => a[0] - b[0]); [lampA, lampB].forEach((l, i) => { const q = near[i]; l.position.set(q[1][1], q[1][2] - .6, q[1][3]); l.color.copy(lin(q[1][4])); l.intensity = 11 * clamp(1.4 - q[0] / 30, 0, 1); l.distance = 26; }); }
  else lampA.intensity = lampB.intensity = 0;
  beam.intensity = night ? 13 : 0; beam.position.set(m.x + Math.sin(H) * 1.9, m.y + .75, m.z + Math.cos(H) * 1.9); beam.target.position.set(m.x + Math.sin(H) * 24, m.y - .3, m.z + Math.cos(H) * 24);
  const hot = brakeOn && p.v > 8; under.color.set(race.boosting ? 0x3a8cff : 0xff1a08); under.intensity = race.boosting ? 9 : night ? (hot ? 6 : 1.6) : hot ? 2 : 0; under.position.set(m.x - Math.sin(H) * 2.9, m.y + .55, m.z - Math.cos(H) * 2.9); me.brake(hot);
}
function effects(dt) {
  const p = race.p, T = race.T, H = me.rotation.y, at = (x, y, z) => { V.set(x, y, z).applyEuler(E.set(me.rotation.x, H, 0)); return [me.position.x + V.x, me.position.y + V.y, me.position.z + V.z]; }, fw = [Math.sin(T.yaw(p.s)), 0, Math.cos(T.yaw(p.s))], n = dt * 60;
  if (state === 'menu') return;
  for (const k of [-1, 1]) {
    if (!p.air && p.v > 14 && (W.th.night || W.th.snow) && Math.random() < .55 * n) { const c = W.th.snow ? [.72, .78, .85] : [.16, .19, .22]; puff(at(k * .85, .12, -1.7), [fw[0] * p.v * .62 + rnd(-1, 1), rnd(.6, 2), fw[2] * p.v * .62 + rnd(-1, 1)], .4, .5, c, W.th.snow ? .34 : .3, 3.2, 1); }
    const sl = p.air ? 0 : race.slide || 0, wet = T.def.wet || 0; { const q = sl > .3 && state === 'race' ? at(k * .9, 0, -1.32) : null; if (q) q[1] = T.ground(p.s - 1.3, p.d) === null ? -99 : T.ground(p.s - 1.3, p.d) + .025; mark(k > 0 ? 1 : 0, q); } if (sl > .25) {
      if (wet < .6) { if (Math.random() < n) puff(at(k * .85, .15, -1.5), [fw[0] * p.v * .4 + rnd(-1, 1), rnd(.4, 1.4), fw[2] * p.v * .4 + rnd(-1, 1)], .8 + sl * .5, 1, [.7, .72, .74], .2 + .3 * sl, 3.5); }
      else for (let i = 0; i < 2; i++) if (Math.random() < n * sl) { const o = Math.sign(p.slip) || 1; puff(at(k * .9, .15, -1.5), [fw[0] * p.v * .6 + fw[2] * o * rnd(3, 9), rnd(1.5, 4.5), fw[2] * p.v * .6 - fw[0] * o * rnd(3, 9)], .45, .55, W.th.snow ? [.75, .8, .86] : [.36, .42, .5], .55, 3.4, 7); } // a fan of spray off the outside of the slide
    }
  }
  if (state === 'race') {
    const g = T.gates.find(g => g.s > p.s && g.s < p.s + 150), q = T.gaps.find(g => p.s > g.s0 - 170 && p.s < g.s0 + 60);
    if (g && !told.g && p.s > 60) { told.g = 1; hint('Shapes give speed. Gold gives the most'); setTimeout(() => hint(''), 3200); }
    if (q) { if (!told.j && p.s < q.s0 && race.police !== 'offer') { told.j = 1; hint(matchMedia('(pointer:coarse)').matches ? 'Tap Roll in the air for a barrel roll' : 'Press Down in the air for a barrel roll'); setTimeout(() => hint(''), 3400); }
      for (const k of [-1, 1]) if (Math.random() < n) { const a = T.pos(q.s0 - 2, k * (HW - .4)); puff([a[0], a[1] + 5, a[2]], [rnd(-1, 1), rnd(7, 13), rnd(-1, 1)], 1.3, .7, [6, 2.4, .5], .7, 1.2, -4); }
      if (!q.ring.got && Math.random() < n) { const a = rnd(0, 6.283), H = T.yaw(q.ring.s), c = T.pos(q.ring.s, q.ring.d); puff([c[0] + Math.cos(H) * Math.cos(a) * 3.6, q.ring.y + Math.sin(a) * 3.6, c[2] - Math.sin(H) * Math.cos(a) * 3.6], [0, rnd(1, 4), 0], .9, .6, [6, 2.2, .4], .7, .8, -3); } }
  }
  if (race.boosting || race.surge > .5) for (const q of me.pipes) for (let i = 0; i < 3; i++) puff(at(q[0], q[1], q[2] - i * .14 - rnd(0, .1)), [fw[0] * p.v, me.position.y * 0, fw[2] * p.v], .2 - i * .045, .045, i ? [1.2, 2.8, 9] : [5, 7, 10], .9, 0);
  if (race.scrape) sparks(T.pos(p.s + rnd(-1.5, 1.5), p.d + race.scrape), 2);
  loose = loose.filter(o => { o.t += dt; o.v[1] -= 16 * dt; const q = o.m.position; q.x += o.v[0] * dt; q.y += o.v[1] * dt; q.z += o.v[2] * dt; o.m.rotation.x += o.w[0] * dt; o.m.rotation.y += o.w[1] * dt; o.m.rotation.z += o.w[2] * dt; const y = T.at(T.y, p.s) + .4; if (q.y < y && o.v[1] < 0 && o.t < 3) { q.y = y; o.v[1] *= -.4; o.v[0] *= .75; o.v[2] *= .75; o.w = o.w.map(v => v * .6); } if (o.t > 4) { o.m.visible = false; return false; } return true; });
}

/* ---------- Drawing a frame ---------- */
const tm = new THREE.Matrix4(), BIAS = new THREE.Matrix4().set(.5, 0, 0, .5, 0, .5, 0, .5, 0, 0, .5, .5, 0, 0, 0, 1);
function draw() {
  const on = quality > 0 && (W.th.night || quality > 2 && W.th.wet < .3) ? (W.th.night ? 1 : .3) : 0; W.uniforms.on.value = on;
  if (on) { // mirror the scene in the road for wet reflections
    const y = race.T.at(race.T.y, race.p.s); mirror.projectionMatrix.copy(cam.projectionMatrix); mirror.matrixAutoUpdate = false;
    const e = cam.position, t = V.set(0, 0, -1).applyQuaternion(cam.quaternion).add(e); mirror.position.set(e.x, 2 * y - e.y, e.z); mirror.up.set(0, 1, 0).applyQuaternion(cam.quaternion); mirror.up.y *= -1; mirror.lookAt(t.x, 2 * y - t.y, t.z); mirror.updateMatrix(); mirror.updateMatrixWorld(true); mirror.matrixWorldInverse.copy(mirror.matrixWorld).invert();
    // a mirrored view flips left and right
    tm.makeScale(-1, 1, 1); mirror.projectionMatrixInverse.copy(mirror.projectionMatrix).invert(); W.uniforms.mR.value.copy(BIAS).multiply(mirror.projectionMatrix).multiply(mirror.matrixWorldInverse); W.uniforms.tR.value = null;
    const hide = [W.road, W.pools, weather, smoke, me.blob, me.neon, ...rivals.map(r => r.neon), W.shafts, skid, ...cops.map(r => r.blob), ...rivals.map(r => r.blob), ...[...rivals, ...cops, ...civs].filter(c => c.position.distanceTo(cam.position) > 110), ...W.cull.filter(q => Math.hypot(e.x - q[1], e.z - q[2]) > q[3] + 190).map(q => q[0])].filter(o => o && o.visible); hide.forEach(o => o.visible = false); rivals.forEach(c => { c.was = c.isFar; c.lod(true); }); const sh = R.shadowMap.autoUpdate; R.shadowMap.autoUpdate = false; R.setRenderTarget(refl); R.render(scene, mirror); R.shadowMap.autoUpdate = sh; hide.forEach(o => o.visible = true); rivals.forEach(c => c.lod(c.was)); W.uniforms.tR.value = refl.texture; }
  R.setRenderTarget(main); R.render(scene, cam);
  mBright.uniforms.t.value = main.texture; let src = null; pass(mBright, B[0][0]);
  B.forEach(([a, b], i) => { if (i) { mBlur.uniforms.t.value = B[i - 1][0].texture; mBlur.uniforms.d.value.set(0, 0); pass(mBlur, a); } for (let k = 0; k < 2; k++) { mBlur.uniforms.t.value = a.texture; mBlur.uniforms.d.value.set((1 + k) / a.width, 0); pass(mBlur, b); mBlur.uniforms.t.value = b.texture; mBlur.uniforms.d.value.set(0, (1 + k) / a.height); pass(mBlur, a); } });
  const u = mOut.uniforms; u.t.value = main.texture; u.a.value = B[0][0].texture; u.b.value = B[1][0].texture; u.c.value = B[2][0].texture; u.tm.value = clock % 1000 / 1000; u.asp.value = cam.aspect; u.sp.value = calm || state !== 'race' ? 0 : clamp((race.p.v - 22) / 42, 0, 1) * .8 + Math.max(race.boosting ? .7 : 0, (race.surge || 0) * .75); pass(mOut);
}
function size() { const cap = [.75, 1, 1.25, 1.5, 1.75, 2][quality], pr = Math.min(devicePixelRatio || 1, cap, Math.sqrt(2.6e6 / (innerWidth * innerHeight)) || 1), w = Math.round(innerWidth * pr), h = Math.round(innerHeight * pr); R.setPixelRatio(pr); R.setSize(innerWidth, innerHeight, false); main.setSize(w, h); refl.setSize(w >> 1, h >> 1); B.forEach(([a, b], i) => { a.setSize(Math.max(2, w >> i + 2), Math.max(2, h >> i + 2)); b.setSize(a.width, a.height); }); mOut.uniforms.px.value.set(.7 / w, .7 / h); cam.aspect = innerWidth / innerHeight; cam.updateProjectionMatrix(); smoke.material.uniforms.h.value = h * .8; }

function tick(real) {
  let dt = real; const p = race.p;
  if (state === 'race' || state === 'end') {
    const s = touch || (keys.R ? 1 : 0) - (keys.L ? 1 : 0); steer += (s - steer) * Math.min(1, real * (s ? 7 : 10)); brakeOn = !!(keys.B || keys.tb); boostOn = !!(keys.N || keys.tn);
    slow += ((race.police === 'offer' ? .62 : p.airT > .2 && p.vy > -9 && race.T.gapAt(p.s) ? .58 : 0) - slow) * Math.min(1, real * 7); dt *= 1 - slow; acc += dt;
    while (acc >= STEP) { acc -= STEP; const a = demo ? race.auto() : [steer, brakeOn, boostOn]; race.step(...a); if (demo) steer = a[0]; const l = p.landed; if (p.air && !wasAir && race.T.gaps.some(g => Math.abs(p.s - g.s0) < 4)) race.events.push({ type: 'jump' }); wasAir = p.air; events(); if (l > .3) me.bump = .12; }
    if (state === 'end') { endT += real; if (endT > 2.6 && $('result').hidden) results(); }
  }
  place(dt); lights(dt); effects(dt); drawPuffs(dt); cinema(real); camera(real); drawWeather(dt || .016); W.waterN.offset.x += dt * .02; W.waterN.offset.y += dt * .012; if (state !== 'menu') hud(real); sound(p);
}
function frame(now) { requestAnimationFrame(frame); if (game.hold) return; const ms = now - clock; clock = now; const real = Math.min(.05, ms / 1000); tick(real); draw();
  // Too slow? Lower the resolution one small step. If two steps change nothing, the device is limiting the frame rate itself (low power mode), so put the sharp picture back.
  if (steady || ms > 400 || document.hidden) return; times.push(ms); if (times.length < 70) return; const med = times.sort((a, b) => a - b)[35]; times = []; if (med < 20) { tries = 0; lastMed = 0; return; }
  if (lastMed && med > lastMed * .93) { if (++tries >= 2) { quality = Math.min(5, quality + 2); steady = true; size(); return; } } else tries = 0; lastMed = med; if (quality > 0) { quality--; size(); } else steady = true; }

/* ---------- Screens and controls ---------- */
function drawMenu() {
  const seg = (id, l, cur) => { $(id).innerHTML = l.map(([n, s], i) => `<button data-i="${i}" aria-pressed="${i === cur}">${n}${s ? `<small>${s}</small>` : ''}</button>`).join(''); }, c = CARS[save.car];
  seg('cars', CARS.map(c => [c.name, c.tag]), save.car); seg('tracks', TRACKS.map(t => [t.name, save.times[t.id] ? 'Best ' + clockText(save.times[t.id]) : 'No time yet']), save.track);
  $('cash').textContent = '$' + save.cash.toLocaleString('en-US'); const up = save.up[c.id] || {};
  $('ups').innerHTML = UPGRADES.map(u => { const n = up[u.id] || 0, cost = PRICES[n]; return `<button data-u="${u.id}" ${n >= 5 || save.cash < cost ? 'disabled' : ''} aria-label="${u.name}, level ${n} of 5${n < 5 ? ', upgrade for $' + cost : ''}">${u.name}<i>${[0, 1, 2, 3, 4].map(k => `<u class="${k < n ? 'y' : ''}"></u>`).join('')}</i><small>${n >= 5 ? 'Maxed' : '$' + cost}</small></button>`; }).join('');
  $('paints').innerHTML = PAINTS.map((q, i) => `<button data-i="${i}" aria-pressed="${i === save.paint}" aria-label="Paint ${i + 1}" style="background:#${q.toString(16).padStart(6, '0')}"></button>`).join(''); $('sound').classList.toggle('off', save.mute); $('sound').setAttribute('aria-pressed', !save.mute); $('mname').textContent = Beats.SONGS[save.song % Beats.SONGS.length].name; $('mplay').classList.toggle('off', !save.music); $('mplay').setAttribute('aria-pressed', save.music);
}
const show = id => ['menu', 'hud', 'result'].forEach(k => $(k).hidden = k !== id);
const busy = f => { $('load').querySelector('span').textContent = 'Building the track'; $('load').hidden = false; setTimeout(() => { f(); clock = performance.now(); times = []; lastMed = 0; $('load').hidden = true; }, 30); };
function menu() { state = 'menu'; show('menu'); keys = {}; touch = 0; load(); drawMenu(); }
function start() { audio(); busy(() => { load(); state = 'race'; show('hud'); acc = 0; snap = true; rpm = .1; hint(matchMedia('(pointer:coarse)').matches ? 'Hold the left or right side to steer. The car accelerates by itself.' : 'Arrows steer, Space is nitro, Down or Shift drifts.'); document.activeElement && document.activeElement.blur(); }); }
function results() { show('result'); const s = ['st', 'nd', 'rd', 'th', 'th', 'th'][race.place - 1]; $('rplace').innerHTML = `${race.place}<small>${s}</small>`; $('rtitle').textContent = race.place === 1 ? 'You won the race' : race.record ? 'New best time' : 'Race finished'; const bd = race.board(), pp = bd.findIndex(q => q.you); $('rstats').innerHTML = [['Points', `${race.score.toLocaleString('en-US')} (${pp + 1}${['st', 'nd', 'rd', 'th', 'th', 'th'][pp]})`], ['Time', clockText(race.time)], ['Top speed', Math.round(race.topV * 2.237) + ' mph'], ['Biggest jump', race.bestAir.toFixed(1) + ' s'], ...race.won.map(([a, b]) => [a, '+$' + b]), ['Winnings', '$' + race.total]].map(([a, b]) => `<div><dt>${a}</dt><dd>${b}</dd></div>`).join(''); }
const pick = (id, f) => $(id).addEventListener('click', e => { const b = e.target.closest('button'); if (b) { f(+b.dataset.i); store(); drawMenu(); $(id).children[b.dataset.i].focus({ preventScroll: true }); } });
pick('cars', i => { save.car = i; if (snd) { snd.car(CARS[i].id); revT = 1; } paintMe(); place(0); }); pick('paints', i => { save.paint = i; paintMe(); place(0); }); pick('tracks', i => { if (i !== save.track) { save.track = i; busy(load); } });
$('ups').onclick = e => { const b = e.target.closest('button'); if (!b || b.disabled) return; const c = CARS[save.car].id, u = save.up[c] = save.up[c] || {}, k = b.dataset.u, n = u[k] || 0; if (n < 5 && save.cash >= PRICES[n]) { save.cash -= PRICES[n]; u[k] = n + 1; store(); audio(); beep(660, .15); beep(990, .25); drawMenu(); const f = $('ups').querySelector(`[data-u=${k}]`); f && f.focus({ preventScroll: true }); } };
$('pay').onclick = () => answer(true); $('run').onclick = () => answer(false);
$('go').onclick = $('ragain').onclick = start; $('rmenu').onclick = $('quit').onclick = () => busy(menu); $('sound').onclick = () => { save.mute = !save.mute; audio(); tune2(); store(); drawMenu(); };
const nextSong = () => { audio(); save.song = (save.song + 1) % Beats.SONGS.length; save.music = true; if (music && !save.mute) music.play(save.song); store(); drawMenu(); };
$('mplay').onclick = () => { save.music = !heard; if (save.music) save.mute = false; audio(); tune2(); store(); drawMenu(); }; $('mnext').onclick = nextSong;
// Browsers hold back sound until the first touch or key, so any of them wakes the music. `heard` is whether it was playing before that touch.
let heard = false; const playing = () => !!(music && music.on && ac.state === 'running');
for (const t of ['pointerdown', 'keydown']) addEventListener(t, () => { heard = playing(); }, true);
for (const t of ['pointerdown', 'pointerup', 'touchend', 'click', 'keydown']) addEventListener(t, audio, true);
const enter = () => { $('load').hidden = true; $('load').classList.remove('tap'); removeEventListener('keydown', enter); };
// Try to play straight away; if the browser refuses, open on a tap-to-start screen so the first touch starts it
function opening() { audio(); if (!ac || !save.music || save.mute) return enter(); setTimeout(() => { if (playing()) return enter(); $('load').querySelector('span').textContent = matchMedia('(pointer:coarse)').matches ? 'Tap to start' : 'Click to start'; $('load').classList.add('tap'); $('load').addEventListener('click', enter, { once: true }); addEventListener('keydown', enter); }, 150); }
const pts = new Map(), aimTouch = () => { const l = [...pts.values()].pop(); touch = l === undefined ? 0 : l < innerWidth / 2 ? -1 : 1; };
$('view').addEventListener('pointerdown', e => { if (state === 'race') { audio(); pts.set(e.pointerId, e.clientX); aimTouch(); e.preventDefault(); } }); $('view').addEventListener('pointermove', e => { if (pts.has(e.pointerId)) { pts.set(e.pointerId, e.clientX); aimTouch(); } });
for (const t of ['pointerup', 'pointercancel']) addEventListener(t, e => { pts.delete(e.pointerId); aimTouch(); });
for (const [id, k] of [['brake', 'tb'], ['nitro', 'tn']]) { const b = $(id); b.addEventListener('pointerdown', e => { keys[k] = 1; b.classList.add('down'); b.setPointerCapture(e.pointerId); e.preventDefault(); }); for (const t of ['pointerup', 'pointercancel', 'lostpointercapture']) b.addEventListener(t, () => { keys[k] = 0; b.classList.remove('down'); }); }
const MAP = { ArrowLeft: 'L', KeyA: 'L', ArrowRight: 'R', KeyD: 'R', ArrowDown: 'B', KeyS: 'B', ShiftLeft: 'B', ShiftRight: 'B', Space: 'N', ArrowUp: 'N', KeyW: 'N' };
addEventListener('keydown', e => { if (state === 'race' && race.police === 'offer' && (e.code === 'KeyP' || e.code === 'KeyR')) { answer(e.code === 'KeyP'); return; } if (e.code === 'KeyM' && !e.repeat) { nextSong(); return; } const k = MAP[e.code]; if (state === 'race' && k) { keys[k] = 1; e.preventDefault(); } else if (state !== 'menu' && e.code === 'Escape') busy(menu); else if (e.code === 'Enter' && !e.repeat && e.target.tagName !== 'BUTTON' && (state === 'menu' || !$('result').hidden)) start(); }); addEventListener('keyup', e => { const k = MAP[e.code]; if (k) keys[k] = 0; });
const drop = () => { keys = {}; pts.clear(); touch = 0; }; addEventListener('blur', drop); document.addEventListener('visibilitychange', () => { drop(); if (ac) document.hidden ? ac.suspend() : ac.resume().catch(() => {}); if (quiet) document.hidden ? quiet.pause() : quiet.play().catch(() => {}); }); addEventListener('contextmenu', e => e.preventDefault()); addEventListener('resize', size);
// For browser tests: hold the loop, skip ahead with the demo driver, draw one frame.
const game = window.game = { hold: false, get race() { return race; }, get state() { return state; }, skip(until, settle = 40) { demo = true; let n = 0; while (!until(race) && state === 'race' && n++ < 9000) { if (race.police === 'offer' && game.pay !== undefined) answer(game.pay); race.step(...race.auto()); events(); } snap = true; for (let i = 0; i < settle; i++) tick(1 / 60); $('call').className = ''; hint(''); draw(); demo = false; }, shot() { tick(1 / 60); draw(); }, shot0() { tick(1 / 60); }, wall() { const g = race.T.gates.find(g => g.s > race.p.s + 80); this.skip(r => r.p.s > g.s - 40, 0); for (let i = 0; i < 160 && !g.broken; i++) { race.p.d = race.hole(g) > 0 ? -3.5 : 3.5; tick(1 / 60); } for (let i = 0; i < 9; i++) tick(1 / 60); }, info: R.info, get music() { return music; } };
size(); requestAnimationFrame(() => setTimeout(() => { menu(); opening(); clock = performance.now(); requestAnimationFrame(frame); }, 30));
}
