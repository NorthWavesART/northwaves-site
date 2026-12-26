"""Pedestrian (rigid parts) and small props."""
import math
from wc_common import MB, make_root, export_fbx, stash, tri_count, empty

def part(root, name, build, origin=(0, 0, 0), parent=None, smooth=40):
    mb = MB(); build(mb)
    return mb.to_object(name, parent or root, origin, smooth=smooth, weld=True, recalc=True)

def limb(mb, top, bot, r0, r1, mat, n=8, sx=1.0, sy=1.0):
    mb.frustum(bot, top, r1, r0, n, mat, sx=sx, sy=sy)

def _spline(rings, sub):
    """Catmull-Rom resampling of (z, rx, ry, cx, cy) rings so profiles curve instead of kinking."""
    R = [tuple(r) + (0.0,) * (5 - len(r)) for r in rings]
    if sub <= 1 or len(R) < 3: return R
    out = []
    for i in range(len(R) - 1):
        p0, p1, p2, p3 = R[max(i - 1, 0)], R[i], R[i + 1], R[min(i + 2, len(R) - 1)]
        for k in range(sub):
            t = k / sub
            out.append(tuple(0.5 * (2 * p1[j] + (p2[j] - p0[j]) * t + (2 * p0[j] - 5 * p1[j] + 4 * p2[j] - p3[j]) * t * t + (3 * p1[j] - p0[j] - 3 * p2[j] + p3[j]) * t ** 3) for j in range(5)))
    out.append(R[-1])
    return out

def loft(mb, rings, mat, n=20, e=2.0, cap0=True, cap1=True, sub=3, dome=(False, False)):
    """Smooth tube through rings (z, rx, ry[, cx, cy]); e > 2 squarer section; dome rounds off an end."""
    rings = _spline(rings, sub)
    for end, on in ((0, dome[0]), (-1, dome[1])):
        if not on: continue
        r = rings[end]; d = min(r[1], r[2]) * 0.75 * (1 if (rings[0][0] < rings[-1][0]) == (end == -1) else -1)
        ext = [(r[0] + d * math.sin(a), r[1] * math.cos(a), r[2] * math.cos(a), r[3], r[4]) for a in (0.45, 0.85, 1.2, 1.45)]
        rings = (list(reversed(ext)) + rings) if end == 0 else (rings + ext)
    p = 2.0 / e
    def P(r, k):
        a = 2 * math.pi * (k + 0.5) / n
        c, s_ = math.cos(a), math.sin(a)
        return (r[3] + r[1] * math.copysign(abs(c) ** p, c), r[4] + r[2] * math.copysign(abs(s_) ** p, s_), r[0])
    for i in range(len(rings) - 1):
        for k in range(n):
            mb.face([P(rings[i], k), P(rings[i], k + 1), P(rings[i + 1], k + 1), P(rings[i + 1], k)], mat)
    if cap0: mb.face([P(rings[0], k) for k in range(n)], mat)
    if cap1: mb.face([P(rings[-1], k) for k in range(n - 1, -1, -1)], mat)

def skull(mb, c, W, D, H, mat, seg=32, rings=22, grow=0.0, cut=None):
    """Head-shaped shell: narrow jaw, chin forward, skull tucked in at the neck.
    cut(phi_sin) -> lowest unit height kept (used for hair shells with a hairline)."""
    def P(i, j):
        ph = 2 * math.pi * i / seg
        zlo = cut(math.sin(ph)) if cut else -1.0
        th = math.acos(zlo) * j / rings
        x, y, z = math.sin(th) * math.cos(ph), math.sin(th) * math.sin(ph), math.cos(th)
        t = max(0.0, -z)
        sx = 1 - 0.27 * t ** 1.6 + (0.05 * max(0.0, -y) if z > 0 else 0.0)
        sy = (1 - 0.10 * t * t) if y > 0 else (1 - 0.38 * t ** 1.5)
        sz = 1.10 if z < 0 else 1.0
        fwd = 0.014 * t * max(0.0, y)                       # chin and jaw sit forward
        return (c[0] + x * (W + grow) * sx, c[1] + y * (D + grow) * sy + fwd, c[2] + z * (H + grow) * sz)
    for j in range(rings):
        for i in range(seg):
            mb.face([P(i, j + 1), P(i + 1, j + 1), P(i + 1, j), P(i, j)], mat)

