// Solvik - core: helpers, settings, shared shader changes (sun shadow cascades, haze, street light), procedural materials.
'use strict';
{
const S = window.SIM;
const clamp = S.clamp = (x, a, b) => x < a ? a : x > b ? b : x, lerp = S.lerp = (a, b, t) => a + (b - a) * t, ss = S.ss = (a, b, x) => { const t = clamp((x - a) / (b - a), 0, 1); return t * t * (3 - 2 * t); };
S.wrap = a => { while (a > Math.PI) a -= 2 * Math.PI; while (a < -Math.PI) a += 2 * Math.PI; return a; };
S.rng = seed => () => { seed |= 0; seed = seed + 0x6D2B79F5 | 0; let t = Math.imul(seed ^ seed >>> 15, 1 | seed); t = t + Math.imul(t ^ t >>> 7, 61 | t) ^ t; return ((t ^ t >>> 14) >>> 0) / 4294967296; };
S.damp = (a, b, k, dt) => b + (a - b) * Math.exp(-k * dt);
S.MOBILE = matchMedia('(pointer: coarse)').matches || /iPhone|iPad|Android/i.test(navigator.userAgent);

// ---------------------------------------------------------------- settings
if ('legacyMode' in THREE.ColorManagement) THREE.ColorManagement.legacyMode = false; else THREE.ColorManagement.enabled = true; // hex colours are sRGB
S.PRESETS = {
  low:       { scale: .7, shadow: 1024, cascades: 2, far: 420, trees: 45, mirrors: 1, mirrorRes: 128, traffic: 14, people: 4, post: 0, aniso: 2, tex: .5, reflect: 128 },
  medium:    { scale: .85, shadow: 1024, cascades: 3, far: 650, trees: 60, mirrors: 1, mirrorRes: 192, traffic: 22, people: 7, post: 0, aniso: 4, tex: .5, reflect: 128 },
  high:      { scale: 1, shadow: 2048, cascades: 3, far: 1000, trees: 85, mirrors: 2, mirrorRes: 288, traffic: 32, people: 10, post: 1, aniso: 8, tex: 1, reflect: 256 },
  ultra:     { scale: 1.25, shadow: 4096, cascades: 3, far: 1400, trees: 120, mirrors: 3, mirrorRes: 420, traffic: 42, people: 14, post: 1, aniso: 16, tex: 1, reflect: 256 },
  cinematic: { scale: 1.6, shadow: 4096, cascades: 3, far: 1600, trees: 170, mirrors: 3, mirrorRes: 512, traffic: 48, people: 16, post: 1, aniso: 16, tex: 1, reflect: 512 } };
const DEF = { quality: S.MOBILE ? 'medium' : 'high', q: null, adaptive: true, fov: 88, volume: .8, units: 'kmh', gearbox: 'auto', clutch: 'help', assists: { abs: true, tc: true, esc: true }, steerHelp: true, density: 1, hud: true, headMove: true, sens: 1, paint: 0, trim: 0, rim: 0, tilt: false };
S.store = { get(k) { try { return JSON.parse(localStorage.getItem('valmora.' + k)); } catch (e) { return null; } }, set(k, v) { try { localStorage.setItem('valmora.' + k, JSON.stringify(v)); return true; } catch (e) { return false; } } };
S.set = Object.assign({}, DEF, S.store.get('settings') || {}); S.set.assists = Object.assign({}, DEF.assists, S.set.assists); if (!S.PRESETS[S.set.quality] && S.set.quality !== 'custom') S.set.quality = DEF.quality;
{ const m = /[#&]q-(\w+)/.exec(location.hash); if (m && S.PRESETS[m[1]]) { S.set.quality = m[1]; S.set.q = null; } }
S.set.q = Object.assign({}, S.PRESETS[S.set.quality] || S.PRESETS.high, S.set.quality === 'custom' ? S.set.q : null);
S.saveSettings = () => S.store.set('settings', S.set);

// ---------------------------------------------------------------- shared uniforms and shader chunks
const C = THREE.ShaderChunk, V3 = THREE.Vector3;
S.U = { uSunDir: { value: new V3(.5, .6, .3).normalize() }, uSunCol: { value: new THREE.Color(1, 1, 1) }, uHazeA: { value: new THREE.Color(.6, .72, .85) }, uHazeB: { value: new THREE.Color(1, .9, .75) }, uHazeD: { value: .00055 }, uLampTex: { value: null }, uLampOrg: { value: new THREE.Vector4(-450, -450, 900, 900) }, uNight: { value: 0 }, uWet: { value: 0 }, uRain: { value: 0 }, uTime: { value: 0 }, uWind: { value: 1 } };
THREE.Material.prototype.onBeforeCompile = function (s) { Object.assign(s.uniforms, S.U); };
C.fog_pars_vertex = 'varying vec3 vWP;\n'; C.fog_vertex = 'vWP = transpose(mat3(viewMatrix)) * mvPosition.xyz + cameraPosition;\n';
C.fog_pars_fragment = `#define HAZE_ON
uniform vec3 uSunDir, uHazeA, uHazeB, uSunCol; uniform float uHazeD, uNight, uWet, uTime, uRain; uniform sampler2D uLampTex; uniform vec4 uLampOrg; varying vec3 vWP;
float h21(vec2 p) { p = fract(p * vec2(123.34, 456.21)); p += dot(p, p + 45.32); return fract(p.x * p.y); }
float vn(vec2 p) { vec2 i = floor(p), f = fract(p); f = f * f * (3. - 2. * f); return mix(mix(h21(i), h21(i + vec2(1, 0)), f.x), mix(h21(i + vec2(0, 1)), h21(i + vec2(1, 1)), f.x), f.y); }
`;
C.fog_fragment = '';
C.tonemapping_fragment = `#if defined( HAZE_ON ) && ! defined( NOHAZE )
 { vec3 hd = vWP - cameraPosition; float hl = length(hd); hd /= max(hl, .001); float hs = max(dot(hd, uSunDir), 0.); float hf = 1. - exp(-max(hl - 6., 0.) * uHazeD * mix(1., .35, clamp(hd.y * 3., 0., 1.)));
   gl_FragColor.rgb = mix(gl_FragColor.rgb, mix(uHazeA, uHazeB, .75 * hs * hs * hs * hs), hf); }
#endif
` + C.tonemapping_fragment;
{ // one sun, up to three shadow maps: cabin, street, city. The first map that covers a point wins.
  let q = C.lights_fragment_begin; const a = q.indexOf('#pragma unroll_loop_start', q.indexOf('DirectionalLight directionalLight;')), b = q.indexOf('#pragma unroll_loop_end', a) + '#pragma unroll_loop_end'.length;
  const cas = k => `(abs(vDirectionalShadowCoord[${k}].x - .5) < .488 && abs(vDirectionalShadowCoord[${k}].y - .5) < .488 && vDirectionalShadowCoord[${k}].z < 1.) shd = getShadow(directionalShadowMap[${k}], directionalLightShadows[${k}].shadowMapSize, directionalLightShadows[${k}].shadowBias, directionalLightShadows[${k}].shadowRadius, vDirectionalShadowCoord[${k}]);`;
  C.lights_fragment_begin = q.slice(0, a) + `directionalLight = directionalLights[0]; getDirectionalLightInfo(directionalLight, geometry, directLight);
 #if defined( USE_SHADOWMAP ) && NUM_DIR_LIGHT_SHADOWS > 0
  if (directLight.visible && receiveShadow) { float shd = 1.;
   if ${cas(0)}
   #if NUM_DIR_LIGHT_SHADOWS > 1
   else if ${cas(1)}
   #endif
   #if NUM_DIR_LIGHT_SHADOWS > 2
   else if ${cas(2)}
   #endif
   directLight.color *= shd; }
 #endif
 RE_Direct(directLight, geometry, material, reflectedLight);
` + q.slice(b);
}
// street lamps light the ground through one small map of the city; lamp height gives the fall-off upwards
C.lights_fragment_end = C.lights_fragment_end + `
#if defined( HAZE_ON ) && ! defined( NOLAMP )
 if (uNight > .01) { vec2 lu = (vWP.xz - uLampOrg.xy) / uLampOrg.zw; vec3 wn = transpose(mat3(viewMatrix)) * geometry.normal; float lp = texture2D(uLampTex, lu).r * uNight * exp(-max(vWP.y - 1., 0.) * .16) * (.45 + .55 * max(wn.y, 0.) + .2 * abs(wn.x)); reflectedLight.indirectDiffuse += lp * vec3(1., .72, .42) * 15. * BRDF_Lambert(material.diffuseColor); }
#endif
`;
/** adds shader code to a material: {v: vertex head, vm: after begin_vertex, f: fragment head, r: [[search, replacement], ...]} */
S.ext = (m, key, o) => { m.onBeforeCompile = s => { Object.assign(s.uniforms, S.U, o.u || {}); if (o.v) s.vertexShader = o.v + '\n' + s.vertexShader; if (o.vm) s.vertexShader = s.vertexShader.replace('#include <begin_vertex>', '#include <begin_vertex>\n' + o.vm);
  let f = s.fragmentShader; for (const [a, b] of o.r || []) { if (!f.includes(a)) throw Error(key + ': ' + a); f = f.replace(a, b); } if (o.f) f = f.replace('#include <fog_pars_fragment>', '#include <fog_pars_fragment>\n' + o.f); s.fragmentShader = f; }; m.customProgramCacheKey = () => 'x:' + key; return m; };

// ---------------------------------------------------------------- procedural textures
const TX = S.tex = {};
TX.noise = (N, per, seed) => { const r = S.rng(seed), g = new Float32Array(per * per); for (let i = 0; i < g.length; i++) g[i] = r(); const o = new Float32Array(N * N); for (let y = 0; y < N; y++) { const v = y / N * per, yi = v | 0, fy = v - yi, uy = fy * fy * (3 - 2 * fy), a = yi % per * per, b = (yi + 1) % per * per; for (let x = 0; x < N; x++) { const u = x / N * per, xi = u | 0, fx = u - xi, ux = fx * fx * (3 - 2 * fx), x2 = (xi + 1) % per; o[y * N + x] = (g[a + xi] * (1 - ux) + g[a + x2] * ux) * (1 - uy) + (g[b + xi] * (1 - ux) + g[b + x2] * ux) * uy; } } return o; };
TX.fbm = (N, per, oct, seed, gain = .5) => { const o = new Float32Array(N * N); let a = 1, t = 0; for (let k = 0; k < oct && per <= N; k++) { const n = TX.noise(N, per, seed + k * 17); for (let i = 0; i < o.length; i++) o[i] += n[i] * a; t += a; a *= gain; per *= 2; } for (let i = 0; i < o.length; i++) o[i] /= t; return o; };
const cv = S.canvas = (w, h) => { const c = document.createElement('canvas'); c.width = w; c.height = h || w; return c; };
const tex = S.mkTex = (c, srgb, rep = true) => { const t = new THREE.CanvasTexture(c); if (srgb) t.encoding = THREE.sRGBEncoding; if (rep) t.wrapS = t.wrapT = THREE.RepeatWrapping; t.anisotropy = S.set.q.aniso; return t; };
/** px(i, x, y, out) fills out = [r, g, b, rough] in 0..255 */
TX.map = (N, px) => { const c = cv(N), g = c.getContext('2d'), d = g.createImageData(N, N), r = cv(N), h = r.getContext('2d'), e = h.createImageData(N, N), o = [0, 0, 0, 0]; for (let i = 0; i < N * N; i++) { px(i, i % N, i / N | 0, o); const j = i * 4; d.data[j] = o[0]; d.data[j + 1] = o[1]; d.data[j + 2] = o[2]; d.data[j + 3] = 255; e.data[j] = e.data[j + 1] = e.data[j + 2] = o[3]; e.data[j + 3] = 255; } g.putImageData(d, 0, 0); h.putImageData(e, 0, 0); return { map: tex(c, true), roughnessMap: tex(r), c, r }; };
TX.normal = (N, H, k) => { const c = cv(N), g = c.getContext('2d'), d = g.createImageData(N, N); for (let y = 0; y < N; y++) for (let x = 0; x < N; x++) { const i = y * N + x, dx = (H[y * N + (x + 1) % N] - H[y * N + (x + N - 1) % N]) * k, dy = (H[(y + 1) % N * N + x] - H[(y + N - 1) % N * N + x]) * k, l = 1 / Math.sqrt(dx * dx + dy * dy + 1), j = i * 4; d.data[j] = (-dx * l * .5 + .5) * 255; d.data[j + 1] = (dy * l * .5 + .5) * 255; d.data[j + 2] = (l * .5 + .5) * 255; d.data[j + 3] = 255; } g.putImageData(d, 0, 0); return tex(c); };
TX.heightOf = c => { const N = c.width, d = c.getContext('2d').getImageData(0, 0, N, N).data, h = new Float32Array(N * N); for (let i = 0; i < h.length; i++) h[i] = d[i * 4] / 255; return h; };

const M = S.mats = {};
S.buildMaterials = function* () {
  const Q = S.set.q.tex, big = Q >= 1 ? 1024 : 512, mid = Q >= 1 ? 512 : 256, std = o => new THREE.MeshStandardMaterial(o), fb = TX.fbm;
  // wet ground: darker, smoother, with puddles where the surface dips
  const wetR = [['#include <roughnessmap_fragment>', `#include <roughnessmap_fragment>
   float gp = vn(vWP.xz * .11) * .6 + vn(vWP.xz * .43) * .4; float pud = smoothstep(.52, .66, gp) * smoothstep(.35, .9, uWet) * PUDK; diffuseColor.rgb *= (.90 + .2 * vn(vWP.xz * .05)) * (1. - .42 * uWet); roughnessFactor = mix(roughnessFactor, mix(roughnessFactor * .42, .035, pud), uWet);`],
   ['#include <normal_fragment_maps>', `#include <normal_fragment_maps>
   if (uRain > .01 && length(vWP - cameraPosition) < 26.) { vec2 rp = vWP.xz * 3.2, ri = floor(rp), rf = fract(rp) - .5; float ro = h21(ri), rt = fract(uTime * 1.3 + ro), rd = length(rf - (vec2(h21(ri + 7.), h21(ri + 3.)) - .5) * .5), rw = sin((rd - rt * .5) * 60.) * smoothstep(.08, 0., abs(rd - rt * .45)) * (1. - rt); normal = normalize(normal + (viewMatrix * vec4(normalize(vec3(rf.x, 0., rf.y) + .0001) * rw * .35 * uRain, 0.)).xyz); }
   normal = normalize(mix(normal, geometryNormal, pud * .92));`], ['#include <aomap_fragment>', '#include <aomap_fragment>\n reflectedLight.indirectSpecular *= 1. - .62 * uWet;']];
  const ground = (name, o, pk = '1.') => { M[name] = S.ext(std(o), 'gnd' + pk + (o.normalMap ? 'n' : ''), { r: wetR.map(([a, b]) => [a, b.replace('PUDK', pk)]) }); };
  S.ground = (name, m, pk, o = {}) => S.ext(m, 'g2' + name, { u: o.u, f: o.f, r: wetR.map(([a, b]) => [a, b.replace('PUDK', pk)]).concat(o.r ? [['#include <map_fragment>', o.r + '\n#include <map_fragment>']] : []).concat(o.x || []) });
  { // asphalt: stone chips in tar, worn lighter tracks, hairline cracks, tar repairs
    const N = big, a = fb(N, 4, 6, 3), g = TX.noise(N, N / 3 | 0, 9), g2 = TX.noise(N, N / 2, 12), k = fb(N, 6, 5, 21), H = new Float32Array(N * N); let ck = new Float32Array(N * N); for (let i = 0; i < ck.length; i++) ck[i] = Math.pow(1 - Math.min(1, Math.abs(k[i] - .5) * 260), 2) * (a[i] > .62 ? .8 : 0);
    const t = TX.map(N, (i, x, y, o) => { const chip = g[i] * .55 + g2[i] * .45, s = 64 + (a[i] - .5) * 22 + (chip - .5) * 44 + (chip > .8 ? 16 : 0) - ck[i] * 30; H[i] = chip * .5 - ck[i] * .8; o[0] = s * 1.02; o[1] = s; o[2] = s * .975; o[3] = 205 + (a[i] - .5) * 50 - (chip > .8 ? 34 : 0); });
    ground('asphalt', { map: t.map, roughnessMap: t.roughnessMap, normalMap: TX.normal(N, H, .8), envMapIntensity: .8 }); yield; }
  const slabs = (name, N, nx, ny, bond, base, gap, seed, varc, pk) => { const a = fb(N, 5, 6, seed), g = TX.noise(N, N / 3 | 0, seed + 4), R = S.rng(seed), tint = Array.from({ length: nx * ny * 2 }, () => [R(), R()]), H = new Float32Array(N * N);
    const t = TX.map(N, (i, x, y, o) => { const v = y / N * ny, r = v | 0, u = (x / N * nx + (bond && r % 2 ? .5 : 0)) % nx, c = u | 0, fx = Math.min(u - c, 1 - u + c) * N / nx, fy = Math.min(v - r, 1 - v + r) * N / ny, e = Math.min(fx, fy), q = clamp((e - gap * .5) / (gap * .8), 0, 1), k = tint[(r * nx + c) % tint.length], s = (1 + (k[0] - .5) * varc + (a[i] - .5) * .35 + (g[i] - .5) * .16) * (.35 + .65 * q); H[i] = q * (.8 + k[1] * .3) + g[i] * .12; o[0] = base[0] * s * (1 + (k[1] - .5) * varc * .3); o[1] = base[1] * s; o[2] = base[2] * s * (1 - (k[1] - .5) * varc * .3); o[3] = 215 - q * 25 + (a[i] - .5) * 40; });
    ground(name, { map: t.map, roughnessMap: t.roughnessMap, normalMap: TX.normal(N, H, 1.6) }, pk); };
  slabs('slab', big, 6, 6, true, [158, 152, 143], big / 170, 31, .14, '.35'); yield; slabs('cobble', big, 14, 18, true, [118, 112, 106], big / 90, 41, .42, '.6'); yield; slabs('paver', mid, 10, 20, true, [150, 118, 98], mid / 110, 47, .28, '.3'); yield;
  slabs('curb', 256, 1, 2, false, [168, 164, 156], 3, 53, .1, '.2');
  { const N = mid, a = fb(N, 6, 5, 61), g = TX.noise(N, N / 2, 63), b = TX.noise(N, N / 5 | 0, 65), H = new Float32Array(N * N), t = TX.map(N, (i, x, y, o) => { const s = .62 + a[i] * .5 + (g[i] - .5) * .5, d = clamp((a[i] - .6) * 5, 0, .5); H[i] = g[i] * .6 + b[i] * .5; o[0] = lerp(84, 120, b[i] * .5 + d) * s; o[1] = lerp(108, 112, d) * s; o[2] = lerp(48, 66, d) * s; o[3] = 235; }); ground('grass', { map: t.map, roughnessMap: t.roughnessMap, normalMap: TX.normal(N, H, 2.2) }, '.15'); yield; }
  { const N = 256, c = cv(N), g = c.getContext('2d'), a = fb(N, 8, 5, 71), n = TX.noise(N, N / 2, 73), d = g.createImageData(N, N); for (let i = 0; i < N * N; i++) { const w = clamp((a[i] - .22) * 5 + (n[i] - .5) * 1.1, .35, .94), s = 208 + (a[i] - .5) * 40; d.data.set([s, s, s * .97, w * 255], i * 4); } g.putImageData(d, 0, 0);
    M.line = S.ext(std({ map: tex(c, true), transparent: true, roughness: .62, polygonOffset: true, polygonOffsetFactor: -3, polygonOffsetUnits: -6, depthWrite: false, vertexColors: true }), 'line', { r: [['#include <roughnessmap_fragment>', '#include <roughnessmap_fragment>\nroughnessFactor = mix(roughnessFactor, .16, uWet); diffuseColor.rgb *= 1. - .2 * uWet;']] }); yield; }
  { // roof tiles: rows of rounded clay tiles / slates in one texture, tinted per house
    const N = mid, a = fb(N, 6, 5, 81), H = new Float32Array(N * N), t = TX.map(N, (i, x, y, o) => { const v = y / N * 14, r = v | 0, u = (x / N * 18 + (r % 2) * .5), f = v - r, w = Math.sin((u % 1) * Math.PI); H[i] = w * .5 + f * .8; const s = (.55 + .45 * w) * (.62 + .38 * f) * (.8 + a[i] * .4) * 235; o[0] = o[1] = o[2] = s; o[3] = 190; }); M.roof = std({ map: t.map, roughnessMap: t.roughnessMap, normalMap: TX.normal(N, H, 1.8), vertexColors: true, envMapIntensity: .6 }); yield; }
  { const N = 256, a = fb(N, 6, 5, 91), n = TX.noise(N, 128, 93), t = TX.map(N, (i, x, y, o) => { const s = 205 + (a[i] - .5) * 60 + (n[i] - .5) * 18; o[0] = o[1] = o[2] = s; o[3] = 215 + (a[i] - .5) * 50; }); M.misc = std({ map: t.map, roughnessMap: t.roughnessMap, vertexColors: true }); M.metal = std({ vertexColors: true, roughness: .42, metalness: .35 }); yield; }
  for (const y of S.facadeMats(big)) yield y;
};

// ---------------------------------------------------------------- facades. One texture holds 4 x 4 window bays; alpha marks the wall that takes the house colour.
const R4 = (g, x, y, w, h) => g.fillRect(x, y, w, h);
S.SIGN = { 30: 0, 50: 1, 70: 2, yield: 3, prio: 4, stop: 5, noentry: 6, round: 7, zebra: 8, P: 9, bike: 10, bus: 11, back: 12 };
S.STYLES = [
  { n: 'classic', win: [.27, .73, .20, .82], dep: .22, wall: 'plaster', sur: 1 }, { n: 'brick', win: [.25, .75, .22, .80], dep: .20, wall: 'brick', sur: 2 }, { n: 'stone', win: [.28, .72, .17, .84], dep: .28, wall: 'ashlar', sur: 3 },
  { n: 'shutter', win: [.33, .67, .20, .80], dep: .20, wall: 'plaster', sur: 4 }, { n: 'modern', win: [.06, .94, .30, .84], dep: .16, wall: 'panel', sur: 0 }, { n: 'office', win: [.03, .97, .05, .95], dep: .07, wall: 'panel', sur: 5 }];
S.facadeMats = function* (N) {
  const std = o => new THREE.MeshStandardMaterial(o), k = N / 4;
  // The window lies behind the wall: the shader slides the picture to where the eye meets the glass, and shows the reveal beside it.
  const recess = { v: 'attribute vec3 tangentU; varying vec3 vTU; varying vec3 vWN;', vm: 'vTU = tangentU; vWN = normal;', f: 'uniform vec4 uWin; uniform vec4 uCell; varying vec3 vTU; varying vec3 vWN; uniform float uLit;', r: [['#include <map_fragment>', `
    vec2 cell = vUv * uCell.xy, ci = floor(cell), cf = cell - ci, uv2 = vUv; float glassK = 0., reveal = 0.; vec3 V = normalize(vWP - cameraPosition); float vz = max(-dot(V, vWN), .06);
    if (cf.x > uWin.x && cf.x < uWin.y && cf.y > uWin.z && cf.y < uWin.w) { vec2 sh = vec2(dot(V, vTU) * uCell.z, V.y * uCell.w) / vz * uWinD; vec2 q = cf + sh; glassK = 1.;
      vec2 t0 = (vec2(sh.x > 0. ? uWin.y : uWin.x, sh.y > 0. ? uWin.w : uWin.z) - cf) / (sh + sign(sh) * 1e-5); float t = min(t0.x, t0.y);
      if (t < 1.) { reveal = 1.; glassK = 0.; q = cf + sh * t; } uv2 = (ci + clamp(q, uWin.xz + .004, uWin.yw - .004)) / uCell.xy; }
    vec4 fc = texture2D(map, uv2, -.4); float rg = 1. - fc.a; vec3 tint = vColor; float hid = h21(ci + floor(vWP.xz / 60.));
    if (reveal > .5) { diffuseColor.rgb = tint * .62; rg = .1; } else diffuseColor.rgb = fc.rgb * mix(vec3(1.), tint, smoothstep(.55, .95, fc.a));
    float isGl = glassK * step(fc.a, .3); float lit = isGl * step(1. - uLit, hid) * uNight;`], ['#include <color_fragment>', ''],
    ['#include <roughnessmap_fragment>', 'float roughnessFactor = mix(.86, .07, isGl); if (vWP.y < 2.) diffuseColor.rgb *= .9 + .05 * vWP.y; diffuseColor.rgb *= .93 + .14 * vn(vWP.xy * .35 + vWP.z * .35) ;'],
    ['#include <normal_fragment_maps>', '#include <normal_fragment_maps>\n if (isGl > .5) normal = normalize(normal + (vec3(h21(ci), h21(ci + 9.), 0.) - .5) * .035);'],
    ['#include <emissivemap_fragment>', 'totalEmissiveRadiance = (fc.rgb * .75 + .25) * lit * mix(vec3(1., .68, .36), vec3(.8, .88, 1.), step(.8, fract(hid * 7.))) * (.5 + .8 * fract(hid * 13.));']] };
  S.recessMat = (map, win, dep, cells, cw, ch, lit = .32) => { const x = Object.assign({}, recess, { u: { uWin: { value: new THREE.Vector4(...win) }, uCell: { value: new THREE.Vector4(cells[0], cells[1], 1 / cw, 1 / ch) }, uWinD: { value: dep }, uLit: { value: lit } } }); x.f = 'uniform float uWinD;' + recess.f; return S.ext(std({ map, vertexColors: true, envMapIntensity: 1.1 }), 'recess', x); };
  for (let si = 0; si < S.STYLES.length; si++) {
    const st = S.STYLES[si], c = cv(N), g = c.getContext('2d'), r = S.rng(100 + si), W = st.win, a = TX.fbm(256, 8, 5, 200 + si), nz = cv(256), ng = nz.getContext('2d'), nd = ng.createImageData(256, 256);
    for (let i = 0; i < 65536; i++) { const s = 226 + (a[i] - .5) * 46; nd.data.set([s, s, s, 255], i * 4); } ng.putImageData(nd, 0, 0); g.drawImage(nz, 0, 0, N, N);
    if (st.wall === 'brick') { const bh = k / 44, bw = k / 14; for (let y = 0; y * bh < N; y++) for (let x = -1; x * bw < N; x++) { const s = 190 + r() * 60; g.fillStyle = `rgb(${s},${s * (.9 + r() * .1)},${s * (.86 + r() * .1)})`; R4(g, x * bw + (y % 2) * bw / 2 + 1, y * bh + 1, bw - 1.5, bh - 1.4); } }
    if (st.wall === 'ashlar') { const bh = k / 8, bw = k / 3; g.strokeStyle = 'rgba(90,80,70,.5)'; g.lineWidth = Math.max(1, k / 128); for (let y = 0; y * bh < N; y++) for (let x = -1; x * bw < N; x++) { g.fillStyle = `rgba(${r() < .5 ? 0 : 255},${r() < .5 ? 0 : 240},220,${r() * .07})`; R4(g, x * bw + (y % 2) * bw / 2, y * bh, bw, bh); g.strokeRect(x * bw + (y % 2) * bw / 2, y * bh, bw, bh); } }
    if (st.wall === 'panel') { g.strokeStyle = 'rgba(60,60,60,.55)'; g.lineWidth = Math.max(1, k / 100); for (let y = 0; y < 4; y++) for (let x = 0; x < 4; x++) g.strokeRect(x * k, y * k, k, k); }
    const solid = []; const S1 = (col, x, y, w, h) => { g.fillStyle = col; R4(g, x, y, w, h); solid.push([x, y, w, h, 128]); };
    for (let by = 0; by < 4; by++) for (let bx = 0; bx < 4; bx++) {
      const X = bx * k, Y = by * k, x0 = X + W[0] * k, x1 = X + W[1] * k, y0 = Y + (1 - W[3]) * k, y1 = Y + (1 - W[2]) * k, w = x1 - x0, h = y1 - y0, u = k / 100;
      const sh = (x, y, ww, hh) => { g.fillStyle = 'rgba(0,0,0,.28)'; R4(g, x + u, y + hh, ww, 1.6 * u); };
      if (st.sur === 1) { S1('#ece6da', x0 - 4 * u, y0 - 4 * u, w + 8 * u, h + 6 * u); S1('#f4efe4', x0 - 7 * u, y0 - 9 * u, w + 14 * u, 5 * u); sh(x0 - 7 * u, y0 - 9 * u, w + 14 * u, 5 * u); S1('#efe9dc', x0 - 7 * u, y1 + 1 * u, w + 14 * u, 4 * u); sh(x0 - 7 * u, y1 + u, w + 14 * u, 4 * u); }
      if (st.sur === 2) { S1('#d8d0c0', x0 - 5 * u, y0 - 8 * u, w + 10 * u, 8 * u); S1('#d0c8b8', x0 - 5 * u, y1, w + 10 * u, 5 * u); sh(x0 - 5 * u, y1, w + 10 * u, 5 * u); }
      if (st.sur === 3) { g.fillStyle = 'rgba(255,250,235,.55)'; R4(g, x0 - 5 * u, y0 - 5 * u, w + 10 * u, h + 8 * u); g.strokeStyle = 'rgba(80,70,60,.5)'; for (let i = 0; i < 5; i++) g.strokeRect(x0 - 5 * u + i * (w + 10 * u) / 5, y0 - 13 * u, (w + 10 * u) / 5, 12 * u); sh(x0 - 5 * u, y1 + 1 * u, w + 10 * u, 3 * u); }
      if (st.sur === 4) { const cs = ['#4c6b58', '#5a6e7e', '#7a4a3a', '#5d6a4a'][si * 0 + 0 + (N ? 0 : 1)]; for (const x of [x0 - w * .52, x1 + w * .02]) { S1(cs, x, y0, w * .5, h); g.fillStyle = 'rgba(0,0,0,.25)'; for (let i = 1; i < 16; i++) R4(g, x + 2 * u, y0 + i * h / 16, w * .5 - 4 * u, h / 42); g.strokeStyle = 'rgba(0,0,0,.35)'; g.lineWidth = u; g.strokeRect(x, y0, w * .5, h); } S1('#e6e0d2', x0 - 3 * u, y1, w + 6 * u, 4 * u); sh(x0 - 3 * u, y1, w + 6 * u, 4 * u); }
      // glass with a dim room and curtains behind it, then the frame
      const gl = g.createLinearGradient(0, y0, 0, y1); gl.addColorStop(0, '#1a2026'); gl.addColorStop(.6, '#252a2e'); gl.addColorStop(1, '#30302e'); g.fillStyle = gl; R4(g, x0, y0, w, h); const cu = r();
      if (cu < .6 && st.sur !== 5) { const cw = w * (.14 + r() * .22), cc = ['#cfc8ba', '#b8b2a6', '#a7a49c', '#c9b79c'][r() * 4 | 0]; g.globalAlpha = .75; for (const [x, d] of [[x0, 1], [x1 - cw, -1]]) { g.fillStyle = cc; R4(g, x, y0, cw, h); g.fillStyle = 'rgba(0,0,0,.18)'; for (let i = 0; i < 5; i++) R4(g, x + (i + .3) * cw / 5, y0, cw / 13, h); } g.globalAlpha = 1; } else if (cu < .8) { g.fillStyle = st.sur === 5 ? '#6c7276' : '#b9b3a6'; g.globalAlpha = .8; R4(g, x0, y0, w, h * (.15 + r() * .5)); g.globalAlpha = 1; }
      if (r() < .3 && st.sur !== 5) { g.fillStyle = '#2f4a2c'; for (let i = 0; i < 7; i++) { g.beginPath(); g.arc(x0 + w * (.3 + r() * .4), y1 - h * r() * .2, w * .06, 0, 7); g.fill(); } }
      solid.push([x0, y0, w, h, 8]); const fr = st.sur >= 4 && st.sur !== 4 ? '#3a3d40' : st.sur === 0 ? '#51555a' : '#eeebe3', f = st.sur === 5 ? 1.6 * u : 3.2 * u, B = (x, y, ww, hh) => S1(fr, x, y, ww, hh);
      B(x0, y0, w, f); B(x0, y1 - f, w, f); B(x0, y0, f, h); B(x1 - f, y0, f, h); const nv = st.sur === 0 ? 3 : st.sur === 5 ? 2 : 2; for (let i = 1; i < nv; i++) B(x0 + w * i / nv - f * .55, y0, f * 1.1, h); if (st.sur !== 5 && st.sur !== 0) B(x0, y0 + h * .3, w, f * .9);
      g.fillStyle = 'rgba(0,0,0,.4)'; R4(g, x0 + f, y0 + f, w - 2 * f, 1.4 * u);
    }
    const d = g.getImageData(0, 0, N, N), al = new Uint8Array(N * N).fill(255); for (const [x, y, w, h, v] of solid) for (let j = Math.max(0, y | 0); j < Math.min(N, y + h); j++) al.fill(v, j * N + Math.max(0, x | 0), j * N + Math.min(N, (x + w) | 0)); 
    const t = new THREE.DataTexture(new Uint8Array(N * N * 4), N, N, THREE.RGBAFormat); for (let y = 0; y < N; y++) for (let x = 0; x < N; x++) { const i = (y * N + x) * 4, j = ((N - 1 - y) * N + x) * 4; t.image.data[j] = d.data[i]; t.image.data[j + 1] = d.data[i + 1]; t.image.data[j + 2] = d.data[i + 2]; t.image.data[j + 3] = al[y * N + x]; }
    t.encoding = THREE.sRGBEncoding; t.wrapS = t.wrapT = THREE.RepeatWrapping; t.generateMipmaps = true; t.minFilter = THREE.LinearMipmapLinearFilter; t.magFilter = THREE.LinearFilter; t.anisotropy = S.set.q.aniso; t.needsUpdate = true;
    M['f' + si] = S.recessMat(t, W, st.dep, [4, 4], 3.1, 3.3, si === 5 ? .5 : .32); yield;
  }
  { // shops: 4 x 2 fronts, each 4.2 m wide and 3.7 m high
    const c = cv(N, N), g = c.getContext('2d'), r = S.rng(77), w = N / 4, h = N / 2, cols = ['#2c3b34', '#5c2622', '#23303f', '#3a322b', '#6e5a3a', '#1f2224', '#42543f', '#70383a']; const al = new Uint8Array(N * N).fill(128);
    for (let i = 0; i < 8; i++) { const X = i % 4 * w, Y = (i >> 2) * h, u = w / 100; g.fillStyle = cols[i]; R4(g, X, Y, w, h); g.fillStyle = 'rgba(255,255,255,.07)'; R4(g, X + 2 * u, Y + 4 * u, w - 4 * u, h * .17); g.fillStyle = 'rgba(0,0,0,.35)'; R4(g, X, Y + h * .2, w, 2 * u);
      const x0 = X + w * .06, x1 = X + w * .94, y0 = Y + h * .23, y1 = Y + h * .9, W = x1 - x0, H = y1 - y0, gr = g.createLinearGradient(0, y0, 0, y1); gr.addColorStop(0, '#6d604c'); gr.addColorStop(.5, '#4d4438'); gr.addColorStop(1, '#2c2824'); g.fillStyle = gr; R4(g, x0, y0, W, H);
      for (let s = 0; s < 3; s++) { const sy = y0 + H * (.3 + s * .2); g.fillStyle = '#2a241d'; R4(g, x0, sy, W * .62, u); for (let q = 0; q < 14; q++) { const bw = W * (.02 + r() * .03), bh = H * (.05 + r() * .1); g.fillStyle = `hsl(${i === 1 || i === 4 ? 25 + r() * 25 : r() < .7 ? 15 + r() * 40 : 180 + r() * 60},${10 + r() * 24}%,${22 + r() * 34}%)`; R4(g, x0 + q * W * .043, sy - bh, bw, bh); } }
      if (i % 3 === 0) for (let q = 0; q < 3; q++) { g.fillStyle = '#1c1a18'; g.beginPath(); g.ellipse(x0 + W * (.12 + q * .19), y0 + H * .63, W * .035, H * .13, 0, 0, 7); g.fill(); g.beginPath(); g.arc(x0 + W * (.12 + q * .19), y0 + H * .44, W * .024, 0, 7); g.fill(); }
      for (let q = 0; q < 4; q++) { g.fillStyle = 'rgba(255,225,170,.85)'; g.beginPath(); g.ellipse(x0 + W * (.14 + q * .24), y0 + H * .07, W * .03, H * .012, 0, 0, 7); g.fill(); }
      for (let y = y0 | 0; y < y1; y++) al.fill(8, y * N + (x0 | 0), y * N + (x1 | 0)); const F = (x, y, ww, hh) => { g.fillStyle = i % 2 ? '#1b1c1e' : '#c9c2b2'; R4(g, x, y, ww, hh); for (let q = y | 0; q < y + hh; q++) al.fill(128, q * N + (x | 0), q * N + ((x + ww) | 0)); };
      F(x0, y0, W, 2 * u); F(x0, y1 - 2 * u, W, 2 * u); F(x0, y0, 2 * u, H); F(x1 - 2 * u, y0, 2 * u, H); F(x0 + W * .66, y0, 2.4 * u, H); F(x0 + W * .32, y0, 1.5 * u, H); F(x0 + W * .66, y0 + H * .2, W * .34, 1.6 * u); F(x0 + W * .92, y0 + H * .52, 1.4 * u, H * .13); g.fillStyle = 'rgba(0,0,0,.35)'; R4(g, X, y1 + h * .015, w, 1.5 * u); }
    const d = g.getImageData(0, 0, N, N), t = new THREE.DataTexture(new Uint8Array(N * N * 4), N, N, THREE.RGBAFormat); for (let y = 0; y < N; y++) for (let x = 0; x < N; x++) { const i = (y * N + x) * 4, j = ((N - 1 - y) * N + x) * 4; for (let q = 0; q < 3; q++) t.image.data[j + q] = d.data[i + q]; t.image.data[j + 3] = al[y * N + x]; }
    t.encoding = THREE.sRGBEncoding; t.wrapS = t.wrapT = THREE.RepeatWrapping; t.generateMipmaps = true; t.minFilter = THREE.LinearMipmapLinearFilter; t.magFilter = THREE.LinearFilter; t.anisotropy = S.set.q.aniso; t.needsUpdate = true; M.shop = S.recessMat(t, [.06, .94, .10, .77], .5, [4, 2], 4.2, 3.7, .85); yield; }
  { const nm = ['BÄCKEREI', 'LIBRAIRIE', 'CAFFÈ ORO', 'FLORA', 'APOTHEKE', 'MODA VIA', 'VINOTECA', 'BIKE LAB', 'OPTIKA', 'TRATTORIA', 'PAPIER & CO', 'GELATO', 'SKO & VÄSKA', 'HOTEL LUNA', 'KIOSK', 'ANTIQUES'], c = cv(1024, 512), g = c.getContext('2d'); g.textAlign = 'center'; g.textBaseline = 'middle'; nm.forEach((t, i) => { const x = i % 4 * 256, y = (i >> 2) * 128; g.font = `${i % 3 ? 600 : 400} 38px ${i % 3 === 0 ? 'Georgia, serif' : i % 3 === 1 ? 'Arial, sans-serif' : 'Trebuchet MS, sans-serif'}`; g.fillStyle = ['#f3e6c4', '#ffffff', '#f0d9a0', '#e9efe9'][i % 4]; g.fillText(t, x + 128, y + 64, 236); });
    M.sign = std({ map: tex(c, true, false), transparent: true, roughness: .5, polygonOffset: true, polygonOffsetFactor: -2, polygonOffsetUnits: -4, depthWrite: false }); S.ext(M.sign, 'sign', { r: [['#include <emissivemap_fragment>', 'totalEmissiveRadiance = diffuseColor.rgb * uNight * 1.6;']] }); }
  { const c = cv(256, 128), g = c.getContext('2d'); g.strokeStyle = '#15171a'; g.lineWidth = 5; for (let i = 0; i <= 16; i++) { g.beginPath(); g.moveTo(i * 16, 8); g.lineTo(i * 16, 128); g.stroke(); } g.lineWidth = 8; for (const y of [8, 118]) { g.beginPath(); g.moveTo(0, y); g.lineTo(256, y); g.stroke(); } g.lineWidth = 4; for (let i = 0; i < 8; i++) { g.beginPath(); g.arc(i * 32 + 16, 62, 13, 0, 7); g.stroke(); }
    M.rail = std({ map: tex(c, true), alphaTest: .4, side: THREE.DoubleSide, roughness: .5, metalness: .4 }); }
  { // European road signs, drawn as in the Vienna convention
    const n = 128, c = cv(n * 4, n * 4), g = c.getContext('2d'); let i = 0; g.textAlign = 'center'; g.textBaseline = 'middle'; const at = f => { g.save(); g.translate(i % 4 * n + n / 2, (i >> 2) * n + n / 2); f(); g.restore(); i++; }, circ = (r, c2) => { g.fillStyle = c2; g.beginPath(); g.arc(0, 0, r, 0, 7); g.fill(); }, poly = (p, c2) => { g.fillStyle = c2; g.beginPath(); p.forEach(q => g.lineTo(q[0], q[1])); g.closePath(); g.fill(); }, tri = (s, d) => [0, 1, 2].map(k => { const a = -Math.PI / 2 * d + k * 2 * Math.PI / 3; return [Math.cos(a) * s, Math.sin(a) * s + d * 8]; });
    for (const v of [30, 50, 70]) at(() => { circ(60, '#fff'); circ(58, '#b3141c'); circ(44, '#fff'); g.fillStyle = '#111'; g.font = 'bold 54px Arial'; g.fillText(v, 0, 3); });
    at(() => { poly(tri(66, -1), '#b3141c'); poly(tri(46, -1), '#fff'); }); at(() => { poly([[0, -58], [58, 0], [0, 58], [-58, 0]], '#fff'); poly([[0, -40], [40, 0], [0, 40], [-40, 0]], '#efb81c'); }); at(() => { const o = []; for (let k = 0; k < 8; k++) o.push([Math.cos(k * Math.PI / 4 + Math.PI / 8) * 60, Math.sin(k * Math.PI / 4 + Math.PI / 8) * 60]); poly(o, '#b3141c'); g.fillStyle = '#fff'; g.font = 'bold 34px Arial'; g.fillText('STOP', 0, 2); });
    at(() => { circ(60, '#fff'); circ(58, '#b3141c'); g.fillStyle = '#fff'; g.fillRect(-40, -10, 80, 20); }); at(() => { circ(60, '#fff'); circ(58, '#1c55a5'); g.strokeStyle = '#fff'; g.lineWidth = 9; for (let k = 0; k < 3; k++) { g.save(); g.rotate(k * 2.094); g.beginPath(); g.arc(0, 0, 32, -.2, 1.3); g.stroke(); poly([[32, -20], [20, 2], [46, 0]], '#fff'); g.restore(); } });
    at(() => { g.fillStyle = '#fff'; g.fillRect(-58, -58, 116, 116); g.fillStyle = '#1c55a5'; g.fillRect(-54, -54, 108, 108); poly([[0, -44], [40, 36], [-40, 36]], '#fff'); g.strokeStyle = '#111'; g.lineWidth = 7; g.beginPath(); g.moveTo(0, -14); g.lineTo(0, 10); g.lineTo(-11, 30); g.moveTo(0, 10); g.lineTo(11, 30); g.moveTo(-14, 0); g.lineTo(13, 2); g.stroke(); g.fillStyle = '#111'; g.beginPath(); g.arc(0, -21, 6, 0, 7); g.fill(); });
    at(() => { g.fillStyle = '#fff'; g.fillRect(-58, -58, 116, 116); g.fillStyle = '#1c55a5'; g.fillRect(-54, -54, 108, 108); g.fillStyle = '#fff'; g.font = 'bold 86px Arial'; g.fillText('P', 0, 4); }); at(() => { circ(60, '#fff'); circ(58, '#1c55a5'); g.strokeStyle = '#fff'; g.lineWidth = 6; for (const x of [-22, 22]) { g.beginPath(); g.arc(x, 14, 15, 0, 7); g.stroke(); } g.beginPath(); g.moveTo(-22, 14); g.lineTo(-8, -12); g.lineTo(14, -12); g.lineTo(0, 14); g.lineTo(-8, -12); g.moveTo(22, 14); g.lineTo(12, -22); g.stroke(); });
    at(() => { g.fillStyle = '#e9ecee'; g.fillRect(-60, -60, 120, 120); g.fillStyle = '#1f7a4d'; g.beginPath(); g.arc(0, 0, 50, 0, 7); g.fill(); g.fillStyle = '#fff'; g.font = 'bold 34px Arial'; g.fillText('BUS', 0, 3); }); at(() => { g.fillStyle = '#5b6064'; g.fillRect(-64, -64, 128, 128); });
    M.rsign = std({ map: tex(c, true, false), alphaTest: .5, roughness: .45, side: THREE.DoubleSide }); }
};
}
