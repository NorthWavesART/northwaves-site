"""Builds the car models for the driving simulator: the player's car (body, cabin, moving parts) and the traffic cars.
Metres. x = right, y = up, forward = -z, origin on the ground between the axles. Run with a Python that has bpy/mathutils:
    python build_car.py ../assets/cars.js"""
import sys, math, json, base64
import numpy as np
import bpy  # makes mathutils importable
from mathutils.bvhtree import BVHTree
from mathutils import Vector

rng = np.random.default_rng(7)

# ------------------------------------------------------------------ mesh collection
class Bag:
    """ref/way: open sheets are turned to face away from (way 1) or towards (way -1) the reference point; closed shapes face outwards"""
    def __init__(s, ref=(0, .6, 0), way=1): s.parts = {}; s.ref = np.array(ref, float); s.way = way
    def add(s, mat, V, F, raw=False):
        V = np.asarray(V, float); F = [tuple(f) for f in F]
        if not raw:
            T = tri(F); P = V[T]; n = np.cross(P[:, 1] - P[:, 0], P[:, 2] - P[:, 0]) / 2; area = np.linalg.norm(n, axis=1).sum(); E = {}; net = np.linalg.norm(n.sum(0))
            sheet = net > .12 * area; c = P.mean(1); r = s.ref if sheet else V.mean(0); q = (n * (c - r)).sum() * (s.way if sheet else 1)
            if q < -1e-4 * area * np.ptp(V, axis=0).max(): F = [tuple(reversed(f)) for f in F]
        P = s.parts.setdefault(mat, [[], [], 0]); P[0].append(V); P[1] += [tuple(i + P[2] for i in f) for f in F]; P[2] += len(V)

def tri(F):
    o = []
    for f in F:
        for i in range(1, len(f) - 1): o.append((f[0], f[i], f[i + 1]))
    return np.array(o, int)

def mirror(V, F): V = np.array(V, float); V[:, 0] *= -1; return V, [tuple(reversed(f)) for f in F]
def rot(ax, a):
    c, s = math.cos(a), math.sin(a)
    return np.array({'x': [[1, 0, 0], [0, c, -s], [0, s, c]], 'y': [[c, 0, s], [0, 1, 0], [-s, 0, c]], 'z': [[c, -s, 0], [s, c, 0], [0, 0, 1]]}[ax])

def grid(fn, us, vs, closed_u=False, flip=False, keep=None):
    V = [fn(u, v) for u in us for v in vs]; nu, nv = len(us), len(vs); F = []
    for i in range(nu if closed_u else nu - 1):
        for j in range(nv - 1):
            if keep and not keep((us[i] + us[(i + 1) % nu]) / 2, (vs[j] + vs[j + 1]) / 2): continue
            a, b = i * nv + j, ((i + 1) % nu) * nv + j; q = (a, b, b + 1, a + 1); F.append(tuple(reversed(q)) if flip else q)
    return np.array(V, float), F

def rbox(size, r=.01, seg=3, center=(0, 0, 0), R=None, puff=0, taper=None):
    """box with rounded edges; puff swells the faces (upholstery)"""
    hx, hy, hz = [q / 2 for q in size]; r = min(r, hx * .999, hy * .999, hz * .999); V, F = [], []
    def axis(h):
        a = [-h + r - r * math.cos(k / seg * math.pi / 2) for k in range(seg)]; mid = [-h + r + (2 * h - 2 * r) * k / 4 for k in range(5)] if puff else [-h + r, h - r]
        return [math.tan((k / seg - 1) * math.pi / 4) for k in range(seg)], mid
    n = seg * 2 + (5 if puff else 2)
    def coord(h, k):
        m = 5 if puff else 2
        if k < seg: return -(h - r), math.tan((k / seg - 1) * math.pi / 4)
        if k >= seg + m: return h - r, math.tan((k - seg - m + 1) / seg * math.pi / 4)
        return -(h - r) + 2 * (h - r) * (k - seg) / (m - 1), 0.
    for ax in range(3):
        for sg in (-1, 1):
            a1, a2 = (ax + 1) % 3, (ax + 2) % 3; H = [hx, hy, hz]; b = len(V)
            for i in range(n):
                for j in range(n):
                    c1, d1 = coord(H[a1], i); c2, d2 = coord(H[a2], j); p = np.zeros(3); d = np.zeros(3); p[ax] = sg * (H[ax] - r); p[a1] = c1; p[a2] = c2; d[ax] = sg; d[a1] = d1; d[a2] = d2; d /= np.linalg.norm(d); q = p + d * r
                    if puff: e = max(0, 1 - (c1 / H[a1]) ** 2) * max(0, 1 - (c2 / H[a2]) ** 2); q[ax] += sg * puff * e
                    if taper: q = taper(q)
                    V.append(q)
            for i in range(n - 1):
                for j in range(n - 1):
                    q = (b + i * n + j, b + (i + 1) * n + j, b + (i + 1) * n + j + 1, b + i * n + j + 1); F.append(q if sg > 0 else tuple(reversed(q)))
    V = np.array(V)
    if R is not None: V = V @ np.asarray(R).T
    return V + np.array(center), F

def box(size, center=(0, 0, 0), R=None):
    V = np.array([[x, y, z] for x in (-.5, .5) for y in (-.5, .5) for z in (-.5, .5)]) * np.array(size); F = [(0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)]
    return (V if R is None else V @ np.asarray(R).T) + np.array(center), F

def spline(P, n, closed=False):
    P = np.array(P, float); m = len(P); out = []
    for k in range(n):
        t = k / (n if closed else n - 1) * (m if closed else m - 1); i = min(int(t), m - 1 if closed else m - 2); f = t - i
        g = (lambda j: P[j % m]) if closed else (lambda j: P[min(max(j, 0), m - 1)] if 0 <= j < m else (2 * P[0] - P[1] if j < 0 else 2 * P[-1] - P[-2]))
        a, b, c, d = g(i - 1), g(i), g(i + 1), g(i + 2); out.append(.5 * ((2 * b) + (c - a) * f + (2 * a - 5 * b + 4 * c - d) * f * f + (3 * b - 3 * c + d - a) * f ** 3))
    return np.array(out)

def tube(path, r, seg=8, squash=1., up=(0, 1, 0), closed=False, cap=True):
    P = np.array(path, float); n = len(P); r = np.broadcast_to(np.array(r, float), (n,)); V, F = [], []; upv = np.array(up, float)
    for i in range(n):
        t = P[(i + 1) % n] - P[i - 1] if closed else P[min(i + 1, n - 1)] - P[max(i - 1, 0)]; t = t / np.linalg.norm(t); a = np.cross(upv, t); a = a / max(np.linalg.norm(a), 1e-6); b = np.cross(t, a)
        for k in range(seg): an = k * 2 * math.pi / seg; V.append(P[i] + r[i] * (math.cos(an) * a + math.sin(an) * b * squash))
    for i in range(n if closed else n - 1):
        for k in range(seg): F.append((i * seg + k, i * seg + (k + 1) % seg, ((i + 1) % n) * seg + (k + 1) % seg, ((i + 1) % n) * seg + k))
    if cap and not closed: F += [tuple(reversed(range(seg))), tuple(range((n - 1) * seg, n * seg))]
    return np.array(V), F

def lathe(prof, seg=40, axis='x', a0=0, a1=2 * math.pi):
    full = abs(a1 - a0 - 2 * math.pi) < 1e-6; us = [a0 + (a1 - a0) * k / seg for k in range(seg + (0 if full else 1))]
    def f(u, v): x, r = prof[v]; return (x, r * math.sin(u), r * math.cos(u)) if axis == 'x' else (r * math.cos(u), r * math.sin(u), x) if axis == 'z' else (r * math.cos(u), x, -r * math.sin(u))
    return grid(f, us, list(range(len(prof))), closed_u=full)

def cyl(c, r, h, axis='y', seg=20, r2=None, bev=.0015):
    r2 = r if r2 is None else r2; V, F = lathe([(0, 1e-4), (0, r - bev), (bev, r), (h - bev, r2), (h, r2 - bev), (h, 1e-4)], seg, axis); return V + np.array(c), F