# name -> build parameters. hs scales height; sh = shoulder half width; waist, hipw = half widths.
PEDS = {
    'ped':    dict(fem=False, hs=1.00, sh=0.190, chest=0.118, waist=0.150, hipw=0.165, top='long',   bottom='pants',  hair='short'),
    'ped_m2': dict(fem=False, hs=0.98, sh=0.200, chest=0.135, waist=0.185, hipw=0.180, top='tee',    bottom='pants',  hair='buzz'),
    'ped_m3': dict(fem=False, hs=1.03, sh=0.185, chest=0.110, waist=0.140, hipw=0.155, top='jacket', bottom='pants',  hair='short'),
    'ped_m4': dict(fem=False, hs=0.99, sh=0.192, chest=0.120, waist=0.158, hipw=0.165, top='tee',    bottom='shorts', hair='short'),
    'ped_hero': dict(fem=True, hs=0.96, sh=0.163, chest=0.108, waist=0.120, hipw=0.170, top='tee',    bottom='pants',  hair='tail'),
    'ped_f1': dict(fem=True,  hs=0.93, sh=0.160, chest=0.108, waist=0.118, hipw=0.168, top='long',   bottom='pants',  hair='long'),
    'ped_f2': dict(fem=True,  hs=0.95, sh=0.158, chest=0.105, waist=0.115, hipw=0.165, top='tee',    bottom='skirt',  hair='bun'),
    'ped_f3': dict(fem=True,  hs=0.91, sh=0.165, chest=0.112, waist=0.128, hipw=0.175, top='jacket', bottom='pants',  hair='tail'),
}

