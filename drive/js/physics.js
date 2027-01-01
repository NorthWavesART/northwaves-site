// Solvik - the player's car: rigid body on four sprung wheels, tyres with combined slip, engine, gearbox, brakes and driver aids.
// Right-handed, y up, the car looks along its local -z. SI units. Runs at a fixed 240 steps a second.
'use strict';
{
const S = window.SIM, { clamp, lerp, ss } = S, V = THREE.Vector3, G = 9.81;
// The driving model is the one from Tommys Trafikskola: torque converter or foot clutch, stalling, kept engine revs, the same tyre curve,
// springs, roll bars, brakes, anti-lock, traction and stability control, and the same ramps on pedals and wheel. The car is its 150 hp,
// front-wheel drive estate of 1480 kg, which is the size of the Linea. Only the ground, the collisions and the fuel are Solvik's own.
const TQ = [[0, 0], [600, 70], [1200, 150], [1700, 250], [3500, 250], [4800, 235], [5800, 195], [6500, 140], [7000, 40]]; // engine torque, Nm at full throttle
const torque = r => { for (let i = 1; i < TQ.length; i++) if (r < TQ[i][0]) { const a = TQ[i - 1], b = TQ[i]; return lerp(a[1], b[1], (r - a[0]) / (b[0] - a[0])); } return 0; };
const RPM = 60 / (2 * Math.PI), to = (x, w, s) => x < w ? Math.min(w, x + s) : Math.max(w, x - s), HC = .491, DY = .029, DZ = -.1; // HC: body origin above the road at rest. DY DZ: centre of mass from the origin
S.CAR = { m: 1480, I: new V(2243, 2677, 653), cg: .54, wf: -1.40, wr: 1.40, tw: .785, R: .335, Iw: 1.05, Ie: .22, gears: [-3.3, 0, 4.1, 2.35, 1.52, 1.15, .86, .68], final: 3.6, idle: 900, red: 6300, k: [36414, 31715], c: 3171, roll: 16444, rest: .16, kp: .11, ap: .13, rr: .0035, steer: .63, wheelTurn: 7.9, brake: [1800, 760], hand: 1250, park: 2600, clutch: 390, drag: .40, hx: .915, hz: 2.3, tank: 52 };
{ const C = S.CAR, f = (C.wr - DZ) / (C.wr - C.wf); C.N0 = [C.m * G * f / 2, C.m * G * (1 - f) / 2]; C.s0 = C.N0.map((n, i) => n / C.k[i]); }
const SURF = [{ mu: 1, wet: .74, roll: 1, n: 'asphalt' }, { mu: .55, wet: .42, roll: 9, n: 'grass' }, { mu: .84, wet: .58, roll: 1.4, n: 'cobbles' }, { mu: .95, wet: .70, roll: 1, n: 'paving' }]; S.SURF = SURF;

class Car {
  constructor() { const C = S.CAR; this.pos = new V(0, HC, 0); this.q = new THREE.Quaternion(); this.v = new V(); this.w = new V(); this.wheels = [0, 1, 2, 3].map(i => ({ i, front: i < 2, side: i % 2 ? 1 : -1, x: (i % 2 ? 1 : -1) * C.tw, z: i < 2 ? C.wf : C.wr, w: 0, a: 0, len: .131, comp: C.s0[i >> 1], steer: 0, Fz: 0, sr: 0, sa: 0, sp: 0, slip: 0, surf: 0, on: true, abs: 0, fx: 0, fy: 0, px: 0, pz: 0, gy: 0 }));
    Object.assign(this, { throttle: 0, brake: 0, gasP: 0, brkP: 0, steerIn: 0, clutch: 0, hand: false, gear: 2, mode: S.set.gearbox, sel: 'P', rpm: 0, we: 0, run: false, on: true, stalled: false, stalls: 0, pend: null, pendT: 0, hold: false, still: false, shiftT: 0, lk: 0, fuel: 41, odo: 12874.3, trip: 0, temp: 62, absOn: 0, tcOn: 0, escOn: 0, tcF: 1, damage: 0, hit: 0, cruise: 0, ax: 0, ay: 0, latA: 0, h: 0, sp: 0, f: new V(), r: new V(), u: new V(), cont: [], load: 0, steerW: 0, grind: 0 }); }
  place(x, z, h) { const y = S.city.height(x, z, S.car && S.car.floorY); this.pos.set(x, y + HC, z); this.q.setFromAxisAngle(new V(0, 1, 0), -h); this.v.set(0, 0, 0); this.w.set(0, 0, 0); for (const w of this.wheels) { w.w = 0; w.len = .131; w.comp = S.CAR.s0[w.i >> 1]; w.steer = 0; } this.steerIn = this.steerW = this.gasP = this.brkP = 0; this.shiftT = 0; this.pend = null; this.gear = this.real ? 1 : 2; this.hold = true; this.clutch = this.mode === 'manual' ? 1 : 0; this.sel = 'D'; this.sync(); }
  sync() { this.f.set(0, 0, -1).applyQuaternion(this.q); this.r.set(1, 0, 0).applyQuaternion(this.q); this.u.set(0, 1, 0).applyQuaternion(this.q); this.h = Math.atan2(this.f.x, -this.f.z); this.sp = this.v.dot(this.f); }
  get real() { return this.mode === 'manual' && S.set.clutch === 'real'; }
  /** driver input, once per frame: thr brk clu 0..1, steer -1..1. keyG keyB keyS keyC: that control is a key, so the foot or hand is ramped */
  drive(inp, dt) {
    const sp = this.sp, v = Math.abs(sp), C = S.CAR, man = this.mode === 'manual'; let { thr, brk } = inp, kG = inp.keyG && thr > 0, kB = inp.keyB && brk > 0;
    // automatic: brake pedal at a standstill selects reverse, as set out in the controls
    if (!man) { if (this.sel !== 'N') { if (this.sel === 'R') { [thr, brk, kG, kB] = [brk, thr, kB, kG]; if (sp > -.4 && brk > .05 && thr < .05) { this.revT = (this.revT || 0) + dt; if (this.revT > .18) this.sel = 'D'; } else this.revT = 0; } else { if (sp < .4 && brk > .05 && thr < .05 && !inp.holdBrake) { this.revT = (this.revT || 0) + dt; if (this.revT > .35) this.sel = 'R'; } else this.revT = 0; if (this.sel === 'P' && thr > .02) this.sel = 'D'; } } if (this.sel === 'R') this.gear = 0; else if (this.sel === 'N' || this.sel === 'P') this.gear = 1; else if (this.gear < 2) this.gear = 2; } else this.sel = this.gear === 0 ? 'R' : this.gear === 1 ? 'N' : 'M' + (this.gear - 1);
    if (this.cruise > 0) { if (brk > .05 || this.gear < 2 || this.hand) this.cruise = 0; else { const c = clamp((this.cruise - sp) * .35 + sp * .006, 0, .8); if (c > thr) { thr = c; kG = false; } } }
    this.still = !!inp.holdBrake && v < .6;
    // pedals: a key is pressed down at the speed of a foot, a real pedal is used as it is
    this.gasP = kG ? to(this.gasP, man && (sp < 3 && this.gear === 2 || this.clutch > .3) ? .42 : 1, (man ? 1.6 : 2.5) * dt) : thr > 0 ? to(this.gasP, thr, 9 * dt) : to(this.gasP, 0, 5 * dt);
    this.brkP = kB ? to(this.brkP, 1, (this.brkP < .35 ? 1.6 : 1.1) * dt) : brk > 0 ? to(this.brkP, brk, 9 * dt) : to(this.brkP, 0, 5 * dt);
    // clutch: the foot, or the help that does it for you
    if (!man) { this.clutch = 0; this.pend = null; } else { const u = inp.clu || 0; let c = this.clutch;
      if (inp.keyC) c = to(c, 1, 7 * dt); else if (u > .02) c = u; else if (this.real) c = c > .74 ? to(c, .73, 5 * dt) : c > .2 ? to(c, 0, (v > 3 ? 1.6 : .22 + this.gasP * .3) * dt) : to(c, 0, 3 * dt);
      if (!this.real) { if (this.pend !== null) { this.pendT -= dt; c = 1; this.gasP = Math.min(this.gasP, .1); if (this.pendT < .2 && this.gear !== this.pend) { this.clutch = 1; this.engage(this.pend); } if (this.pendT <= 0) { this.pend = null; c = .72; } } else if (this.gear !== 1 && this.run) { if (this.we * RPM < 1050 && (this.brkP > .02 || this.gasP < .02 && v < 1.2)) this.hold = true; if (this.hold) { c = to(c, 1, 8 * dt); if (this.gasP > .05 && this.brkP < .02) this.hold = false; } else if (!inp.keyC && u <= .02) c = c > .72 ? .72 : to(c, 0, (v > 3 ? 2 : .42) * dt); } }
      this.clutch = c; }
    // a stalled engine starts again when the clutch is all the way down; with the help on, or an automatic, by itself
    if (this.stalled && this.on && this.fuel > 0) { this.stallT += dt; if (this.stallT > .7 && (!this.real || this.clutch > .9)) { this.stalled = false; if (S.audio) S.audio.play('start'); } }
    this.throttle = this.on && this.fuel > 0 ? Math.pow(this.gasP, 1.25) : 0; this.brake = Math.pow(this.brkP, 1.35);
    // steering: keys turn the wheel at a human rate and give less lock with speed
    if (inp.keyS || !inp.steer) { const x = inp.steer, k = S.set.steerHelp ? clamp(1.05 - v / 22, .16, 1) : 1, b = x ? clamp(1.25 - v / 30, .5, 1.25) * (Math.sign(x) !== Math.sign(this.steerIn) ? 1.9 : 1) : v > .4 ? .55 + v * .1 : 0; this.steerIn = to(this.steerIn, x * k, b * dt); }
    else { const k = S.set.steerHelp && !inp.direct ? lerp(1, .16, ss(3, 42, v)) : 1; this.steerIn = to(this.steerIn, clamp(inp.steer, -1, 1) * k, 5 * dt); }
    this.steerW = this.steerIn * C.wheelTurn; this.grind = Math.max(0, this.grind - dt);
  }
  /** the gear lever. With the clutch pedal in use the lever grinds unless the clutch is down */
  engage(g) { if (g === this.gear) return true; if (g !== 1 && this.clutch < .55 && (this.run || Math.abs(this.sp) > .3) || g === 0 && this.sp > .8) { this.grind = .4; return false; } this.gear = g; this.lastShift = performance.now(); return true; }
  shift(d) { const g = clamp((this.pend === null ? this.gear : this.pend) + d, 0, 7); if (g === this.gear && this.pend === null) return false; if (g === 0 && this.sp > .8) return false; if (this.mode === 'manual' && !this.real) { this.pend = g; this.pendT = .42; return true; } return this.engage(g); }
  step(dt) {
    const C = S.CAR, city = S.city, wet = S.U.uWet.value, set = S.set.assists, F = _F.set(0, -C.m * G, 0), T = _T.set(0, 0, 0), W = this.wheels; this.sync(); const { f, r, u } = this, v0 = this.sp, v = Math.abs(v0), auto = this.mode !== 'manual';
    this.pos.addScaledVector(u, DY).addScaledVector(f, -DZ); // from here to the end pos is the centre of mass
    // traction control: closes the throttle while a driven wheel spins
    if (set.tc) { let U = 0; for (let i = 0; i < 2; i++) if (W[i].Fz > 100) U = Math.max(U, W[i].sp); const O = v < 3 ? .22 : .1; if (U > O) { this.tcF = Math.max(.04, this.tcF - dt * clamp((U - O) * 60, 1, 14)); if (this.throttle > .1 && this.run) this.tcOn = .25; } else this.tcF = Math.min(1, this.tcF + dt * 1.6); } else this.tcF = 1;
    this.tcOn = Math.max(0, this.tcOn - dt); this.spinUp = this.tcOn > 0;
    // engine, clutch or torque converter, gearbox
    const dw = (W[0].w + W[1].w) / 2, g = Math.min(this.throttle, 1) * (this.escOn > .05 ? .25 : 1); if (!this.on || this.fuel <= 0) { this.run = false; this.stalled = false; } else if (!this.run && !this.stalled) { this.run = true; this.we = Math.max(this.we, 1150 / RPM); if (!auto && this.gear !== 1 && this.clutch < .7) this.clutch = 1; }
    this.shiftT = Math.max(0, this.shiftT - dt);
    if (auto && this.gear >= 2) { const n = dw * C.gears[this.gear] * C.final * RPM, up = 1750 + 4150 * Math.pow(g, 1.4), dn = 1050 + 2100 * Math.pow(g, 1.6); if (this.shiftT <= 0) { if (n > up && this.gear < 7 && (this.tcOn <= 0 || n > C.red * .9)) { this.gear++; this.shiftT = .7; } else if (n < dn && this.gear > 2 && n * C.gears[this.gear - 1] / C.gears[this.gear] < C.red * .9) { this.gear--; this.shiftT = .55; } } }
    const ratio = C.gears[this.gear] * C.final, X = this.we * RPM; let Y = 0; this.load = 0;
    if (this.run) { let q = g * (auto && this.shiftT > .45 ? .45 : 1); if (X > C.red) q = 0; const rt = Math.min(1, q * (1 + 2.2 * Math.max(0, 1 - X / 6000))), fr = 9 + X * .0052, idle = clamp((900 - X) * .3, 0, 52), tq = rt * torque(X); Y = (tq - (1 - rt) * fr) * (this.tcF < 1 && ratio ? this.tcF : 1) + (X < 950 ? (1 - rt) * fr * .95 : 0) + idle * (1 - rt); this.load = tq / 250; this.fuel = Math.max(0, this.fuel - dt * Math.max(0, 12e-5 + Math.max(Y, 0) * this.we / 105e5) * (q < .02 && X > 1300 ? 0 : 1)); }
    else Y = -Math.sign(this.we) * Math.min(38, Math.abs(this.we) * C.Ie / dt);
    const at = dw * ratio, lock = m => clamp((this.we + dt * Y / C.Ie - at) / (dt * (1 / C.Ie + ratio * ratio / (2 * C.Iw))), -m, m); let Tc = 0, Tt = 0;
    if (ratio && auto) { const E = this.we, rt = .0021 * Math.pow(torque(1800) / 138, .6), q = E > 1 ? at / E : 0; if (q <= 1) { Tc = rt * E * E * Math.min(1, (1 - q) / .2); Tt = Tc * (q < .85 ? 2 - 1.176 * Math.max(q, 0) : 1); } else Tc = Tt = -rt * at * at * .5 * Math.min(1, (1 - E / at) / .2); this.lk = clamp(this.lk + dt * (this.gear > 2 && q > .82 && this.shiftT < .3 && X > 1150 ? 2.5 : -9), 0, 1); const Z = lock(420 * this.lk); Tc += Z; Tt += Z; }
    else if (ratio) { const c = clamp((.7 - this.clutch) / .42, 0, 1); Tc = Tt = lock(C.clutch * c * c * (3 - 2 * c)); }
    this.we = Math.max(0, this.we + dt * (Y - Tc) / C.Ie); if (this.run && this.we * RPM < (auto ? 150 : 430)) { this.run = false; this.stalled = true; this.stallT = 0; if (!auto) { this.stalls++; if (this.onStall) this.onStall(); } }
    this.rpm = S.damp(this.rpm, this.we * RPM, 40, dt); const Tw = Tt * ratio / 2 * .93;
    // stability control: brake one wheel when the car turns more or less than the steering asks for
    const st = clamp(this.steerIn, -1, 1) * C.steer, L = C.wr - C.wf, eb = _eb; eb[0] = eb[1] = eb[2] = eb[3] = 0;
    if (set.esc && v0 > 5) { const m = (Math.abs(this.latA) + 1.6) / v0, X2 = clamp(-v0 * Math.tan(st) / (L * (1 + (v0 / 25) ** 2)), -m, m), y = this.w.y, e = y - X2, over = Math.abs(y) > Math.abs(X2) || y * X2 < 0; if (Math.abs(e) > .1) { eb[(over ? 0 : 2) + (e > 0 ? 1 : 0)] = Math.min(1500, (Math.abs(e) - .1) * 9000); this.escOn = .3; } } this.escOn = Math.max(0, this.escOn - dt);
    // steering angles (Ackermann)
    const Rr = Math.abs(st) > .001 ? L / Math.tan(Math.abs(st)) : 1e6, inn = Math.atan(L / (Rr - C.tw + .045)), out = Math.atan(L / (Rr + C.tw - .045)); W[0].steer = st > 0 ? out : -inn; W[1].steer = st > 0 ? inn : -out;
    for (let k = 0; k < 4; k += 2) { const a = W[k], b = W[k + 1], m = Math.max(0, a.comp > b.comp ? C.k[k >> 1] * b.comp : C.k[k >> 1] * a.comp); a.ar = clamp((a.comp - b.comp) * C.roll, -m, m); b.ar = -a.ar; }
    let abs = false;
    for (const w of W) { const i = w.front ? 0 : 1, p = _p.set(w.x, -HC - DY, w.z - DZ).applyQuaternion(this.q), px = this.pos.x + p.x, py = this.pos.y + p.y, pz = this.pos.z + p.z, h = city.height(px, pz, py + .97), gx = S.world.gx, gz = S.world.gz, ng = 1 / Math.hypot(gx, 1, gz), n = _n.set(-gx * ng, ng, -gz * ng), vc = _vc.copy(this.w).cross(p).add(this.v); w.px = px; w.pz = pz; w.gy = h; w.surf = city.surface(px, pz);
      w.comp = clamp(C.s0[i] + (h - py) / Math.max(u.y, .3), -.05, .3); const len = clamp(.131 - (w.comp - C.s0[i]), .02, C.rest + .05); w.cv = clamp((w.len - len) / dt, -3, 3); w.len = len;
      const N = w.comp > 0 ? clamp(C.k[i] * w.comp + C.c * clamp(-vc.dot(n), -1.5, 1.5) + (w.comp > .2 ? (w.comp - .2) * 16e4 : 0) + w.ar, 0, 16000) : 0; w.Fz = N; w.on = N > 0;
      const a = _wf.set(Math.sin(w.steer), 0, -Math.cos(w.steer)).applyQuaternion(this.q); a.addScaledVector(n, -a.dot(n)).normalize(); const b = _wr.crossVectors(a, n), lt = vc.dot(a), la = vc.dot(b), ut = Math.max(Math.abs(lt), 2.2), sf = SURF[w.surf] || SURF[0], mu = lerp(sf.mu, sf.wet, wet), sr = (w.w * C.R - lt) / ut, sg = Math.sign(lt); w.sp = w.front && Tw ? sr * Math.sign(Tw) : 0;
      let Tb = this.brake * C.brake[i] + eb[w.i]; if (set.abs && Tb > 0 && Math.abs(lt) > 1.6 && sr * sg < -.13) { Tb *= mu < .4 ? .06 : .25; if (this.brake > .02) { w.abs = 1; abs = true; } } else w.abs = 0; if (this.fail) Tb = eb[w.i]; if (!w.front) Tb += (this.hand ? C.hand : 0) + (this.sel === 'P' ? C.park : 0);
      const kt = mu * N * 2.7 / C.kp * C.R / ut, sa = Math.atan2(-la, ut), x = sr / C.kp, y = sa / C.ap, q = Math.hypot(x, y), m = q > 1e-5 ? Math.sin(1.42 * Math.atan(1.9 * q)) / q : 2.7, fx = mu * N * m * x, fy = mu * N * m * y * clamp(1.05 - .16 * (N / C.N0[i] - 1), .55, 1);
      const Tn = (w.front ? Tw : 0) - fx * C.R - Math.sign(w.w) * N * C.rr * sf.roll, J = C.Iw + dt * kt * C.R; w.w += dt * Tn / J; const bm = Tb * dt / J; w.w = Math.abs(w.w) <= bm ? 0 : w.w - Math.sign(w.w) * bm; w.a += w.w * dt; w.sr = sr; w.sa = sa; w.slip = q; w.fx = fx; w.fy = fy;
      const Fw = _Fw.copy(n).multiplyScalar(N).addScaledVector(a, fx).addScaledVector(b, fy); F.add(Fw); T.add(_t.copy(p).cross(Fw)); }
    if (abs) this.absOn = .2; else this.absOn = Math.max(0, this.absOn - dt);
    const sp = Math.hypot(this.v.x, this.v.z), D = C.drag * sp; F.x -= this.v.x * D; F.z -= this.v.z * D;
    // integrate
    this.v.addScaledVector(F, dt / C.m); const iq = _q.copy(this.q).invert(), tl = T.applyQuaternion(iq), wl = _w.copy(this.w).applyQuaternion(iq); tl.x -= wl.y * wl.z * (C.I.z - C.I.y); tl.y -= wl.z * wl.x * (C.I.x - C.I.z); tl.z -= wl.x * wl.y * (C.I.y - C.I.x); wl.x += tl.x / C.I.x * dt; wl.y += tl.y / C.I.y * dt; wl.z += tl.z / C.I.z * dt; this.w.copy(wl).applyQuaternion(this.q);
    // standing still: brakes that can hold the slope hold it completely
    const E = C.m * G * Math.hypot(S.world.gx, S.world.gz), z = (this.brake * 2 * (C.brake[0] + C.brake[1]) + (this.hand ? 2500 : 0) + (this.sel === 'P' ? 5000 : 0) + (this.still ? 3000 : 0)) / C.R; if (sp < (this.still ? .6 : .07) && z > E * 1.3 && Math.abs(Tw) * 2 / C.R < z) { this.v.x = this.v.z = 0; this.w.y = 0; }
    this.pos.addScaledVector(this.v, dt); const a = this.w, dq = _dq.set(a.x * dt / 2, a.y * dt / 2, a.z * dt / 2, 0).multiply(this.q); this.q.x += dq.x; this.q.y += dq.y; this.q.z += dq.z; this.q.w += dq.w; this.q.normalize();
    this.pos.addScaledVector(_a.set(0, 1, 0).applyQuaternion(this.q), -DY).addScaledVector(_a.set(0, 0, -1).applyQuaternion(this.q), DZ);
    const al = _a.copy(F).multiplyScalar(1 / C.m), ay = al.dot(r); this.ax = S.damp(this.ax, al.dot(f), 12, dt); this.ay = S.damp(this.ay, ay, 12, dt); this.latA = S.damp(this.latA, ay, 22, dt); const m = Math.abs(this.v.dot(f)) * dt; this.odo += m / 1000; this.trip += m / 1000; if (this.run) this.temp += (90 - this.temp) * dt * .006; this.hit = Math.max(0, this.hit - dt * 2);
    if (this.pos.y < -20 || !isFinite(this.pos.x) || !isFinite(this.q.w)) { this.lost = true; }
  }
  /** the car's footprint for collision tests */
  box() { const o = this._b || (this._b = {}); o.x = this.pos.x; o.z = this.pos.z; o.hx = S.CAR.hz; o.hz = S.CAR.hx; o.a = this.h - Math.PI / 2; o.c = Math.cos(o.a); o.s = Math.sin(o.a); return o; }
  /** impulse at a contact: nx nz points from the obstacle to the car */
  bump(cx, cz, nx, nz, depth, ov, om) { const C = S.CAR; this.pos.x += nx * depth * (om ? .5 : 1); this.pos.z += nz * depth * (om ? .5 : 1); const rx = cx - this.pos.x, rz = cz - this.pos.z, wy = this.w.y, vx = this.v.x + wy * rz - (ov ? ov.x : 0), vz = this.v.z - wy * rx - (ov ? ov.z : 0), vn = vx * nx + vz * nz; if (vn >= 0) return 0; const im = 1 / C.m + (om ? 1 / om : 0), rn = rz * nx - rx * nz, k = im + rn * rn / C.I.y, j = -(1 + .12) * vn / k, tx = -nz, tz = nx, vt = vx * tx + vz * tz, rt = rz * tx - rx * tz, jt = clamp(-vt / (im + rt * rt / C.I.y), -.35 * j, .35 * j), jx = nx * j + tx * jt, jz = nz * j + tz * jt; this.v.x += jx / C.m; this.v.z += jz / C.m; this.w.y += (rz * jx - rx * jz) / C.I.y; const hard = -vn; if (hard > .8) { this.hit = Math.max(this.hit, Math.min(1, hard / 9)); this.damage = Math.min(100, this.damage + Math.max(0, hard - 1.4) * 2.6); this.w.x += (Math.random() - .5) * hard * .05; this.w.z += (Math.random() - .5) * hard * .05; } this.cont.push({ v: hard, x: cx, z: cz }); return j; }
  collide() { const b = this.box(), city = S.city, L = city.near(this.pos.x, this.pos.z, 3.2, _near); for (const o of L) { if (o.y0 !== undefined && (this.pos.y < o.y0 - .3 || this.pos.y > (o.y1 === undefined ? o.y0 + 5 : o.y1))) continue; if (o.r !== undefined) { const dx = o.x - b.x, dz = o.z - b.z, u = dx * b.c + dz * b.s, v = -dx * b.s + dz * b.c, qx = clamp(u, -b.hx, b.hx), qz = clamp(v, -b.hz, b.hz); let ex = u - qx, ez = v - qz, d = Math.hypot(ex, ez); if (d >= o.r) continue; if (d < 1e-4) { const px = b.hx - Math.abs(u), pz = b.hz - Math.abs(v); if (px < pz) { ex = Math.sign(u) || 1; ez = 0; d = -px; } else { ex = 0; ez = Math.sign(v) || 1; d = -pz; } } else { ex /= d; ez /= d; } const nx = -(ex * b.c - ez * b.s), nz = -(ex * b.s + ez * b.c), cx = b.x + qx * b.c - qz * b.s, cz = b.z + qx * b.s + qz * b.c; const j = this.bump(cx, cz, nx, nz, o.r - d); if (j) this.lastHit = o; } else { const h = S.sat(b, o); if (h) { this.bump(h.cx, h.cz, h.nx, h.nz, h.d); this.lastHit = o; } } this.box(); } }
}
const _F = new V(), _T = new V(), _a = new V(), _wf = new V(), _wr = new V(), _p = new V(), _vc = new V(), _Fw = new V(), _t = new V(), _w = new V(), _q = new THREE.Quaternion(), _dq = new THREE.Quaternion(), _n = new V(), _eb = [0, 0, 0, 0], _near = [];
/** overlap of two turned rectangles: normal from b to a, depth, contact point */
S.sat = (a, b) => { const dx = a.x - b.x, dz = a.z - b.z; if (dx * dx + dz * dz > (Math.hypot(a.hx, a.hz) + Math.hypot(b.hx, b.hz)) ** 2) return null; let best = 1e9, nx = 0, nz = 0; for (const [c, s] of [[a.c, a.s], [-a.s, a.c], [b.c, b.s], [-b.s, b.c]]) { const d = dx * c + dz * s, ra = a.hx * Math.abs(a.c * c + a.s * s) + a.hz * Math.abs(-a.s * c + a.c * s), rb = b.hx * Math.abs(b.c * c + b.s * s) + b.hz * Math.abs(-b.s * c + b.c * s), o = ra + rb - Math.abs(d); if (o <= 0) return null; if (o < best) { best = o; const q = d < 0 ? -1 : 1; nx = c * q; nz = s * q; } }
  let cx = 0, cz = 0, n = 0; const cor = (p, q) => { for (const i of [-1, 1]) for (const j of [-1, 1]) { const x = p.x + p.c * i * p.hx - p.s * j * p.hz, z = p.z + p.s * i * p.hx + p.c * j * p.hz, ux = (x - q.x) * q.c + (z - q.z) * q.s, uz = -(x - q.x) * q.s + (z - q.z) * q.c; if (Math.abs(ux) <= q.hx + .03 && Math.abs(uz) <= q.hz + .03) { cx += x; cz += z; n++; } } }; cor(a, b); cor(b, a); if (!n) { cx = a.x; cz = a.z; n = 1; } return { d: best, nx, nz, cx: cx / n, cz: cz / n }; };
S.Car = Car;
}