def ss(a, b, x): t = min(1, max(0, (x - a) / (b - a))); return t * t * (3 - 2 * t)
def lerp(a, b, t): return a + (b - a) * t
def curve(pts):
    X = [p[0] for p in pts]; S = np.array(pts, float); n = len(X)
    d = [(S[min(i + 1, n - 1), 1] - S[max(i - 1, 0), 1]) / (S[min(i + 1, n - 1), 0] - S[max(i - 1, 0), 0]) for i in range(n)]
    def f(x):
        if x <= X[0]: return pts[0][1]
        if x >= X[-1]: return pts[-1][1]
        i = max(k for k in range(n - 1) if X[k] <= x); h = X[i + 1] - X[i]; t = (x - X[i]) / h
        return (2 * t ** 3 - 3 * t * t + 1) * pts[i][1] + (t ** 3 - 2 * t * t + t) * h * d[i] + (-2 * t ** 3 + 3 * t * t) * pts[i + 1][1] + (t ** 3 - t * t) * h * d[i + 1]
    return f

# ------------------------------------------------------------------ car bodies
BASE = dict(L0=-2.30, L1=2.30, wf=-1.40, wr=1.40, wr_=.335, hw=.915, sill=.20,
    shoulder=[(-2.30, .66), (-2.0, .76), (-1.5, .865), (-1.0, .935), (-.4, .965), (.6, .985), (1.4, 1.02), (2.0, 1.03), (2.30, .99)],
    ws=[-1.04, .955, -.24, 1.405], rg=[1.02, 1.375, 1.66, 1.075], roof=1.445, rx=.565, belt=[-.80, 1.42], rail=[-.17, .98], pil=[.30, 1.02], van=False)
def variant(**k): d = dict(BASE); d.update(k); return d
TYPES = {
    'sedan': variant(),
    'hatch': variant(L0=-2.02, L1=1.98, wf=-1.27, wr=1.27, wr_=.32, hw=.875, shoulder=[(-2.02, .69), (-1.75, .79), (-1.3, .90), (-.85, .97), (0, .995), (.9, 1.03), (1.6, 1.07), (1.98, 1.02)], ws=[-.96, .985, -.26, 1.46], rg=[1.42, 1.44, 1.86, 1.09], roof=1.50, rx=.56, belt=[-.74, 1.62], rail=[-.19, 1.36], pil=[.24, .98]),
    'wagon': variant(L1=2.36, rg=[1.84, 1.41, 2.18, 1.08], belt=[-.80, 1.98], rail=[-.17, 1.76], pil=[.30, 1.08]),
    'suv': variant(L0=-2.26, L1=2.24, wr_=.37, hw=.945, sill=.28, shoulder=[(-2.26, .82), (-1.95, .94), (-1.4, 1.04), (-.95, 1.09), (0, 1.11), (1.0, 1.14), (1.8, 1.16), (2.24, 1.10)], ws=[-1.02, 1.10, -.32, 1.60], rg=[1.66, 1.59, 2.04, 1.20], roof=1.665, rx=.60, belt=[-.80, 1.84], rail=[-.24, 1.60], pil=[.28, 1.04]),
    'van': variant(L0=-2.62, L1=2.62, wf=-1.72, wr=1.58, wr_=.345, hw=.985, sill=.27, shoulder=[(-2.62, .86), (-2.35, 1.0), (-2.0, 1.12), (-1.5, 1.2), (0, 1.22), (2.62, 1.22)], ws=[-1.88, 1.17, -1.02, 1.93], rg=[2.50, 1.98, 2.585, 1.28], roof=2.03, rx=.83, belt=[-1.62, 2.36], rail=[-.95, 2.455], pil=[-.42, 2.2], van=True),
}