def build_ped(name='ped'):
    q = PEDS[name]; fem = q['fem']; hs = q['hs']
    root = make_root(name)
    Z = lambda z: z * hs
    tfz = lambda p: (p[0], p[1], p[2] * hs)
    sh, ch, wa, hw = q['sh'], q['chest'], q['waist'], q['hipw']
    top, bottom, hair_k = q['top'], q['bottom'], q['hair']
    jk = 0.014 if top == 'jacket' else 0.0
    ar = 0.043 if fem else 0.050                      # upper arm radius
    SH_X, SH_Z, EL_Z, WR_Z = sh + ar * 0.18, 1.43, 1.14, 0.88
    HIP_X, HIP_Z, KNEE_Z = hw * 0.55, 0.92, 0.50
    thr = hw * 0.53
    HW, HD, HH = (0.072, 0.090, 0.108) if fem else (0.076, 0.096, 0.112)
    HC = (0.0, 0.008, 1.665)

    def mk(nm, fn, origin, parent=None, smooth=88):
        mb = MB(); mb.tf = tfz; fn(mb)
        return mb.to_object(nm, parent or root, (origin[0], origin[1], Z(origin[2])), smooth=smooth, weld=True, recalc=True)

    def hips(mb):
        if bottom == 'skirt':
            loft(mb, [(1.05, wa, wa * 0.72), (0.96, hw + 0.012, hw * 0.74), (0.80, hw + 0.035, hw * 0.80), (0.60, hw + 0.060, hw * 0.88)], 'pants', e=2.05, n=24)
        else:
            gd = 0.030 if fem else 0.014                                                       # seat depth, behind the hip line
            loft(mb, [(1.05, wa, wa * 0.70), (0.99, hw * 0.97, hw * 0.70, 0, -gd * 0.3), (0.93, hw, hw * 0.72, 0, -gd), (0.88, hw * 0.97, hw * 0.70, 0, -gd * 0.8), (0.84, hw * 0.80, hw * 0.60, 0, -gd * 0.3)], 'pants', e=2.05, n=24, dome=(False, True))
        loft(mb, [(1.062, wa + 0.004, wa * 0.72 + 0.004), (1.030, wa + 0.005, wa * 0.72 + 0.005)], 'belt', e=2.08, n=24, sub=1)
        mb.box(-0.022, wa * 0.72, 1.032, 0.022, wa * 0.72 + 0.012, 1.060, 'rim')          # buckle

    def torso(mb):
        bust = 0.022 if fem else 0.006
        r = [(1.02, wa + jk, wa * 0.70 + jk), (1.12, wa * 0.98 + jk, wa * 0.69 + jk), (1.22, (wa * 1.3 + sh * 0.7) * 0.5 + jk, ch * 0.90 + jk, 0, bust * 0.3),
             (1.34, sh * 0.97 + jk, ch + jk, 0, bust), (1.41, sh + jk, ch * 0.92 + jk, 0, bust * 0.3), (1.455, sh * 0.90 + jk, ch * 0.78 + jk),
             (1.490, sh * 0.60 + jk * 0.5, ch * 0.64), (1.515, 0.080, 0.070), (1.535, 0.058, 0.058)]
        if top == 'jacket':
            r = [(0.90, hw + 0.022, hw * 0.74 + 0.02), (0.96, hw + 0.020, hw * 0.74 + 0.018)] + r
        loft(mb, r, 'shirt', e=2.08, n=24)
        loft(mb, [(1.50, 0.056, 0.058, 0, 0.004), (1.575, 0.050 if fem else 0.056, 0.054, 0, 0.008)], 'skin', n=16, sub=1)   # neck
        fy = ch + jk
        if top == 'jacket':                                                                # open front, collar
            fb = fy + (0.030 if fem else 0.013)
            mb.face([(-0.050, fb - 0.012, 1.475), (0.050, fb - 0.012, 1.475), (0.0, fb + 0.004, 1.24)], 'shirt_in')
            mb.box(-0.004, fb - 0.02, 0.93, 0.004, fb + 0.002, 1.24, 'belt')                # front seam
            for sx in (-1, 1):                                                              # lapels
                mb.face([(sx * 0.050, fb - 0.010, 1.478), (sx * 0.100, fb - 0.022, 1.44), (sx * 0.012, fb + 0.006, 1.27)], 'shirt')

    def head(mb):
        skull(mb, HC, HW, HD, HH, 'skin')
        cx, cy, cz = HC; f = cy + HD
        loft(mb, [(cz - 0.040, 0.014, 0.007, 0, f - 0.008), (cz - 0.031, 0.0165 if not fem else 0.014, 0.016, 0, f - 0.002),
                  (cz - 0.012, 0.010, 0.010, 0, f - 0.006), (cz + 0.014, 0.0085, 0.006, 0, f - 0.008)], 'skin', n=12, dome=(True, True))       # nose
        for sx in (-1, 1):
            ex = sx * 0.031
            mb.sphere((ex, f - 0.016, cz + 0.004), 0.0155, 0.010, 0.0085, 14, 8, 'eye_white')
            mb.sphere((ex, f - 0.0095, cz + 0.004), 0.0072, 0.005, 0.0072, 8, 5, 'iris')
            mb.sphere((ex, f - 0.006, cz + 0.004), 0.0034, 0.003, 0.0034, 6, 4, 'eye')
            mb.sphere((ex, f - 0.016, cz + 0.0125), 0.0185, 0.011, 0.0050, 10, 5, 'skin')                                    # upper lid
            mb.sphere((ex * 1.05, f - 0.010, cz + 0.026), 0.021, 0.008, 0.0042 if not fem else 0.003, 8, 4, 'hair')            # brow
            mb.sphere((sx * HW * 0.985, cy - 0.012, cz - 0.004), 0.008, 0.017, 0.030, 12, 8, 'skin')                          # ear
        ly = cy + HD * 0.80
        mb.sphere((0, ly, cz - 0.0605), 0.023, 0.012, 0.0055, 14, 7, 'lips')
        mb.sphere((0, ly - 0.002, cz - 0.0695), 0.019, 0.012, 0.0062 if fem else 0.005, 14, 7, 'lips')

    def hair(mb):
        cx, cy, cz = HC; c2 = (cx, cy - 0.004, cz + 0.002)
        if hair_k == 'buzz':
            skull(mb, c2, HW, HD, HH, 'hair', grow=0.0035, cut=lambda s_: -0.02 + 0.50 * s_); return
        g = 0.012 if not fem else 0.016
        skull(mb, c2, HW, HD, HH, 'hair', grow=g, cut=lambda s_: -0.10 + 0.56 * s_)
        mb.sphere((0, cy + HD * 0.55, cz + HH * 0.80), HW * 0.95, 0.045, 0.030, 16, 8, 'hair')                               # fringe volume
        if hair_k == 'long':
            loft(mb, [(cz + 0.02, HW + 0.020, 0.062, 0, cy - 0.050), (cz - 0.08, HW + 0.024, 0.060, 0, cy - 0.058),
                      (1.44, HW + 0.030, 0.052, 0, cy - 0.066), (1.36, HW + 0.018, 0.034, 0, cy - 0.072)], 'hair', n=20, e=2.1, dome=(True, False))
        elif hair_k == 'bun':
            mb.sphere((0, cy - HD * 0.80, cz + HH * 0.62), 0.045, 0.045, 0.042, 16, 10, 'hair')
        elif hair_k == 'tail':
            mb.sphere((0, cy - HD * 0.98, cz + HH * 0.30), 0.030, 0.030, 0.030, 8, 6, 'hair')
            loft(mb, [(cz + 0.03, 0.026, 0.024, 0, cy - HD - 0.020), (cz - 0.10, 0.030, 0.026, 0, cy - HD - 0.030), (1.40, 0.012, 0.012, 0, cy - HD - 0.020)], 'hair', n=14, dome=(True, False))

    def cap(mb):
        cz = HC[2]
        loft(mb, [(cz + 0.050, HW + 0.020, HD + 0.022, 0, 0.004), (cz + 0.110, HW + 0.030, HD + 0.034, 0, 0.004), (cz + 0.128, HW + 0.010, HD + 0.010, 0, 0.004)], 'cap', n=22)
        mb.box(-0.080, HD - 0.01, cz + 0.050, 0.080, HD + 0.105, cz + 0.062, 'cap')
        mb.box(-0.02, HD + 0.026, cz + 0.076, 0.02, HD + 0.040, cz + 0.104, 'rim')

    def vest(mb):
        k = 0.022 + jk
        loft(mb, [(1.04, wa + k, wa * 0.70 + k), (1.25, (wa + sh) * 0.5 + k, ch + k), (1.36, sh * 0.95 + k, ch + k + 0.004), (1.455, sh * 0.80 + k, ch * 0.80 + k)], 'vest', e=2.3, n=24)
        mb.box(-0.09, ch + k - 0.004, 1.30, 0.09, ch + k + 0.008, 1.36, 'rim')

    mk('hips', hips, (0, 0, 0.94)); mk('torso', torso, (0, 0, 1.04)); mk('head', head, (0, 0, 1.52))
    mk('hair', hair, (0, 0, 1.52)); mk('cap', cap, (0, 0, 1.52)); mk('vest', vest, (0, 0, 1.04))
    hands = []
    for side, sx in (('l', -1), ('r', 1)):
        x = sx * SH_X; sleeve = 'shirt'; fore_mat = 'skin' if top == 'tee' else 'shirt'
        def arm(mb):
            xi = x - sx * 0.012; a0 = ar + jk * 0.5                      # shoulder leans in and is capped by a rounded deltoid
            if top == 'tee':
                loft(mb, [(SH_Z + 0.005, ar * 0.98, ar * 1.04, xi), (1.385, ar * 1.20, ar * 1.16, x - sx * 0.004), (1.32, ar * 1.12, ar * 1.10, x), (1.27, ar * 1.08, ar * 1.08, x)], 'shirt', n=18, dome=(True, False))
                loft(mb, [(1.29, ar * 0.94, ar * 0.97, x), (1.23, ar * 0.97, ar * 1.02, x, 0.004), (EL_Z - 0.01, ar * 0.78, ar * 0.80, x)], 'skin', n=18, dome=(False, True))
            else:
                loft(mb, [(SH_Z + 0.005, a0 * 0.98, a0 * 1.04, xi), (1.385, a0 * 1.20, a0 * 1.16, x - sx * 0.004), (1.31, a0 * 1.06, a0 * 1.06, x), (1.23, a0 * 1.02, a0 * 1.06, x, 0.004), (EL_Z - 0.01, a0 * 0.84, a0 * 0.86, x)], 'shirt', n=18, dome=(True, False))
        def fore(mb):
            e0 = ar * 0.84 + (jk * 0.5 if fore_mat == 'shirt' else 0)
            mb.sphere((x, 0, EL_Z), e0, e0, e0, 18, 10, fore_mat)
            loft(mb, [(EL_Z, e0, e0, x), (1.05, e0 * 0.96, e0 * 0.98, x, 0.004), (WR_Z + 0.005, ar * 0.58 + (jk * 0.5 if fore_mat == 'shirt' else 0), ar * 0.62 + (jk * 0.5 if fore_mat == 'shirt' else 0), x, 0.008)], fore_mat, n=18)
            hs_ = 0.90 if fem else 1.0
            loft(mb, [(WR_Z + 0.012, 0.020 * hs_, 0.026 * hs_, x, 0.008), (WR_Z - 0.02, 0.017 * hs_, 0.040 * hs_, x, 0.012), (WR_Z - 0.062, 0.016 * hs_, 0.042 * hs_, x, 0.014),
                      (WR_Z - 0.105, 0.014 * hs_, 0.038 * hs_, x, 0.022), (WR_Z - 0.142, 0.010 * hs_, 0.028 * hs_, x, 0.032)], 'skin', n=16, e=2.3, dome=(False, True))      # palm + fingers
            for fk in (-1, 0, 1):                                                                                           # finger gaps
                mb.box(x - 0.016 * hs_, 0.022 + fk * 0.019 - 0.001, WR_Z - 0.146, x + 0.016 * hs_, 0.022 + fk * 0.019 + 0.001, WR_Z - 0.085, 'eye')
            mb.sphere((x - sx * 0.004, 0.056 * hs_, WR_Z - 0.050), 0.011 * hs_, 0.013 * hs_, 0.034 * hs_, 8, 5, 'skin')       # thumb
        a = mk('arm_' + side, arm, (x, 0, SH_Z))
        fa = mk('forearm_' + side, fore, (x, 0, EL_Z), parent=a)
        hands.append(('hand_' + side, fa))
        hx = sx * HIP_X
        thigh_mat = 'skin' if bottom == 'skirt' else 'pants'
        shin_mat = 'pants' if bottom == 'pants' else 'skin'
        def leg(mb):
            rr = thr * (0.86 if bottom == 'skirt' else 1.0)
            mb.sphere((hx, 0, HIP_Z - 0.02), rr, rr * 1.04, rr, 20, 10, thigh_mat); gb = -(0.016 if fem else 0.006)                # gb: thigh sits back under the seat
            if bottom == 'shorts':
                loft(mb, [(HIP_Z - 0.02, rr, rr * 1.06, hx, gb), (0.78, rr * 0.99, rr * 1.04, hx, gb * 0.6), (0.60, rr * 0.84, rr * 0.88, hx)], 'pants', n=20)
                loft(mb, [(0.62, rr * 0.74, rr * 0.78, hx), (KNEE_Z - 0.01, rr * 0.66, rr * 0.70, hx)], 'skin', n=20)
            else:
                loft(mb, [(HIP_Z - 0.02, rr, rr * 1.06, hx, gb), (0.80, rr * 0.99, rr * 1.04, hx, gb * 0.6), (0.66, rr * 0.83, rr * 0.88, hx), (KNEE_Z - 0.01, rr * 0.64, rr * 0.68, hx)], thigh_mat, n=20)
        def shin(mb):
            k = thr * (0.56 if shin_mat == 'skin' else 0.66)
            mb.sphere((hx, 0.004, KNEE_Z), k * 1.02, k * 1.08, k * 1.05, 18, 10, shin_mat)
            if shin_mat == 'pants':
                loft(mb, [(KNEE_Z, k, k * 1.05, hx), (0.36, k * 0.98, k * 1.02, hx, -0.006), (0.085, k * 0.86, k * 0.92, hx, 0.0)], 'pants', n=20)
            else:
                loft(mb, [(KNEE_Z, k, k * 1.05, hx), (0.37, k * 1.04, k * 1.10, hx, -0.012), (0.20, k * 0.70, k * 0.74, hx, -0.006), (0.085, k * 0.58, k * 0.62, hx, 0.0)], 'skin', n=20)
            fw = 0.044 if fem else 0.050
            mb.box(hx - fw, -0.082, 0.0, hx + fw, 0.165, 0.022, 'sole')
            loft(mb, [(0.020, fw, 0.082, hx, 0.0), (0.060, fw * 0.96, 0.078, hx, -0.002), (0.105, fw * 0.80, 0.060, hx, -0.012)], 'shoes', n=18, e=2.2, dome=(False, True))   # heel + ankle
            mb.sphere((hx, 0.095, 0.022), fw * 0.98, 0.078, 0.046, 18, 8, 'shoes', zmin=0.0)                                                              # toe box
            mb.box(hx - 0.018, 0.035, 0.060, hx + 0.018, 0.085, 0.066, 'rim')                                                                           # laces
        l = mk('leg_' + side, leg, (hx, 0, HIP_Z))
        mk('shin_' + side, shin, (hx, 0, KNEE_Z), parent=l)
    for o in root.children:                       # child origins were given in root space
        for c in o.children:
            c.location = tuple(c.location[i] - o.location[i] for i in range(3))
    for n, fa in hands:                           # grip points (forearm-local)
        empty(n, (0, 0.018, Z(WR_Z - 0.06) - Z(EL_Z)), fa, 0.04)
    return root

# ------------------------------------------------------------------ props
def simple(name, build, smooth=35, children=None):
    root = make_root(name)
    mb = MB(); build(mb)
    mb.to_object('mesh', root, smooth=smooth, weld=True, recalc=True)
    return root

def build_signal():
    root = make_root('prop_signal')
    mb = MB()
    mb.box(-0.17, -0.12, 0.0, 0.17, 0.10, 1.02, 'trim')
    mb.box(-0.21, -0.14, -0.02, 0.21, -0.12, 1.04, 'pole')        # backplate
    mb.frustum((0, -0.02, -0.12), (0, -0.02, 0.0), 0.05, 0.05, 8, 'pole')
    for k in range(3):   # visors
        z = 0.84 - k * 0.32
        mb.box(-0.13, 0.10, z + 0.11, 0.13, 0.24, z + 0.125, 'trim')
    mb.to_object('housing', root, smooth=35, weld=True, recalc=True)
    for k, n in enumerate(('red', 'yellow', 'green')):
        z = 0.84 - k * 0.32
        m = MB()
        m.frustum((0, 0.095, z), (0, 0.125, z), 0.105, 0.095, 14, n, axis='y')
        m.to_object(n, root, origin=(0, 0.10, z), smooth=35, weld=True, recalc=True)
    return root