def body(P, bag, hero=False, low=False):
    L0, L1, hw = P['L0'], P['L1'], P['hw']; sh = curve(P['shoulder']); T = P['ws']; G = P['rg']; q = 2 if hero else .34 if low else 1; Q = lambda n: max(4, int(n * q))
    plan = spline([(0, L0), (.46, L0 + .025), (.72 * hw / .915, L0 + .14), (hw - .055, L0 + .40), (hw - .008, L0 + .95), (hw, -.4), (hw, .7), (hw - .012, L1 - .85), (hw - .06, L1 - .33), (.74 * hw / .915, L1 - .11), (.46, L1 - .02), (0, L1)], 121 if hero else 25 if low else 61); N = len(plan) - 1
    def outline(s): i = min(int(s * N), N - 1); return plan[i] + (plan[i + 1] - plan[i]) * (s * N - i)
    def nrm(s): a, b = outline(max(0, s - .01)), outline(min(1, s + .01)); t = b - a; t = t / np.linalg.norm(t); return np.array([t[1], -t[0]]) if t[1] > 0 or True else t
    prof = curve([(0, .075), (.10, .022), (.28, .004), (.50, 0), (.70, .012), (.84, .010), (.93, .030), (1, .085)]); front = curve([(0, .10), (.12, .02), (.30, 0), (.48, .012), (.66, .035), (.84, .075), (1, .17)]); rear = curve([(0, .09), (.14, .015), (.35, 0), (.55, .02), (.75, .015), (.90, .03), (1, .09)])
    def S(s, v):
        x, z = outline(s); n = nrm(s); fr = ss(.24, .05, s); rr = ss(.80, .94, s); side = 1 - fr - rr
        y0 = P['sill'] + .05 * fr + .10 * rr; ys = sh(z); y = lerp(y0, ys, v); inset = prof(v) * side + front(v) * fr + rear(v) * rr
        inset += (.013 * math.exp(-((v - .44) / .17) ** 2) - .013 * math.exp(-((v - .80) / .045) ** 2)) * side
        return np.array([max(0, x - n[0] * inset) if s > 0 and s < 1 else 0, y, z - n[1] * inset])
    A = [(P['wf'], P['wr_'] + .012, P['wr_'] + .045), (P['wr'], P['wr_'] + .012, P['wr_'] + .045)]
    us = np.linspace(0, 1, Q(110) + 1); vs = sorted(set(np.round(np.linspace(0, 1, (9 if low else Q(18)) + 1), 4)))
    V, F = grid(S, us, vs); nv = len(vs); lampF = (.085, .215, .70, .90); lampR = (.845, .965, .74, .92) if not P['van'] else (.80, .85, .35, .95)
    for z0, y0, r in A: # wheel arches: drop what is inside the circle, pull the edge onto it
        d = np.hypot(V[:, 2] - z0, V[:, 1] - y0); far = V[:, 0] > .4; ins = (d < r) & far; keepF = []
        for f in F:
            if all(ins[i] for i in f): continue
            keepF.append(f)
        edge = set(i for f in keepF for i in f if ins[i])
        for i in edge: k = r / max(d[i], 1e-6); V[i, 2] = z0 + (V[i, 2] - z0) * k; V[i, 1] = y0 + (V[i, 1] - y0) * k
        F = keepF
    byM = {}
    for f in F:
        i, j = f[0] // nv, f[0] % nv; s = (us[i] + us[min(i + 1, len(us) - 1)]) / 2; v = (vs[j] + vs[min(j + 1, nv - 1)]) / 2; m = 'paint'
        if v < .10 and True: m = 'trim'
        if lampF[0] < s < lampF[1] and lampF[2] < v < lampF[3]: m = 'headlamp'
        elif lampR[0] < s < lampR[1] and lampR[2] < v < lampR[3]: m = 'taillamp'
        elif s < .075 and .46 < v < .72: m = 'grille'
        elif s < .13 and .12 < v < .34: m = 'grille'
        elif s > .90 and v < .24: m = 'trim'
        byM.setdefault(m, []).append(f)
    for m, fs in byM.items():
        used = sorted(set(i for f in fs for i in f)); mp = {k: n for n, k in enumerate(used)}; W = V[used]; G2 = [tuple(mp[i] for i in reversed(f)) for f in fs]
        bag.add(m, W, G2); bag.add(m, *mirror(W, G2))
    # hood and boot lid: rows between the two shoulders
    def deck(s0, s1, crown, n, lim=None):
        us2 = np.linspace(s0, s1, n); ts = np.linspace(-1, 1, 25 if hero else 5 if low else 13)
        def f(s, t): p = S(s, 1.0); w = p[0]; k = 1 - abs(t) ** 2.6; return (w * t, p[1] + crown(s) * k, p[2] + (0 if lim is None else lim(s) * (1 - t * t)))
        return grid(f, us2, ts)
    zs = lambda z: min(us, key=lambda s: abs(outline(s)[1] - z) + (0 if .02 < s < .98 else 9)); scow = zs(T[0] + .19); sboot = zs(G[2] - .12)
    V, F = deck(0.0, scow, lambda s: .040 * ss(.03, .24, s), Q(30), lambda s: -.0 - .12 * ss(scow - .10, scow, s)); bag.add('paint', V, F)
    if not P['van'] and L1 - G[2] > .2: V, F = deck(sboot, 1.0, lambda s: .035 * ss(1, .9, s), Q(16), lambda s: .09 * ss(sboot + .05, sboot, s)); bag.add('paint', V, F)
    else: V, F = deck(zs(G[2] - .05), 1.0, lambda s: .01, 8); bag.add('paint', V, F)
    # glasshouse from shared curves
    rx = P['rx']; bx = hw - .105
    wb = lambda t: np.array([t * (bx - .055), T[1] - .012 * t * t, T[0] + .20 * t ** 2.2]); wt = lambda t: np.array([t * (rx - .02), T[3] - .022 * t * t, T[2] + .06 * t * t])
    gt = lambda t: np.array([t * (rx - .03), G[1] - .02 * t * t, G[0] - .03 * t * t]); vn = P['van']; gb = lambda t: np.array([t * (bx - (.05 if vn else .10)), G[3] - .01 * t * t, G[2] - (.10 * t ** 6 if vn else .13 * t ** 2.2)])
    z0, z1 = P['belt']; r0, r1 = P['rail']
    side_b = lambda z: np.array([S(zs(z), 1.0)[0] - .004, sh(z) + .004, z])
    yr = curve([(T[2], T[3] - .03), (r0 + .3, P['roof'] - .062), ((r0 + r1) / 2, P['roof'] - .058), (r1, G[1] - .028)])
    def rail(z): t = (z - r0) / (r1 - r0); return np.array([rx + .018 - .02 * abs(2 * t - 1) ** 3, yr(z), z])
    def ruled(a, b, bow): return lambda u, v: a(u) * (1 - v) + b(u) * v + bow * math.sin(math.pi * v)
    n1 = 25 if hero else 7 if low else 13; ts = np.linspace(-1, 1, n1); vv = np.linspace(0, 1, 13 if hero else 3 if low else 6); ab = lambda f: (lambda t: f(abs(t)) * np.array([1 if t >= 0 else -1, 1, 1]))
    V, F = grid(ruled(ab(wb), ab(wt), np.array([0, .012, -.012])), ts, vv, flip=True); bag.add('windshield' if hero else 'glass', V, F)
    V, F = grid(ruled(ab(gb), ab(gt), np.array([0, .012, .012])), ts, vv); bag.add('glass' if not P['van'] else 'paint', V, F)
    def roof(t, u): # u front to back
        a, b = ab(wt)(t), ab(gt)(t); p = a * (1 - u) + b * u; edge = rail(lerp(r0, r1, u)); w = lerp(lerp(wt(1)[0], gt(1)[0], u), edge[0] - .012, math.sin(math.pi * u) ** .5); y = lerp(a[1], b[1], u) + (P['roof'] - lerp(T[3], G[1], u)) * math.sin(math.pi * u) ** .7 * 1.0 - .035 * abs(t) ** 3 * math.sin(math.pi * u); return (w * t, y, p[2])
    V, F = grid(roof, ts, np.linspace(0, 1, 25 if hero else 5 if low else 11)); bag.add('roof' if hero else 'paint', V, F)
    def sg(u, v): z = lerp(z0, z1, u); zt = lerp(r0, r1, u); p = side_b(z) * (1 - v) + rail(zt) * v; p[0] += .022 * math.sin(math.pi * v); return p
    pb = [(P['pil'][0] - z0) / (z1 - z0), (P['pil'][1] - z0) / (z1 - z0)]; us3 = sorted(set(np.round(np.concatenate([np.linspace(0, 1, 41 if hero else 7 if low else 21), [pb[0] - .022, pb[0] + .022, pb[1] - .02, pb[1] + .02]]), 4)))
    for mat, kf in (('glass', lambda u, v: not (abs(u - pb[0]) < .022 or abs(u - pb[1]) < .02) and (not P['van'] or u < pb[0])), ('trim', lambda u, v: (abs(u - pb[0]) < .022 or abs(u - pb[1]) < .02) and (not P['van'] or u < pb[0])), ('paint', lambda u, v: P['van'] and u >= pb[0])):
        V, F = grid(sg, us3, np.linspace(0, 1, 9 if hero else 3 if low else 5), keep=kf, flip=True)
        if F: bag.add(mat, V, F); bag.add(mat, *mirror(V, F))
    vp = np.linspace(0, 1, 4 if low else 13); ap = lambda u, v: (wb(1) * (1 - v) + wt(1) * v) * (1 - u) + sg(0, v) * u + np.array([.012, .004, -.006]) * math.sin(math.pi * u); V, F = grid(ap, np.linspace(0, 1, 5), vp, flip=True); bag.add('pillar' if hero else 'paint', V, F); bag.add('pillar' if hero else 'paint', *mirror(V, F))
    cp = lambda u, v: sg(1, v) * (1 - u) + (gb(1) * (1 - v) + gt(1) * v) * u + np.array([.012, .0, .012]) * math.sin(math.pi * u); V, F = grid(cp, np.linspace(0, 1, 6), vp, flip=True); bag.add('paint', V, F); bag.add('paint', *mirror(V, F))
    rl = lambda u, v: rail(lerp(r0, r1, v)) * (1 - u) + np.array(roof(1, v)) * u + np.array([0, .008, 0]) * math.sin(math.pi * u); V, F = grid(rl, np.linspace(0, 1, 3 if low else 4), np.linspace(0, 1, 6 if low else 21), flip=True); bag.add('paint', V, F); bag.add('paint', *mirror(V, F))
    # strips that lie on the surface: panel gaps, chrome, lamp signatures
    def strip(pts, w, mat, lift=.0012, fn=None, both=True):
        if low and mat not in ('drl', 'tailline', 'indF', 'indR'): return
        P3 = np.array(pts[::3] if low else pts); V, F = [], []; n = len(P3)
        for i in range(n):
            t = P3[min(i + 1, n - 1)] - P3[max(i - 1, 0)]; t /= max(np.linalg.norm(t), 1e-9); out = np.array([P3[i][0], 0, (P3[i][2]) * .12]); out[1] = .15; out /= np.linalg.norm(out); sdw = np.cross(out, t); sdw /= max(np.linalg.norm(sdw), 1e-9); V += [P3[i] + sdw * w / 2 + out * lift, P3[i] - sdw * w / 2 + out * lift]
        for i in range(n - 1): F.append((2 * i, 2 * i + 1, 2 * i + 3, 2 * i + 2))
        F += [tuple(reversed(f)) for f in F]; bag.add(mat, V, F)
        if both: bag.add(mat, *mirror(V, F))
    sz = lambda z, v: S(zs2(z), v)
    def zs2(z):
        lo, hi = .16, .86
        for _ in range(30):
            m = (lo + hi) / 2
            if outline(m)[1] < z: lo = m
            else: hi = m
        return lo
    dz = [z0 + .10, P['pil'][0], P['wr'] - P['wr_'] - .10 if not P['van'] else P['pil'][0] + 1.1]; g = .005 if hero else .008
    for z in dz: strip([sz(z - .05 * (1 - v) * (z == dz[2]), v) for v in np.linspace(.12, .995, 16)], g, 'gap')
    strip([sz(z, .12) for z in np.linspace(dz[0], dz[2], 20)], g, 'gap'); strip([S(s, 1.0) + np.array([-.012, .002, 0]) for s in np.linspace(.09, scow, 24)], g, 'gap', .003)
    strip([side_b(z) + np.array([.004, .002, 0]) for z in np.linspace(z0, z1, 26)], .012, 'chrome', .002)
    for z in () if low else (dz[1] - .16, dz[2] - .10): # handles
        p = sz(z, .80); V, F = rbox((.022, .024, .15), .009, 2, p + np.array([.012, 0, 0])); bag.add('paint', V, F); bag.add('paint', *mirror(V, F))
    strip([S(s, lampF[3] - .02) for s in np.linspace(lampF[0] + .008, lampF[1] - .008, 14)], .014, 'drl', .004); strip([S(s, (lampR[2] + lampR[3]) / 2) for s in np.linspace(lampR[0] + .008, lampR[1] - .006, 14)], .016, 'tailline', .004)
    strip([S(lampF[1] - .004, v) for v in np.linspace(lampF[2] + .02, lampF[3] - .03, 5)], .02, 'indF', .004); strip([S(lampR[0] + .006, v) for v in np.linspace(lampR[2] + .02, lampR[3] - .02, 5)], .02, 'indR', .004)
    for y in ((.52, .56, .60, .64, .68) if hero else (.55, .63)): strip([S(s, y) for s in np.linspace(.002, .07, 10)], .006, 'chrome', .004)
    for k in range(0 if low else 2): # projector lenses
        p = S(.115 + k * .045, .78); V, F = cyl((0, 0, 0), .030, .012, 'z', 16); V = V + p + np.array([.0, 0, -.016]); bag.add('lens', V, F); bag.add('lens', *mirror(V, F))
    for e, mat in ((-1, 'plate'), (1, 'plate')):
        p = S(0 if e < 0 else 1, .40 if e < 0 else .52); V, F = box((.50, .11, .008), (0, p[1], p[2] + e * .012)); bag.add(mat, V, F)
    if hero or True: # mirrors
        c = np.array([bx + .10, sh(z0 + .10) + .085, z0 + .06]); V, F = rbox((.20, .125, .085), .035, 4 if hero else 1 if low else 2, c, taper=None); V[:, 2] -= np.where(V[:, 2] < c[2], .3 * np.abs(V[:, 0] - c[0]), 0); V = (V - c) @ rot('y', -.24).T + c; bag.add('paint', V, F); bag.add('paint', *mirror(V, F)); V, F = box((.07, .035, .05), c + np.array([-.115, -.045, 0])); bag.add('trim', V, F); bag.add('trim', *mirror(V, F))
        if hero: P['mir'] = c.tolist()
    for z, y, r in A: # wheel housings
        for w0, w1 in ((.50, hw - .03),):
            V, F = lathe([(w0, 1e-3), (w0, r - .004), (w1, r - .002)], 8 if low else 24, 'x', -.35, math.pi + .35); V[:, 1] += y; V[:, 2] += z; F = [tuple(reversed(f)) for f in F] + F; bag.add('trim', V, F); bag.add('trim', *mirror(V, F))
    V, F = rbox((2 * hw - .30, .10, L1 - L0 - .5), .04, 1, (0, P['sill'] + .03, (L0 + L1) / 2)); bag.add('trim', V, F)
    if not hero: V, F = rbox((2 * hw - .34, .45, z1 - z0 + .1), .05, 1, (0, P['sill'] + .30, (z0 + z1) / 2)); bag.add('seatdark', V, F)
    if not hero and not P['van']:
        for x in (-.36, .36):
            for z in ((r0 + .42), (r0 + 1.18)): V, F = box((.46, .62, .14), (x, sh(0) - .08, z)) if low else rbox((.46, .62, .14), .05, 2, (x, sh(0) - .08, z)); bag.add('seatdark', V, F); V, F = box((.25, .17, .09), (x, sh(0) + .29, z + .02)) if low else rbox((.25, .17, .09), .04, 2, (x, sh(0) + .29, z + .02)); bag.add('seatdark', V, F)
        V, F = rbox((1.3, .12, .3), .04, 1, (0, sh(-.8) - .06, T[0] + .42)); bag.add('seatdark', V, F)
    for x in (-.45, .45): V, F = cyl((x, P['sill'] + .055, L1 - .22), .034, .10, 'z', 5 if low else 14); bag.add('chrome', V, F)
    return S, dict(wb=wb, wt=wt, gt=gt, gb=gb, sg=sg, roof=roof, rail=rail, side_b=side_b, sh=sh, bx=bx)