def b_cash(mb):
    for k in range(3):
        z = 0.02 + k * 0.045
        dx = (k - 1) * 0.02
        mb.box(-0.16 + dx, -0.08, z, 0.16 + dx, 0.08, z + 0.04, 'cash')
        mb.box(-0.035 + dx, -0.082, z - 0.001, 0.035 + dx, 0.082, z + 0.041, 'cash_band')

def b_health(mb):
    mb.box(-0.20, -0.09, 0.0, 0.20, 0.09, 0.28, 'health_box')
    mb.box(-0.06, -0.02, 0.28, 0.06, 0.02, 0.31, 'trim')
    for y0, y1 in ((-0.094, -0.09), (0.09, 0.094)):
        mb.box(-0.03, y0, 0.07, 0.03, y1, 0.21, 'health_cross')
        mb.box(-0.07, y0, 0.11, 0.07, y1, 0.17, 'health_cross')

def b_armor(mb):
    mb.frustum((0, 0, 0.02), (0, 0, 0.22), 0.17, 0.20, 10, 'armor', sy=0.6)
    mb.frustum((0, 0, 0.22), (0, 0, 0.40), 0.20, 0.17, 10, 'armor', sy=0.62)
    for sx in (-1, 1):
        mb.box(sx * 0.11 - 0.04, -0.07, 0.40, sx * 0.11 + 0.04, 0.07, 0.47, 'armor')
    mb.box(-0.10, 0.115, 0.22, 0.10, 0.13, 0.32, 'trim')

def b_token(mb):
    # coin standing on edge (faces +-Y) with a raised wave crest
    mb.frustum((0, -0.025, 0.25), (0, 0.025, 0.25), 0.25, 0.25, 24, 'token', axis='y')
    mb.frustum((0, -0.035, 0.25), (0, 0.035, 0.25), 0.21, 0.21, 24, 'rim', axis='y', caps=True, cap_mat='token')
    n = 24
    pts = [(-0.15 + 0.30 * t / n, 0.235 + 0.055 * math.sin(t / n * math.pi * 3) + 0.03 * t / n) for t in range(n + 1)]
    for y in (0.039, -0.039):
        for a, b in zip(pts[:-1], pts[1:]):
            q = [(a[0], y, a[1] - 0.022), (b[0], y, b[1] - 0.022), (b[0], y, b[1] + 0.022), (a[0], y, a[1] + 0.022)]
            mb.face(q if y < 0 else q[::-1], 'chrome')

def b_marker(mb):
    n = 32
    for k in range(n):
        a0, a1 = 2 * math.pi * k / n, 2 * math.pi * (k + 1) / n
        p = lambda a, z: (math.cos(a), math.sin(a), z)
        u0, u1 = k / n * 8, (k + 1) / n * 8
        mb.face([p(a0, 0), p(a1, 0), p(a1, 1), p(a0, 1)], 'marker', [(u0, 0), (u1, 0), (u1, 1), (u0, 1)])
        mb.face([p(a1, 0), p(a0, 0), p(a0, 1), p(a1, 1)], 'marker', [(u1, 0), (u0, 0), (u0, 1), (u1, 1)])