def wheel(bag, R=.335, W=.225, hero=True, low=False):
    if low:
        r = R * .72; V, F = lathe([(-W / 2, r), (-W / 2, R - .01), (W / 2, R - .01), (W / 2, r)], 14); bag.add('tyre', V, F)
        for i in range(5): a = i * 2 * math.pi / 5; V, F = box((.02, r * .98, .055), (W / 2 - .03, r * .49 * math.cos(a), r * .49 * math.sin(a)), rot('x', a)); bag.add('rim', V, F)
        V, F = lathe([(W / 2 - .05, r), (W / 2 - .06, .01)], 14); bag.add('tyre', V, F); return
    r = R * .70; k = R / .335; seg = 48 if hero else 26
    pr = [(-W / 2 + .02, r), (-W / 2 + .002, r + .012), (-W / 2, r + .045 * k), (-W / 2 + .008, R - .022), (-W / 2 + .028, R - .004), (-W * .2, R), (-W * .2 + .004, R - .007), (-W * .2 + .010, R - .007), (-W * .2 + .014, R), (-.007, R), (-.004, R - .007), (.004, R - .007), (.007, R), (W * .2 - .014, R), (W * .2 - .010, R - .007), (W * .2 - .004, R - .007), (W * .2, R), (W / 2 - .028, R - .004), (W / 2 - .008, R - .022), (W / 2, r + .045 * k), (W / 2 - .002, r + .012), (W / 2 - .02, r)]
    if not hero: pr = [pr[i] for i in (0, 2, 3, 4, 17, 18, 19, 21)]
    V, F = lathe(pr, seg); bag.add('tyre', V, F)
    rp = [(W / 2 - .018, r + .006), (W / 2 - .008, r + .002), (W / 2 - .012, r - .012), (W / 2 - .035, r - .020), (-W / 2 + .02, r - .024), (-W / 2 + .02, r)]; V, F = lathe(rp, seg); bag.add('rim', V, F, True); bag.add('rim', V, [tuple(reversed(f)) for f in F], True)
    n = 5; x0 = W / 2 - .022
    for i in range(n):
        for off in (-.17, .17):
            a = i * 2 * math.pi / n + off; a2 = i * 2 * math.pi / n + off * 2.05; p0 = np.array([x0 - .018, .045 * math.sin(a), .045 * math.cos(a)]); p1 = np.array([x0, (r - .010) * math.sin(a2), (r - .010) * math.cos(a2)]); d = p1 - p0
            path = [p0 + d * t + np.array([.006 * math.sin(math.pi * t), 0, 0]) for t in np.linspace(0, 1, 5)]; V, F = tube(path, [.017, .015, .014, .014, .017], 6, .9, up=(1, 0, 0)); bag.add('rim', V, F)
    V, F = lathe([(x0 - .05, .062), (x0 - .012, .060), (x0 - .004, .050), (x0 - .002, .032), (x0 + .002, .030), (x0 + .002, 1e-3)], 24); bag.add('rim', V, F)
    for i in range(5): a = (i + .5) * 2 * math.pi / 5; V, F = cyl((x0 - .012, .044 * math.sin(a), .044 * math.cos(a)), .007, .012, 'x', 6); bag.add('chrome', V, F)
    V, F = lathe([(.02, .06), (.02, r - .045), (.022, r - .043), (.044, r - .043), (.046, r - .045), (.046, .06)], seg); bag.add('disc', V, F)