def b_arrow(mb):
    # points down (-Z), tip at z=0, 1 m tall
    mb.frustum((0, 0, 0.0), (0, 0, 0.5), 0.0, 0.32, 4, 'arrow', caps=True)
    mb.frustum((0, 0, 0.5), (0, 0, 1.0), 0.13, 0.13, 4, 'arrow')

def b_pistol(mb):
    mb.box(-0.014, -0.03, 0.0, 0.014, 0.17, 0.034, 'gun_metal')       # slide
    mb.box(-0.013, -0.035, -0.105, 0.013, 0.012, 0.004, 'gun_grip')   # grip
    mb.box(-0.004, 0.02, -0.035, 0.004, 0.06, -0.028, 'gun_metal')    # guard
    mb.box(-0.004, 0.056, -0.035, 0.004, 0.062, 0.0, 'gun_metal')
    mb.box(-0.003, -0.02, 0.034, 0.003, -0.012, 0.042, 'gun_metal')

def b_smg(mb):
    mb.box(-0.02, -0.10, 0.0, 0.02, 0.24, 0.055, 'gun_metal')
    mb.frustum((0, 0.24, 0.03), (0, 0.36, 0.03), 0.012, 0.012, 8, 'gun_metal', axis='y')
    mb.box(-0.015, -0.035, -0.11, 0.015, 0.012, 0.004, 'gun_grip')
    mb.box(-0.012, 0.07, -0.17, 0.012, 0.11, 0.004, 'gun_metal')      # magazine
    mb.box(-0.012, -0.26, 0.012, 0.012, -0.10, 0.04, 'gun_metal')     # stock
    mb.box(-0.014, -0.28, -0.05, 0.014, -0.25, 0.05, 'gun_metal')

def b_shotgun(mb):
    mb.frustum((0, 0.0, 0.03), (0, 0.62, 0.03), 0.016, 0.014, 8, 'gun_metal', axis='y')
    mb.frustum((0, 0.10, 0.0), (0, 0.50, 0.0), 0.014, 0.014, 8, 'gun_metal', axis='y')
    mb.box(-0.022, 0.18, -0.03, 0.022, 0.36, 0.012, 'gun_grip')       # pump
    mb.box(-0.02, -0.06, -0.02, 0.02, 0.12, 0.052, 'gun_metal')       # receiver
    mb.box(-0.014, -0.05, -0.09, 0.014, -0.012, -0.015, 'gun_grip')
    mb.box(-0.016, -0.34, -0.07, 0.016, -0.06, 0.03, 'gun_grip')      # stock

PROPS = [('prop_cash', b_cash), ('prop_health', b_health), ('prop_armor', b_armor), ('prop_token', b_token),
         ('prop_marker', b_marker), ('prop_arrow', b_arrow), ('wpn_pistol', b_pistol), ('wpn_smg', b_smg), ('wpn_shotgun', b_shotgun)]

def build_all(report):
    x = 0.0
    for i, n in enumerate(PEDS):
        r = build_ped(n); export_fbx(r); report.append((n, tri_count(r))); stash(r, (-1.0 * i, 0, 0))
    r = build_signal(); export_fbx(r); report.append(('prop_signal', tri_count(r))); stash(r, (1.5, 0, 0))
    x = 3.0
    for name, fn in PROPS:
        r = make_root(name)
        mb = MB(); fn(mb)
        mb.to_object('mesh', r, smooth=35, weld=(name != 'prop_marker'), recalc=(name not in ('prop_marker', 'prop_token')))
        export_fbx(r); report.append((name, tri_count(r))); stash(r, (x, 0, 0)); x += 1.5 if name != 'prop_marker' else 3.0