# ------------------------------------------------------------------ cabin
def cabin(P, H):
    st = {k: Bag((0, 1.0, .25), -1) for k in ('cabin', 'wheel', 'stalkL', 'stalkR', 'mirror', 'needle', 'pedG', 'pedB', 'shifter')}; b = st['cabin']; both = lambda m, V, F: (b.add(m, V, F), b.add(m, *mirror(V, F)))
    # --- dashboard: one skin lofted across the car
    def dprof(x):
        a = abs(x) / .74; dr = math.exp(-((x + .37) / .21) ** 4); ps = ss(.10, .30, x) * ss(.74, .5, x); w = wbz(min(1, a))
        P2 = [(w[2] + .012, w[1] - .018), (-.80 + .06 * a * a, .957), (-.66, .952), (-.55, .944 + .003 * dr), (-.500, .938 + .003 * dr), (-.474, .926 + .002 * dr), (-.462, .905), (-.466, .872), (-.470, .862), (-.486, .858), (-.488, .815), (-.472, .811), (-.462, .800), (-.458 + .018 * ps, .74), (-.468 + .015 * ps, .68), (-.50, .625), (-.55, .60), (-.70, .59)]
        k = ss(.80, 1.0, a) * .05; return [(z - k * .3 if i > 3 else z, y - (k * .25 if i > 1 else 0)) for i, (z, y) in enumerate(P2)]
    wbz = lambda a: H['wb'](a)
    xs = np.linspace(-.745, .745, 75); prs = [dprof(x) for x in xs]; m = len(prs[0])
    def dash(u, v): return (xs[u], prs[u][v][1], prs[u][v][0])
    fine = np.linspace(0, 6, 25); 
    def dsm(u, t): i = min(int(t), m - 2); f = t - i; p = np.array(prs[u]); g = lambda j: p[min(max(j, 0), m - 1)]; a, c, d, e = g(i - 1), g(i), g(i + 1), g(i + 2); q = .5 * ((2 * c) + (d - a) * f + (2 * a - 5 * c + 4 * d - e) * f * f + (3 * c - 3 * d + e - a) * f ** 3); return (xs[u], q[1], q[0])
    V, F = grid(dsm, range(len(xs)), np.linspace(0, 7, 36)); b.add('soft', V, F)
    V, F = grid(dash, range(len(xs)), [7, 8, 9]); b.add('gloss', V, F); V, F = grid(dash, range(len(xs)), [9, 10]); b.add('gloss', V, F); V, F = grid(dash, range(len(xs)), [10, 11, 12]); b.add('gloss', V, F)
    V, F = grid(dsm, range(len(xs)), np.linspace(12, m - 1, 26)); b.add('plastic', V, F)
    for y, z, w, mt in ((.8625, -.4685, .004, 'metal'), (.8115, -.4705, .004, 'metal')): V, F = tube([(x, y - .05 * .25 * ss(.80, 1.0, abs(x) / .74), z - .015 * ss(.8, 1, abs(x) / .74)) for x in np.linspace(-.735, .735, 60)], w * .55, 6); b.add(mt, V, F)
    for x in np.arange(-.70, .70, .0075): # stitching along the pad edge
        if -.60 < x < -.14: continue
        V, F = box((.0048, .0011, .0011), (x, .9335 - .0125 * ss(.8, 1, abs(x) / .74), -.4778 - .015 * ss(.8, 1, abs(x) / .74))); b.add('stitch', V, F)
    # vents: recessed slats
    for x0, x1 in ((-.70, -.585), (-.115, .022), (.028, .165), (.585, .70)):
        for k in range(5): y = .8215 + k * .0078; V, F = rbox((x1 - x0 - .008, .0022, .020), .001, 1, ((x0 + x1) / 2, y, -.478), rot('x', .35)); b.add('plastic', V, F)
        for x in np.linspace(x0 + .02, x1 - .02, 5): V, F = rbox((.0016, .040, .010), .0007, 1, (x, .837, -.486)); b.add('plastic', V, F)
        V, F = rbox((.014, .007, .010), .002, 2, ((x0 + x1) / 2, .837, -.466)); b.add('metal', V, F)
        P4 = [(x0, .816), (x1, .816), (x1, .858), (x0, .858)]; loop = spline([(x0 + .006, .8165), (x1 - .006, .8165), (x1, .822), (x1, .852), (x1 - .006, .8575), (x0 + .006, .8575), (x0, .852), (x0, .822)], 40, True); V, F = tube([(p[0], p[1], -.4655) for p in loop], .0022, 6, closed=True, up=(0, 0, 1)); b.add('metal', V, F)
    # climate panel and buttons under the vents
    V, F = rbox((.285, .036, .018), .004, 3, (.025, .776, -.452), rot('x', -.06)); b.add('gloss', V, F)
    for x in (-.093, .143): V, F = cyl((0, 0, 0), .0165, .018, 'z', 32, .0150); b.add('knob', V + np.array([x, .776, -.443]), F); V, F = lathe([(.0, .0168), (.004, .0172), (.008, .0166)], 32, 'z'); b.add('metal', V + np.array([x, .776, -.443]), F)
    for k in range(8): V, F = rbox((.0185, .0155, .006), .0018, 2, (-.055 + k * .0229, .7755, -.4405), rot('x', -.06)); b.add('hazard' if k == 4 else 'button', V, F)
    V, F = rbox((.31, .165, .006), .004, 2, (.44, .715, -.446), rot('x', .10)); b.add('plastic', V, F); V, F = rbox((.09, .014, .010), .004, 2, (.44, .79, -.444)); b.add('metal', V, F) # glovebox
    V, F = cyl((-.175, .776, -.450), .0155, .010, 'z', 32); b.add('gloss', V, F); V, F = lathe([(0, .0155), (.010, .0158), (.013, .0145), (.012, .0135)], 32, 'z'); b.add('metal', V + np.array([-.175, .776, -.452]), F)
    # screens: thin slabs with a glass front; the picture itself is added by the game
    for nm, c, sz, R in (('cluster', (-.37, .952, -.488), (.312, .124, .016), rot('x', -.20)), ('centre', (.025, 1.000, -.466), (.325, .192, .013), rot('y', -.10) @ rot('x', -.13))): V, F = rbox(sz, .0062, 4, c, R); b.add('bezel', V, F); st[nm] = (c, sz, R.tolist())
    V, F = rbox((.20, .05, .05), .02, 3, (.025, .925, -.515)); b.add('soft', V, F)
    V, F = grid(lambda u, v: (-.37 + .175 * math.sin(u) * (1 - .06 * v), .940 + .098 * max(0, math.cos(u)) ** .42 * 1.0 - .006 * v, -.60 + .135 * v), np.linspace(-1.45, 1.45, 29), np.linspace(0, 1, 6)); V2 = np.array(V); V2[:, 1] -= .012; # instrument hood
    for x in np.linspace(-.6, .6, 40): V, F = rbox((.020, .003, .006), .001, 1, (x, .9565 + .0 * x, -.835 + .06 * (x / .74) ** 2)); b.add('plastic', V, F) # defroster
    V, F = cyl((-.02, .956, -.72), .012, .006, 'y', 20); b.add('gloss', V, F)
    # --- doors
    zz = np.linspace(-.80, 1.30, 60)
    def dprofile(z):
        yb = H['sh'](z); xi = H['side_b'](z)[0] - .022; arm = ss(-.40, -.28, z) * ss(.42, .30, z)
        return [(xi, yb + .004), (xi - .012, yb + .006), (xi - .036, yb - .004), (xi - .046, yb - .030), (xi - .048, yb - .085), (xi - .046, yb - .105), (xi - .052 - .058 * arm, yb - .235), (xi - .060 - .072 * arm, yb - .262), (xi - .058 - .070 * arm, yb - .285), (xi - .050 - .015 * arm, yb - .335), (xi - .044, yb - .42), (xi - .066, yb - .52), (xi - .070, yb - .60), (xi - .030, .30)]
    pd = [dprofile(z) for z in zz]
    def dsurf(u, t): i = min(int(t), 12); f = t - i; p = np.array(pd[u]); g = lambda j: p[min(max(j, 0), 13)]; a, c, d, e = g(i - 1), g(i), g(i + 1), g(i + 2); q = .5 * ((2 * c) + (d - a) * f + (2 * a - 5 * c + 4 * d - e) * f * f + (3 * c - 3 * d + e - a) * f ** 3); return (q[0], q[1], zz[u])
    for mt, t0, t1, n in (('soft', 0, 5, 26), ('leather', 5, 9, 22), ('plastic', 9, 13, 18)): V, F = grid(dsurf, range(60), np.linspace(t0, t1, n), flip=True); both(mt, V, F)
    xd = lambda z, dy: dsurf(int(np.argmin(abs(zz - z))), dy)
    for dy, mt in ((5.0, 'metal'),): V, F = tube([np.array(xd(z, dy)) + np.array([-.001, 0, 0]) for z in zz[1:-1]], .0028, 6); both(mt, V, F)
    for z in np.arange(-.60, 1.2, .0075): p = np.array(xd(z, 3.5)); V, F = box((.0011, .0011, .0048), p + np.array([-.0004, .0, 0])); both('stitch', V, F)
    p = np.array(xd(-.42, 5.4)); V, F = rbox((.012, .032, .125), .006, 3, p + np.array([-.008, .010, 0])); both('gloss', V, F); V, F = tube(spline([p + np.array([-.012, .012, -.045]), p + np.array([-.024, .013, -.02]), p + np.array([-.026, .013, .02]), p + np.array([-.016, .012, .046])], 12), .0058, 8, 1.4); both('metal', V, F)
    p = np.array(xd(-.05, 6.6)); V, F = rbox((.075, .010, .200), .004, 2, p + np.array([.020, .010, -.12]), rot('z', .10)); both('gloss', V, F)
    for k in range(2):
        for j in range(2): V, F = rbox((.021, .010, .027), .003, 2, p + np.array([.006 + k * .026, .017, -.10 + j * .034])); both('button', V, F)
    V, F = cyl(p + np.array([.020, .014, -.185]), .011, .009, 'y', 24); both('knob', V, F); V, F = tube(spline([p + np.array([-.004, .02, .0]), p + np.array([-.006, .055, .03]), p + np.array([.0, .075, .10]), p + np.array([.030, .080, .17])], 14), .0125, 10, 1.3); both('soft', V, F) # pull
    for i in range(9): # speaker dots
        for j in range(9):
            y, z = (i - 4) * .011, (j - 4) * .011
            if y * y + z * z < .0023: q0 = np.array(xd(-.52 + z, 10.6)); V, F = cyl((q0[0] - .001, q0[1] + y, -.52 + z), .0028, .002, 'x', 6, bev=.0004); both('bezel', V, F)
    # --- pillars, frames, headliner
    sg = H['sg']; inn = lambda p, k=.030: np.array(p) * np.array([1, 1, 1]) - np.array([k, k * .35, 0])
    path = [lerp(H['wb'](1), H['wt'](1), t) * .42 + sg(0, t) * .58 - np.array([.030, .012 * t, -.012]) for t in np.linspace(-.03, 1.0, 22)]; V, F = tube(path, np.linspace(.044, .036, 22), 14, .60, up=(.55, .3, -1)); both('cloth', V, F)
    for u0 in ((P['pil'][0] - P['belt'][0]) / (P['belt'][1] - P['belt'][0]),): V, F = tube([sg(u0, t) - np.array([.036, 0, 0]) for t in np.linspace(-.05, 1.0, 14)], np.linspace(.052, .044, 14), 12, .5, up=(1, 0, 0)); both('cloth', V, F); V, F = tube([np.array(H['side_b'](P['pil'][0])) + np.array([-.050, -t, 0]) for t in np.linspace(0, .68, 8)], .060, 12, .5, up=(1, 0, 0)); both('plastic', V, F)
    V, F = tube([sg(u, 1.0) - np.array([.028, .020, 0]) for u in np.linspace(0, 1, 26)], .026, 10); both('cloth', V, F); V, F = tube([sg(u, .985) - np.array([.010, .012, 0]) for u in np.linspace(0, 1, 26)], .007, 6); both('rubber', V, F); V, F = tube([sg(u, .01) - np.array([.012, -.002, 0]) for u in np.linspace(0, 1, 26)], .007, 6); both('rubber', V, F)
    V, F = tube([sg(.99, t) - np.array([.062, .01, .035]) for t in np.linspace(0, 1, 10)], .034, 10, .6, up=(1, 0, 0)); both('cloth', V, F)
    V, F = grid(lambda t, u: np.array(H['roof'](t, u)) * np.array([1, 1, 1]) - np.array([0, .030 + .006 * abs(t), 0]), np.linspace(-1, 1, 21), np.linspace(0, 1, 17), flip=True); b.add('cloth', V, F)
    ab = lambda f, t: f(abs(t)) * np.array([1 if t >= 0 else -1, 1, 1]); V, F = tube([ab(H['wt'], t) - np.array([0, .018, -.014]) for t in np.linspace(-1, 1, 24)], .020, 10, .7); b.add('cloth', V, F)
    # frit band round the windscreen
    W = lambda t, v: ab(H['wb'], t) * (1 - v) + ab(H['wt'], t) * v + np.array([0, .012, -.012]) * math.sin(math.pi * v) + np.array([0, -.003, .004])
    for (t0, t1, v0, v1) in ((-1, 1, 0, .055), (-1, 1, .955, 1), (-1, -.955, 0, 1), (.955, 1, 0, 1), (-.085, .085, .80, 1)): V, F = grid(W, np.linspace(t0, t1, 24), np.linspace(v0, v1, 8)); b.add('frit', V, F, True); b.add('frit', V, [tuple(reversed(f)) for f in F], True)
    # visors, console light, grab handles
    for x in (-.31, .31): V, F = rbox((.40, .016, .145), .007, 3, (x, 1.366, -.135), rot('x', -.10), puff=.003); b.add('cloth', V, F); V, F = rbox((.05, .010, .012), .004, 2, (x + (.17 if x < 0 else -.17), 1.376, -.205)); b.add('plastic', V, F)
    V, F = rbox((.17, .022, .20), .009, 3, (0, 1.386, -.09), rot('x', -.06)); b.add('plastic', V, F)
    for x in (-.045, .045): V, F = rbox((.05, .006, .06), .003, 2, (x, 1.3735, -.075), rot('x', -.06)); b.add('dome', V, F)
    for z in (.12, .82): V, F = tube(spline([(.545, 1.372, z - .10), (.525, 1.345, z - .07), (.522, 1.340, z), (.525, 1.345, z + .07), (.545, 1.372, z + .10)], 14), .008, 8, 1.3); both('cloth', V, F)
    # --- floor, bulkhead, console
    V, F = rbox((1.50, .02, 2.6), .008, 1, (0, .255, .20)); b.add('carpet', V, F); V, F = rbox((1.50, .50, .02), .008, 1, (0, .46, -.86), rot('x', .42)); b.add('carpet', V, F); V, F = rbox((1.46, .60, .04), .01, 1, (0, .70, 1.30), rot('x', -.2)); b.add('carpet', V, F); V, F = rbox((1.30, .03, .55), .01, 1, (0, 1.005, 1.42)); b.add('carpet', V, F)
    for x in (-.40, .40): V, F = rbox((.46, .010, .62), .004, 1, (x, .270, -.38)); b.add('rubber', V, F)
    con = curve([(-.55, .70), (-.40, .665), (-.20, .600), (.10, .575), (.50, .575)]); cw = curve([(-.55, .135), (-.2, .118), (.5, .112)])
    def cs(u, t): z = u; w = cw(z); y = con(z); p = spline([(-w - .012, .26), (-w - .006, y - .10), (-w, y - .022), (-w + .014, y - .002), (0, y + .002), (w - .014, y - .002), (w, y - .022), (w + .006, y - .10), (w + .012, .26)], 41)[t]; return (p[0] + .01, p[1], z)
    V, F = grid(cs, np.linspace(-.56, .52, 40), range(41), flip=True); b.add('plastic', V, F); V, F = grid(lambda u, t: np.array(cs(u, 13 + t)) + np.array([0, .0018, 0]), np.linspace(-.42, .10, 24), range(15), flip=True); b.add('gloss', V, F)
    V, F = rbox((.205, .075, .34), .022, 4, (.01, .612, .33), puff=.006); b.add('leather', V, F)
    for z in (-.065, .035): V, F = lathe([(.0, .039), (.003, .042), (.004, .039), (-.06, .034), (-.061, 1e-3)], 28, 'y'); V += np.array([.035, .582 + .012 * (z < 0), z]); b.add('metal' if False else 'bezel', V, F); V, F = lathe([(.0, .0385), (.0035, .041), (.0, .0435)], 32, 'y'); V += np.array([.035, .583 + .012 * (z < 0), z]); b.add('metal', V, F)
    V, F = rbox((.060, .012, .15), .005, 2, (-.055, .592, -.02), rot('x', .10)); b.add('bezel', V, F)
    for k in range(4): V, F = rbox((.032, .007, .018), .002, 2, (-.055, .600 - .003 * k, -.066 + k * .025), rot('x', .12)); b.add('button', V, F)
    s = st['shifter']; V, F = rbox((.044, .030, .078), .014, 5, (0, .055, 0), puff=.002); s.add('leather', V, F); V, F = rbox((.020, .05, .032), .006, 2, (0, .022, .004)); s.add('metal', V, F); V, F = rbox((.030, .003, .030), .001, 1, (0, .0715, -.012)); s.add('gloss', V, F); st['shifterAt'] = (.01, .612, -.20)
    # pedals
    V, F = rbox((.052, .150, .012), .005, 2, (-.255, .40, -.585), rot('x', -.55)); st['pedG'].add('rubber', V, F); V, F = rbox((.088, .066, .012), .005, 2, (-.375, .43, -.565), rot('x', -.5)); st['pedB'].add('rubber', V, F)
    for n, x, y, z in (('pedG', -.255, .40, -.585), ('pedB', -.375, .43, -.565)): V, F = tube([(x, y, z - .01), (x, y + .12, z - .07), (x, y + .22, z - .10)], .008, 6); st[n].add('metal', V, F)
    # --- seats
    def seat(cx, front=True):
        zc = .33 if front else .84; sg4 = 4 if front else 2; lean = -.36 if front else -.30; yb = .40 if front else .42; R = rot('x', -lean); hinge = np.array([cx, yb + .06, zc + .19]); up = lambda x, y, z: hinge + R @ np.array([x, y, z])
        V, F = rbox((.32, .11, .50), .045, sg4, (cx, yb + .005, zc - .07), rot('x', .09), puff=.020); b.add('perf', V, F)
        for e in (-1, 1): V, F = rbox((.115, .145, .50), .050, sg4, (cx + e * .205, yb + .012, zc - .06), rot('x', .09) @ rot('z', -e * .16), puff=.010); b.add('leather', V, F); V, F = rbox((.105, .54, .13), .048, sg4, up(e * .200, .26, -.018), R @ rot('y', -e * .30), puff=.010); b.add('leather', V, F); V, F = tube([up(e * .148, y, -.071) for y in np.linspace(.03, .50, 12)], .0022, 5); b.add('stitch', V, F)
        V, F = rbox((.32, .56, .115), .045, sg4, up(0, .28, 0), R, puff=.018); b.add('perf', V, F); V, F = rbox((.36, .10, .105), .045, sg4, up(0, .565, .0), R, puff=.008); b.add('leather', V, F); V, F = rbox((.40, .58, .05), .022, 3, up(0, .29, .06), R); b.add('plastic', V, F)
        V, F = rbox((.255, .165, .095), .042, sg4, up(0, .735 if front else .665, -.012), R, puff=.010); b.add('leather', V, F)
        for e in (-.055, .055): V, F = tube([up(e, .60, .01), up(e, .70, .005)], .0062, 8); b.add('metal', V, F)
        if front: V, F = rbox((.50, .12, .46), .03, 2, (cx, yb - .10, zc - .04)); b.add('plastic', V, F)
    seat(-.37); seat(.37); seat(-.36, False); seat(.36, False); V, F = rbox((.26, .11, .46), .045, 3, (0, .42, .80), puff=.015); b.add('leather', V, F); V, F = rbox((.26, .55, .11), .04, 3, (0, .74, 1.10), rot('x', .3), puff=.012); b.add('leather', V, F)
    for e in (-1, 1): # belts
        a = np.array(sg(.5, .72)); a = np.array([.655 * e, 1.10, .40]); c = np.array([.60 * e, .36, .52]); pts = [a + (c - a) * t for t in np.linspace(0, 1, 14)]; V, F = grid(lambda i, j: pts[i] + np.array([0, 0, (j - .5) * .047]), range(14), [0, 1]); b.add('belt', V, F, True); b.add('belt', V, [tuple(reversed(f)) for f in F], True); V, F = rbox((.018, .045, .062), .007, 2, a); b.add('plastic', V, F)
    # --- interior mirror
    k = st['mirror']; V, F = rbox((.245, .066, .030), .014, 5, (0, 0, 0)); V[:, 2] -= .02 * (V[:, 0] / .12) ** 2 * 0; k.add('gloss', V, F); b.add('plastic', *tube([(0, 1.352, -.292), (0, 1.335, -.262), (0, 1.318, -.240)], .011, 10)); V, F = rbox((.06, .055, .05), .014, 3, (0, 1.362, -.292), rot('x', .5)); b.add('plastic', V, F)
    # --- steering wheel, in its own plane, facing +z
    w = st['wheel']; Rw = .182; n = 144
    def rim(i): a = i * 2 * math.pi / n; r = Rw * (1 - .055 * ss(.80, 1, -math.sin(a))); return np.array([r * math.cos(a), r * math.sin(a), 0])
    def rad(i): a = math.degrees(i * 2 * math.pi / n); g = lambda c, s: math.exp(-(((a - c + 180) % 360 - 180) / s) ** 2); return .0148 + .0026 * (g(38, 13) + g(142, 13)) + .0012 * (g(0, 22) + g(180, 22))
    path = [rim(i) for i in range(n)]; rs = [rad(i) for i in range(n)]; V, F = tube(path, rs, 20, 1.12, up=(0, 0, 1), closed=True); seg = 20; pf = [f for f in F if any(abs(((math.degrees((f[0] // seg) * 2 * math.pi / n) - c + 180) % 360) - 180) < 21 for c in (0, 180))]; ps = set(pf); w.add('perf', V, pf); w.add('leather', V, [f for f in F if f not in ps])
    for i in range(0, n * 2): # baseball stitch on the inside of the rim
        a = (i + .5) * math.pi / n; d = np.array([math.cos(a), math.sin(a), 0]); r = np.linalg.norm(rim(i / 2)) - rad(i / 2) - .0002; sgn = 1 if i % 2 else -1; V, F = box((.0011, .0012, .0050), d * r, rot('z', a) @ rot('x', sgn * .62)); w.add('stitch', V, F)
    for a in (21, 159, 201, 339, 262, 278): A = math.radians(a); d = np.array([math.cos(A), math.sin(A), 0]); t = np.array([-d[1], d[0], 0]); i = a / 360 * n; c = rim(i); V, F = tube([c + (rad(i) + .0004) * (math.cos(q) * d + 1.12 * math.sin(q) * np.array([0, 0, 1])) for q in np.linspace(0, 2 * math.pi, 24, endpoint=False)], .0011, 5, closed=True, up=tuple(t)); w.add('bezel', V, F)
    def hub(q): return np.array([q[0] * (1 - .55 * max(0, -q[1] / .055) * .5), q[1], q[2] + .010 * (1 - (q[0] / .09) ** 2) * (1 - (q[1] / .07) ** 2)])
    V, F = rbox((.150, .112, .040), .019, 6, (0, -.004, 0), puff=.006, taper=lambda q: np.array([q[0] * (1.05 + 2.2 * min(0, q[1])), q[1], q[2]])); V[:, 2] += .004; w.add('soft', V, F)
    for e in (-1, 1): # side spokes with button pads
        pth = [np.array([e * .058, -.004, -.004]), np.array([e * .095, .001, -.003]), np.array([e * .135, .004, -.004]), np.array([e * .172, .002, -.004])]; V, F = tube(pth, [.030, .026, .021, .017], 14, .40, up=(0, 0, 1)); V2 = V; w.add('plastic', V, F)
        V, F = rbox((.056, .042, .010), .0045, 4, (e * .108, .002, .009), rot('y', e * .14)); w.add('gloss', V, F)
        for i, (x, y, sx, sy) in enumerate(((.094, .012, .016, .011), (.094, -.008, .016, .011), (.122, .012, .016, .011), (.122, -.008, .016, .011), (.108, .002, .009, .024))): V, F = rbox((sx, sy, .005), .0018, 2, (e * x, y, .0148 - (x - .108) * .14), rot('y', e * .14)); w.add('button', V, F)
        V, F = tube([np.array([e * .078, .026, .008]), np.array([e * .11, .026, .007]), np.array([e * .145, .020, .003])], .0022, 6); w.add('metal', V, F); V, F = rbox((.018, .085, .004), .0015, 2, (e * .128, .012, -.030), rot('z', -e * .12)); w.add('metal', V, F)
    for e in (-1, 1): V, F = tube([np.array([e * .020, -.052, -.006]), np.array([e * .023, -.10, -.008]), np.array([e * .030, -.166, -.004])], [.0125, .0085, .011], 10, .6, up=(0, 0, 1)); w.add('metal', V, F)
    V, F = lathe([(0, 1e-3), (.0025, .012), (.0026, .0165), (.0010, .0190), (-.004, .0195)], 40, 'z'); V += np.array([0, 0, .0385]); w.add('metal', V, [tuple(reversed(f)) for f in F]); w.add('metal', V, F)
    for y, wd in ((-.0062, .0190), (0, .0135), (.0056, .0080)): V, F = rbox((wd, .0030, .0015), .0007, 1, (0, y, .0418)); w.add('bezel', V, F) # emblem: a road running to the horizon
    V, F = lathe([(-.16, .045), (-.05, .042), (-.030, .050), (-.016, .040)], 28, 'z'); w.add('plastic', V, F)
    st['column'] = ((-.37, .882, -.325), .40)
    for nm, e in (('stalkL', -1), ('stalkR', 1)): s = st[nm]; V, F = tube(spline([(e * .035, .008, 0), (e * .08, .014, .004), (e * .13, .020, .012), (e * .165, .024, .018)], 14), [.0065] * 6 + [.0075] * 4 + [.0092] * 4, 12, 1.0, up=(0, 0, 1)); s.add('plastic', V, F); V, F = lathe([(0, .0095), (.012, .0098), (.014, .0085)], 18, 'x'); V = V * np.array([e, 1, 1]) + np.array([e * .148, .0218, .0155]); s.add('metal', V, F if e > 0 else [tuple(reversed(f)) for f in F])
    return st

# ------------------------------------------------------------------ normals, shading, export
def finish(bags, ao=True, crease=38, rays=40, reach=.45, pad=None):
    """weld, smooth normals with creases, bake how much open space every point sees"""
    out = []; allV, allT, base = [], [], 0; todo = []
    for nm, bag, M in bags:
        for mat, (Vs, F, _) in bag.parts.items():
            V = np.concatenate(Vs); T = tri(F); P = V[T]; fn = np.cross(P[:, 1] - P[:, 0], P[:, 2] - P[:, 0]); ar = np.linalg.norm(fn, axis=1); ok = ar > 1e-12; T, fn, ar = T[ok], fn[ok], ar[ok]; un = fn / ar[:, None]
            key = {}; wid = np.zeros(len(V), int)
            for i, k in enumerate(map(tuple, np.round(V * 2e4).astype(int))): wid[i] = key.setdefault(k, len(key))
            inc = [[] for _ in key]
            for t in range(len(T)):
                for i in T[t]: inc[wid[i]].append(t)
            cc = math.cos(math.radians(crease)); vm = {}; NV, NN, NT = [], [], []
            for t in range(len(T)):
                row = []
                for i in T[t]:
                    g = inc[wid[i]]; near = [q for q in g if un[q] @ un[t] > cc]; n = fn[near].sum(0); L = np.linalg.norm(n); n = n / L if L > 0 else un[t]; k = (wid[i], tuple(np.round(n * 60).astype(int)))
                    if k not in vm: vm[k] = len(NV); NV.append(V[i]); NN.append(n)
                    row.append(vm[k])
                NT.append(row)
            NV, NN, NT = np.array(NV), np.array(NN), np.array(NT); todo.append((nm, mat, NV, NN, NT)); W = NV @ np.array(M[0]).T + np.array(M[1]) if M else NV; todo[-1] += (W, NN @ np.array(M[0]).T if M else NN)
            if mat not in ('glass', 'windshield', 'stitch', 'lens'): allV.append(W); allT.append(NT + base); base += len(W)
    bvh = BVHTree.FromPolygons([tuple(v) for v in np.concatenate(allV)], [tuple(map(int, t)) for t in np.concatenate(allT)]) if ao else None
    gold = (1 + 5 ** .5) / 2; dirs = np.array([[math.cos(2 * math.pi * i / gold) * math.sqrt(1 - ((i + .5) / rays)), math.sin(2 * math.pi * i / gold) * math.sqrt(1 - ((i + .5) / rays)), math.sqrt((i + .5) / rays)] for i in range(rays)])
    for nm, mat, V, N, T, W, WN in todo:
        A = np.full(len(V), 255, np.uint8)
        if ao:
            for i in range(len(V)):
                n = WN[i]; a = np.cross(n, [0, 1, 0] if abs(n[1]) < .9 else [1, 0, 0]); a /= np.linalg.norm(a); bb = np.cross(n, a); o = Vector(W[i] + n * .0025); s = 0
                for d in dirs: h = bvh.ray_cast(o, Vector(a * d[0] + bb * d[1] + n * d[2]), reach); s += 1 if h[0] is None else min(1, (h[3] / reach)) ** .8
                A[i] = int(255 * s / rays)
        lo, hi = V.min(0), V.max(0); q = np.round((V - lo) / np.maximum(hi - lo, 1e-9) * 65535).astype('<u2'); nn = np.clip(np.round(N * 127), -127, 127).astype('i1'); e = lambda a: base64.b64encode(a.tobytes()).decode()
        out.append(dict(o=nm, m=mat, lo=[round(float(x), 5) for x in lo], hi=[round(float(x), 5) for x in hi], p=e(q), n=e(nn), a=e(A), i=e(T.reshape(-1).astype('<u4' if len(V) > 65535 else '<u2')), w=int(len(V) > 65535)))
    return out

def job(k):
    if k == 'hero':
        P = variant(); bag = Bag(); S, H = body(P, bag, True); st = cabin(P, H); (c, tilt) = st['column']; I = np.eye(3); sp = np.array(c) + rot('x', -tilt) @ np.array([0, 0, -.065])
        bags = [('body', bag, None)] + [(k, st[k], None) for k in ('cabin', 'pedG', 'pedB')] + [('wheel', st['wheel'], (rot('x', -tilt), c)), ('stalkL', st['stalkL'], (rot('x', -tilt), sp)), ('stalkR', st['stalkR'], (rot('x', -tilt), sp)), ('mirror', st['mirror'], (I, (0, 1.315, -.225))), ('shifter', st['shifter'], (I, st['shifterAt']))]
        meta = dict(column=c, tilt=tilt, stalk=.065, mirror=[0, 1.315, -.225], shifter=st['shifterAt'], cluster=st['cluster'], centre=st['centre'], sideMirror=P['mir'], wf=P['wf'], wr=P['wr'], R=P['wr_'], types={k: dict(L0=t['L0'], L1=t['L1'], hw=t['hw'], wf=t['wf'], wr=t['wr'], R=t['wr_'], roof=t['roof']) for k, t in TYPES.items()})
        return k, finish(bags), meta
    g = Bag()
    if k == 'wheelH': wheel(g); return k, finish([('w', g, None)], reach=.12), None
    if k == 'wheelF': wheel(g, low=True); return k, finish([('w', g, None)], reach=.12), None
    if k == 'wheelL': wheel(g, hero=False); return k, finish([('w', g, None)], reach=.12), None
    low = k.endswith('_far'); body(dict(TYPES[k.replace('_far', '')]), g, low=low); return k, finish([('body', g, None)], rays=20, reach=.6), None

def main(path):
    from multiprocessing import get_context
    out = {'cars': {}, 'meta': {}}
    with get_context('fork').Pool(4) as pool:
        for k, v, m in pool.imap(job, ['hero', 'wheelH', 'wheelL', 'wheelF'] + list(TYPES) + [t + '_far' for t in TYPES], 1): out['cars'][k] = v; out['meta'] = m or out['meta']
    s = 'SIM.carData=' + json.dumps(out, separators=(',', ':')) + ';\n'; open(path, 'w').write(s)
    for k, v in out['cars'].items(): print(k, 'tris', sum(len(base64.b64decode(q['i'])) // (12 if q['w'] else 6) for q in v))
    print(len(s) // 1024, 'KB')
main(sys.argv[1])
