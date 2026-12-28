"""Wave City: seeded world generator (single source of truth), city geometry and Data/city.txt."""
import bpy, math, os, random
from wc_common import MB, make_root, export_fbx, tri_count, DATA
from wc_materials import DIST, SPECIAL_COL

T, MW, MH, S = 48, 120, 120, 0.1
WATER, SAND, GRASS, ROAD, WALK, BLDG, PARK, LOT, PLAZA = range(9)
DIRS = [(1, 0), (0, 1), (-1, 0), (0, -1)]
RAISE = 0.16
FLOOR = 3.2
LABELS = {'safe': 'HOME', 'hospital': '+', 'police': 'POLICE', 'gun1': 'AMMO', 'gun2': 'AMMO', 'bank': 'BANK', 'static': 'RADIO',
          'tide': 'TIDE', 'spray1': 'SPRAY', 'spray2': 'SPRAY', 'garage': 'MAGS'}

class World:
    pass

def generate(seed=20261208):
    W = World()
    rng = random.Random(seed)
    RI = lambda a, b: a + int(rng.random() * (b - a + 1))
    m = [[WATER] * MW for _ in range(MH)]
    def gen_lines(mx):
        arr = [9]; p = 9
        while True:
            n = p + 2 + RI(6, 9)
            if mx - 11 - n < 8: n = mx - 11
            arr.append(n)
            if n == mx - 11: break
            p = n
        return arr
    vx, hy = gen_lines(MW), gen_lines(MH)
    NV, NH = len(vx), len(hy)
    for y in range(MH):
        for x in range(MW):
            d = min(x, y, MW - 1 - x, MH - 1 - y) + 0.9 * math.sin(x * 0.31 + 1) * math.cos(y * 0.23)
            m[y][x] = WATER if d < 5 else SAND if d < 7 else GRASS
    for c in vx:
        for y in range(hy[0], hy[-1] + 2): m[y][c] = ROAD; m[y][c + 1] = ROAD
    for r in hy:
        for x in range(vx[0], vx[-1] + 2): m[r][x] = ROAD; m[r + 1][x] = ROAD
    def district(x, y):
        u, v = (x / T - 9) / (MW - 20), (y / T - 9) / (MH - 20)
        if u < 0 or v < 0 or u > 1 or v > 1: return 'coast'
        if abs(u - .5) < .2 and abs(v - .5) < .2: return 'neon'
        if v < .5: return 'harbor' if u > .5 else 'pine'
        return 'foundry' if u > .5 else 'tide'
    blocks = []
    for j in range(NH - 1):
        for i in range(NV - 1):
            b = dict(i=i, j=j, x0=vx[i] + 2, x1=vx[i + 1] - 1, y0=hy[j] + 2, y1=hy[j + 1] - 1, type='bld', special=None, spots=[])
            b['cx'] = (b['x0'] + b['x1'] + 1) / 2 * T; b['cy'] = (b['y0'] + b['y1'] + 1) / 2 * T
            b['dk'] = district(b['cx'], b['cy'])
            r = rng.random()
            if b['dk'] == 'neon': b['type'] = 'plaza' if r < .1 else 'bld'
            elif b['dk'] == 'pine': b['type'] = 'park' if r < .28 else 'lot' if r < .34 else 'bld'
            else: b['type'] = 'park' if r < .1 else 'lot' if r < .24 else 'bld'
            blocks.append(b)
    X0, XW = 9 * T, (MW - 20) * T
    L = {}
    def special(key, u, v, typ):
        best = min((b for b in blocks if not b['special']), key=lambda b: math.hypot(b['cx'] - (X0 + u * XW), b['cy'] - (X0 + v * XW)))
        best['special'] = key; best['type'] = typ
        if typ == 'lot': L[key] = (best['cx'], (best['y1'] - 0.5) * T)
        elif typ == 'park': L[key] = (best['cx'], best['cy'])
        else: L[key] = (best['cx'], (best['y1'] + 0.5) * T)
    for a in [('safe', .25, .72, 'bld'), ('hospital', .68, .32, 'bld'), ('police', .42, .36, 'bld'), ('gun1', .22, .28, 'bld'),
              ('gun2', .78, .68, 'bld'), ('spray1', .55, .82, 'lot'), ('spray2', .3, .08, 'lot'), ('bank', .5, .5, 'bld'),
              ('garage', .9, .12, 'lot'), ('static', .08, .5, 'bld'), ('tide', .84, .92, 'bld'), ('gang', .62, .1, 'park')]:
        special(*a)
    buildings, trees = [], []
    def add_building(ax, ay, bx, by, dk, key=None):
        for y in range(ay, by + 1):
            for x in range(ax, bx + 1): m[y][x] = BLDG
        D = DIST[dk]
        b = dict(x=ax * T, y=ay * T, w=(bx - ax + 1) * T, h=(by - ay + 1) * T, dk=dk, fl=RI(D['fl'][0], D['fl'][1]), ci=RI(0, len(D['cols']) - 1),
                 seed=rng.random(), key=key, label=LABELS.get(key) if key else None)
        buildings.append(b); return b
    def subdivide(ax, ay, bx, by, dk):
        w, h = bx - ax + 1, by - ay + 1; ln = max(w, h)
        if (ln >= 6 and rng.random() < .85) or ln > 8:
            alley = 1 if (ln >= 7 and rng.random() < .5) else 0
            cut = RI(3, ln - 3 - alley)
            if w >= h:
                subdivide(ax, ay, ax + cut - 1, by, dk)
                if alley:
                    for y in range(ay, by + 1): m[y][ax + cut] = LOT
                subdivide(ax + cut + alley, ay, bx, by, dk)
            else:
                subdivide(ax, ay, bx, ay + cut - 1, dk)
                if alley:
                    for x in range(ax, bx + 1): m[ay + cut][x] = LOT
                subdivide(ax, ay + cut + alley, bx, by, dk)
        else:
            add_building(ax, ay, bx, by, dk)
    for bi, b in enumerate(blocks):
        for y in range(b['y0'], b['y1'] + 1):
            for x in range(b['x0'], b['x1'] + 1): m[y][x] = WALK
        ax, ay, bx, by = b['x0'] + 1, b['y0'] + 1, b['x1'] - 1, b['y1'] - 1
        dk = b['dk'] if b['dk'] in DIST else 'tide'
        if b['type'] == 'bld':
            if b['special']:
                split = by - 2 if by - ay + 1 >= 6 else ay
                lb = add_building(ax, split, bx, by, dk, b['special'])
                if b['special'] == 'bank': lb['fl'] = 6
                if split > ay:
                    for x in range(ax, bx + 1): m[split - 1][x] = LOT
                    if split - 2 >= ay: subdivide(ax, ay, bx, split - 2, dk)
            else:
                subdivide(ax, ay, bx, by, dk)
        elif b['type'] in ('park', 'plaza'):
            tt = PARK if b['type'] == 'park' else PLAZA
            for y in range(ay, by + 1):
                for x in range(ax, bx + 1): m[y][x] = tt
            n = (bx - ax + 1) * (by - ay + 1) // (3 if b['type'] == 'park' else 9)
            for k in range(n):
                trees.append(((ax + rng.random() * (bx - ax + 1)) * T, (ay + rng.random() * (by - ay + 1)) * T, 15 + rng.random() * 9, rng.random(), dk))
        else:
            for y in range(ay, by + 1):
                for x in range(ax, bx + 1): m[y][x] = LOT
            half = ay + (by - ay + 1) // 2 - 1
            add_building(ax, ay, bx, half, dk, b['special'])
            if not b['special']:
                for x in range(ax, bx + 1):
                    if rng.random() < .5:
                        b['spots'].append(((x + .5) * T, (by + .1) * T, math.pi / 2 if rng.random() < .5 else -math.pi / 2))
    L['safeM'] = (L['safe'][0] + 110, L['safe'][1])
    fixed = []
    def place(kind, n, types, minD):
        tries = got = 0
        while got < n and tries < 20000:
            tries += 1
            tx, ty = RI(5, MW - 6), RI(5, MH - 6)
            if m[ty][tx] not in types: continue
            x, y = (tx + .5) * T, (ty + .5) * T
            if any(f[0] == kind and math.hypot(f[1] - x, f[2] - y) < minD for f in fixed): continue
            fixed.append((kind, x, y, got)); got += 1
    place('token', 20, (PARK, SAND, LOT, PLAZA), 650); place('health', 7, (PARK, PLAZA), 900); place('armor', 4, (LOT,), 1200)
    W.map, W.vx, W.hy, W.blocks, W.buildings, W.trees, W.L, W.fixed, W.rng = m, vx, hy, blocks, buildings, trees, L, fixed, rng
    W.lamps, W.signals = [], []
    return W

def tile(W, tx, ty):
    return WATER if (tx < 0 or ty < 0 or tx >= MW or ty >= MH) else W.map[ty][tx]
def raised(t):
    return t not in (ROAD, SAND, WATER)
def gh(W, x, y):
    return RAISE if raised(tile(W, int(x // T), int(y // T))) else 0.0

# ------------------------------------------------------------------ geometry
CH = 24
class Chunks:
    def __init__(self): self.mb = {}
    def at(self, sx, sy):
        k = (max(0, min(MW // CH - 1, int(sx // T) // CH)), max(0, min(MH // CH - 1, int(sy // T) // CH)))
        if k not in self.mb: self.mb[k] = MB()
        return self.mb[k]

def flat(mb, x0, y0, x1, y1, z, mat, uvs):
    """Horizontal quad from a sim-px rect."""
    X0, X1, Y0, Y1 = x0 * S, x1 * S, -y1 * S, -y0 * S
    mb.face([(X0, Y0, z), (X1, Y0, z), (X1, Y1, z), (X0, Y1, z)], mat, [(X0 / uvs, Y0 / uvs), (X1 / uvs, Y0 / uvs), (X1 / uvs, Y1 / uvs), (X0 / uvs, Y1 / uvs)])

GROUND = {SAND: ('sand', 8.0), GRASS: ('grass', 8.0), ROAD: ('asphalt', 6.0), WALK: ('pave', 4.8), PARK: ('grass', 8.0), LOT: ('lot', 6.0), PLAZA: ('plaza', 4.8)}

def build_ground(W, C):
    for ty in range(MH):
        for tx in range(MW):
            t = W.map[ty][tx]
            mb = C.at(tx * T + 1, ty * T + 1)
            if t in GROUND:
                mat, uvs = GROUND[t]
                flat(mb, tx * T, ty * T, (tx + 1) * T, (ty + 1) * T, RAISE if raised(t) else 0.0, mat, uvs)
            if t in (WATER, BLDG): 
                if t == WATER: continue
            X0, X1, Y0, Y1 = tx * T * S, (tx + 1) * T * S, -(ty + 1) * T * S, -ty * T * S
            # sides: kerbs (raised -> flat) and beach skirts (sand -> water)
            for d, (dx, dy) in enumerate(DIRS):
                n = tile(W, tx + dx, ty + dy)
                if raised(t) and not raised(n): za, zb, mat = 0.0 if n != WATER else -0.35, RAISE, 'kerb'
                elif t in (SAND, ROAD) and n == WATER: za, zb, mat = -0.35, 0.0, 'sand'
                else: continue
                if d == 0: p, q = (X1, Y0), (X1, Y1)      # east
                elif d == 1: p, q = (X0, Y0), (X1, Y0)    # south (sim +y)
                elif d == 2: p, q = (X0, Y1), (X0, Y0)    # west
                else: p, q = (X1, Y1), (X0, Y1)           # north
                mb.face([(p[0], p[1], za), (q[0], q[1], za), (q[0], q[1], zb), (p[0], p[1], zb)], mat, [(0, za / 2), (2.4, za / 2), (2.4, zb / 2), (0, zb / 2)])

def build_markings(W, C):
    vx, hy = W.vx, W.hy
    Z = 0.012
    def mark(x0, y0, x1, y1, mat='road_line'):
        if x1 < x0: x0, x1 = x1, x0
        if y1 < y0: y0, y1 = y1, y0
        flat(C.at((x0 + x1) / 2, (y0 + y1) / 2), x0, y0, x1, y1, Z, mat, 1.0)
    def segment(a0, a1, c, horiz):
        """Road segment along the axis from a0 to a1 (px), centre line at c."""
        def R(u0, v0, u1, v1, mat='road_line'):
            if horiz: mark(u0, v0, u1, v1, mat)
            else: mark(v0, u0, v1, u1, mat)
        # centre dashes
        u = a0 + 48
        while u + 30 < a1 - 44:
            R(u, c - 0.8, u + 30, c + 0.8, 'road_line_y'); u += 75
        for end, sgn in ((a0, 1), (a1, -1)):
            # zebra
            v = c - T + 5
            while v + 4.5 < c + T - 3:
                R(end + sgn * 6, v, end + sgn * 30, v + 4.5); v += 9
            # stop line on the lane that heads into the junction
            # travelling toward the low end (sgn=+1 end) means direction -axis: lane offset is -T/2 for horizontal, +T/2 for vertical
            if horiz: lane = -1 if sgn == 1 else 1
            else: lane = 1 if sgn == 1 else -1
            v0, v1 = (c - T + 3, c - 2) if lane < 0 else (c + 2, c + T - 3)
            R(end + sgn * 35, v0, end + sgn * 38.5, v1)
    for j, r in enumerate(hy):
        for i in range(len(vx) - 1):
            segment((vx[i] + 2) * T, vx[i + 1] * T, (r + 1) * T, True)
    for i, c in enumerate(vx):
        for j in range(len(hy) - 1):
            segment((hy[j] + 2) * T, hy[j + 1] * T, (c + 1) * T, False)
    # parking bays
    for b in W.blocks:
        for (x, y, a) in b['spots']:
            for dx in (-T / 2, T / 2):
                flat(C.at(x, y), x + dx - 0.6, y - 30, x + dx + 0.6, y + 22, RAISE + 0.012, 'road_line', 1.0)

def text_mesh(label, size):
    cu = bpy.data.curves.new('lbl', 'FONT'); cu.body = label; cu.size = size; cu.extrude = 0.05; cu.align_x = 'CENTER'; cu.align_y = 'CENTER'
    cu.resolution_u = 2
    ob = bpy.data.objects.new('lbl', cu); bpy.context.scene.collection.objects.link(ob)
    dg = bpy.context.evaluated_depsgraph_get()
    me = bpy.data.meshes.new_from_object(ob.evaluated_get(dg))
    w = max((v.co.x for v in me.vertices), default=0) - min((v.co.x for v in me.vertices), default=0)
    bpy.data.objects.remove(ob); bpy.data.curves.remove(cu)
    return me, w

def build_buildings(W, C):
    rng = W.rng
    for b in W.buildings:
        mb = C.at(b['x'] + b['w'] / 2, b['y'] + b['h'] / 2)
        X0, X1, Y0, Y1 = b['x'] * S, (b['x'] + b['w']) * S, -(b['y'] + b['h']) * S, -b['y'] * S
        dk, key = b['dk'], b['key']
        nf = b['fl'] * 2 if dk == 'neon' else b['fl']
        b['nf'] = nf
        fac = 'fac_' + key if key in SPECIAL_COL else 'fac_%s_%d' % (dk, b['ci'])
        shop = nf >= 1 and (dk == 'neon' or (dk in ('harbor', 'foundry') and rng.random() < .5) or (b['label'] and key not in ('safe',)))
        z0 = RAISE
        zs = z0 + (FLOOR if shop else 0)
        H = z0 + nf * FLOOR
        small = min(X1 - X0, Y1 - Y0)
        gable = dk in ('pine', 'tide') and nf <= 2 and not b['label'] and small <= 20
        uo, vo = rng.randrange(4) / 4, rng.randrange(4) / 4
        sides = [((X0, Y0), (X1, Y0)), ((X1, Y0), (X1, Y1)), ((X1, Y1), (X0, Y1)), ((X0, Y1), (X0, Y0))]   # S, E, N, W (outward CCW)
        for (p, q) in sides:
            ln = math.hypot(q[0] - p[0], q[1] - p[1])
            if shop:
                mb.face([(p[0], p[1], z0), (q[0], q[1], z0), (q[0], q[1], zs), (p[0], p[1], zs)], 'shopfront', [(0, 0), (ln / 9.6, 0), (ln / 9.6, 1), (0, 1)])
            if H > zs:
                v1 = (H - zs) / 12.8
                mb.face([(p[0], p[1], zs), (q[0], q[1], zs), (q[0], q[1], H), (p[0], p[1], H)], fac,
                        [(uo, vo), (uo + ln / 9.6, vo), (uo + ln / 9.6, vo + v1), (uo, vo + v1)])
        if gable:
            alongx = (X1 - X0) >= (Y1 - Y0)
            rh = small * 0.28; ov = 0.35
            if alongx:
                ym = (Y0 + Y1) / 2
                a, b_, c, d = (X0 - ov, Y0 - ov, H), (X1 + ov, Y0 - ov, H), (X1 + ov, ym, H + rh), (X0 - ov, ym, H + rh)
                e, f = (X1 + ov, Y1 + ov, H), (X0 - ov, Y1 + ov, H)
                sl = math.hypot(ym - Y0 + ov, rh) / 3; lu = (X1 - X0 + 2 * ov) / 3
                mb.face([a, b_, c, d], 'roof_tile', [(0, 0), (lu, 0), (lu, sl), (0, sl)])
                mb.face([e, f, d, c], 'roof_tile', [(0, 0), (lu, 0), (lu, sl), (0, sl)])
                w2 = (Y1 - Y0) / 2 / 9.6
                mb.face([(X1, Y0, H), (X1, Y1, H), (X1, ym, H + rh * (1 - ov / (ym - Y0 + ov)))], 'concrete', [(0, 0), (1, 0), (.5, .5)])
                mb.face([(X0, Y1, H), (X0, Y0, H), (X0, ym, H + rh * (1 - ov / (ym - Y0 + ov)))], 'concrete', [(0, 0), (1, 0), (.5, .5)])
                mb.face([b_, a, (X0 - ov, Y0 - ov, H - .08), (X1 + ov, Y0 - ov, H - .08)], 'concrete'); mb.face([f, e, (X1 + ov, Y1 + ov, H - .08), (X0 - ov, Y1 + ov, H - .08)], 'concrete')
                mb.face([a, d, c, b_][::-1], 'concrete'); mb.face([e, c, d, f][::-1], 'concrete')
            else:
                xm = (X0 + X1) / 2
                a, b_, c, d = (X1 + ov, Y0 - ov, H), (X1 + ov, Y1 + ov, H), (xm, Y1 + ov, H + rh), (xm, Y0 - ov, H + rh)
                e, f = (X0 - ov, Y1 + ov, H), (X0 - ov, Y0 - ov, H)
                sl = math.hypot(xm - X0 + ov, rh) / 3; lu = (Y1 - Y0 + 2 * ov) / 3
                mb.face([a, b_, c, d], 'roof_tile', [(0, 0), (lu, 0), (lu, sl), (0, sl)])
                mb.face([e, f, d, c], 'roof_tile', [(0, 0), (lu, 0), (lu, sl), (0, sl)])
                k = rh * (1 - ov / (xm - X0 + ov))
                mb.face([(X0, Y0, H), (X1, Y0, H), (xm, Y0, H + k)], 'concrete', [(0, 0), (1, 0), (.5, .5)])
                mb.face([(X1, Y1, H), (X0, Y1, H), (xm, Y1, H + k)], 'concrete', [(0, 0), (1, 0), (.5, .5)])
                mb.face([a, d, c, b_][::-1], 'concrete'); mb.face([e, c, d, f][::-1], 'concrete')
            b['top'] = H + rh
        else:
            pt = 0.3; ph = 0.55 if nf > 1 else 0.35
            mb.face([(X0 + pt, Y0 + pt, H), (X1 - pt, Y0 + pt, H), (X1 - pt, Y1 - pt, H), (X0 + pt, Y1 - pt, H)], 'roof',
                    [(X0 / 6, Y0 / 6), (X1 / 6, Y0 / 6), (X1 / 6, Y1 / 6), (X0 / 6, Y1 / 6)])
            mb.box(X0, Y0, H, X1, Y0 + pt, H + ph, 'concrete', 3.0, 'b'); mb.box(X0, Y1 - pt, H, X1, Y1, H + ph, 'concrete', 3.0, 'b')
            mb.box(X0, Y0 + pt, H, X0 + pt, Y1 - pt, H + ph, 'concrete', 3.0, 'bns'); mb.box(X1 - pt, Y0 + pt, H, X1, Y1 - pt, H + ph, 'concrete', 3.0, 'bns')
            b['top'] = H + ph
            # roof props
            w_, d_ = X1 - X0, Y1 - Y0
            for k in range(rng.randrange(0, 3) if small >= 9 else 0):
                x = X0 + 1.5 + rng.random() * (w_ - 4.5); y = Y0 + 1.5 + rng.random() * (d_ - 4.5)
                mb.box(x, y, H, x + 1.6, y + 1.1, H + 0.9, 'metal_light', None, 'b')
                mb.box(x + .2, y + .2, H + .9, x + 1.4, y + .9, H + .96, 'pole', None, 'b')
            if dk in ('harbor', 'foundry') and small >= 9 and rng.random() < .35:
                x = X0 + 2 + rng.random() * (w_ - 4); y = Y0 + 2 + rng.random() * (d_ - 4)
                for sx, sy in ((-.6, -.6), (.6, -.6), (.6, .6), (-.6, .6)):
                    mb.box(x + sx - .06, y + sy - .06, H, x + sx + .06, y + sy + .06, H + 1.4, 'pole', None, 'b')
                mb.frustum((x, y, H + 1.4), (x, y, H + 3.4), 1.0, 1.0, 10, 'wood', caps=True)
                mb.frustum((x, y, H + 3.4), (x, y, H + 3.9), 1.05, 0.0, 10, 'pole', caps=False)
            if dk == 'neon' and small >= 9:
                x = X0 + 1.5 + rng.random() * (w_ - 5.5); y = Y0 + 1.5 + rng.random() * (d_ - 5.5)
                mb.box(x, y, H, x + 3.2, y + 2.6, H + 2.6, 'concrete', 3.0, 'b')
                if rng.random() < .6:
                    mb.frustum((x + 1.6, y + 1.3, H + 2.6), (x + 1.6, y + 1.3, H + 2.6 + 4 + rng.random() * 5), .09, .03, 5, 'pole', caps=False)
        # door on the south face for houses
        if not shop:
            xm = (X0 + X1) / 2 - 1.2
            mb.box(xm - .55, Y0 - .06, z0, xm + .55, Y0, z0 + 2.15, 'wood', 1.6, 'bn')
            mb.box(xm - .8, Y0 - .6, z0, xm + .8, Y0 - .06, z0 + .12, 'concrete', 3.0, 'bn')
        # sign
        if b['label']:
            big = b['label'] == '+'
            me, tw = text_mesh(b['label'], 2.6 if big else 1.25)
            bw = max(tw + 1.0, 2.6); bh = 2.4 if big else 1.8
            if nf >= 2: zc = z0 + FLOOR + 0.25 + bh / 2
            else: zc = b['top'] + bh / 2 + 0.05
            xm = (X0 + X1) / 2
            yb = Y0 if nf >= 2 else Y0 + 0.16
            mb.box(xm - bw / 2, yb - .14, zc - bh / 2, xm + bw / 2, yb, zc + bh / 2, 'sign_board')
            mb.add_mesh(me, 'sign', lambda p: (xm + p[0], yb - .14 - p[2] - 0.001, zc + p[1]))
            bpy.data.meshes.remove(me)

def build_trees(W, C):
    for (x, y, r, s, dk) in W.trees:
        mb = C.at(x, y); X, Y = x * S, -y * S; z = RAISE
        R = r * S
        v = 2 if (dk == 'pine' and s < .65) or s < .12 else (1 if s < .55 else 0)
        if v == 2:      # conifer
            h = R * 3.6
            mb.frustum((X, Y, z), (X, Y, z + h * .3), R * .13, R * .10, 6, 'trunk', caps=False)
            for k in range(3):
                zb = z + h * (.22 + k * .24)
                mb.frustum((X, Y, zb), (X, Y, zb + h * .34), R * (1.0 - k * .25), 0.0, 8, 'leaves_c', caps=True)
        else:
            h = R * 1.5
            mb.frustum((X, Y, z), (X, Y, z + h), R * .14, R * .10, 6, 'trunk', caps=False)
            mat = 'leaves_a' if v == 0 else 'leaves_b'
            mb.sphere((X, Y, z + h + R * .75), R, R, R * .85, 8, 5, mat)
            if v == 1:
                a = s * 40
                mb.sphere((X + math.cos(a) * R * .6, Y + math.sin(a) * R * .6, z + h + R * .25), R * .62, R * .62, R * .5, 7, 4, mat)

def build_furniture(W, C):
    rng = W.rng; vx, hy = W.vx, W.hy; NV, NH = len(vx), len(hy)
    def lamp(x, y, ax, ay):
        """Pole at sim (x, y); arm of 1.7 m in sim direction (ax, ay)."""
        t = tile(W, int(x // T), int(y // T))
        if not raised(t) or t == BLDG: return
        mb = C.at(x, y); X, Y = x * S, -y * S; z = RAISE; h = 6.0
        mb.frustum((X, Y, z), (X, Y, z + h), .09, .055, 6, 'pole', caps=False)
        dx, dy = ax, -ay
        x1, y1 = X + dx * 1.7, Y + dy * 1.7
        bx0, bx1 = sorted((X - abs(dy) * .05, x1 + abs(dy) * .05)) if dx else (X - .05, X + .05)
        by0, by1 = sorted((Y - abs(dx) * .05, y1 + abs(dx) * .05)) if dy else (Y - .05, Y + .05)
        mb.box(bx0, by0, z + h - .08, bx1, by1, z + h, 'pole')
        hx0, hx1 = (x1 - .35, x1 + .35) if dx else (x1 - .16, x1 + .16)
        hy0, hy1 = (y1 - .16, y1 + .16) if dx else (y1 - .35, y1 + .35)
        mb.box(hx0, hy0, z + h - .16, hx1, hy1, z + h - .02, 'pole', None, 'b')
        mb.face([(hx0, hy1, z + h - .16), (hx1, hy1, z + h - .16), (hx1, hy0, z + h - .16), (hx0, hy0, z + h - .16)], 'lamp_bulb')
        W.lamps.append((x1 / S, -y1 / S, z + h - .16))
    def street_tree(x, y):
        t = tile(W, int(x // T), int(y // T))
        b = next((b for b in W.blocks if b['x0'] <= x // T <= b['x1'] and b['y0'] <= y // T <= b['y1']), None)
        if t != WALK or not b or b['dk'] == 'neon' and rng.random() < .5 or rng.random() < .25: return
        W.trees.append((x, y, 11 + rng.random() * 5, rng.random(), b['dk']))
    for j, r in enumerate(hy):
        for i in range(NV - 1):
            a0, a1 = (vx[i] + 2) * T, vx[i + 1] * T
            lamp(a0 + (a1 - a0) * .25, (r + 2) * T + 7, 0, -1)
            lamp(a0 + (a1 - a0) * .75, r * T - 7, 0, 1)
            street_tree(a0 + (a1 - a0) * .5, (r + 2) * T + 9); street_tree(a0 + (a1 - a0) * .45, r * T - 9)
    for i, c in enumerate(vx):
        for j in range(NH - 1):
            a0, a1 = (hy[j] + 2) * T, hy[j + 1] * T
            lamp((c + 2) * T + 7, a0 + (a1 - a0) * .75, -1, 0)
            lamp(c * T - 7, a0 + (a1 - a0) * .25, 1, 0)
    # traffic signal poles
    PH = 3.4
    for i in range(NV):
        for j in range(NH):
            cx, cy = (vx[i] + 1) * T, (hy[j] + 1) * T
            for d, (dx, dy) in enumerate(DIRS):
                pi_, pj = i - dx, j - dy            # the node this approach comes from
                if not (0 <= pi_ < NV and 0 <= pj < NH): continue
                x = cx - dx * (T + 8) - dy * (T + 8); y = cy - dy * (T + 8) + dx * (T + 8)
                t = tile(W, int(x // T), int(y // T))
                if t == WATER: continue
                z = RAISE if raised(t) else 0.0
                C.at(x, y).frustum((x * S, -y * S, z), (x * S, -y * S, z + PH), .08, .06, 6, 'pole', caps=True)
                W.signals.append((x, y, d * math.pi / 2, i, j, d, z + PH))
    # benches and bins
    for b in W.blocks:
        if b['type'] not in ('park', 'plaza'): continue
        for k in range(3):
            x = (b['x0'] + 1.4 + rng.random() * (b['x1'] - b['x0'] - 1.8)) * T; y = (b['y0'] + 1.4 + rng.random() * (b['y1'] - b['y0'] - 1.8)) * T
            mb = C.at(x, y); X, Y = x * S, -y * S; z = RAISE
            if k < 2:
                mb.box(X - .8, Y - .22, z + .40, X + .8, Y + .22, z + .46, 'wood', 1.6)
                mb.box(X - .8, Y + .18, z + .46, X + .8, Y + .24, z + .85, 'wood', 1.6)
                for sx in (-.65, .65): mb.box(X + sx - .04, Y - .18, z, X + sx + .04, Y + .2, z + .40, 'pole', None, 'b')
            else:
                mb.frustum((X, Y, z), (X, Y, z + .85), .24, .28, 8, 'pole', caps=True)

def write_data(W):
    f = lambda v: ('%.2f' % v).rstrip('0').rstrip('.')
    out = ['WAVECITY 1', 'T %d' % T, 'MAP %d %d' % (MW, MH)]
    out += [''.join(str(t) for t in row) for row in W.map]
    out.append('VX %d %s' % (len(W.vx), ' '.join(map(str, W.vx))))
    out.append('HY %d %s' % (len(W.hy), ' '.join(map(str, W.hy))))
    for b in W.blocks:
        out.append('BLOCK %d %d %d %d %d %d %s %s %s %s %s' % (b['i'], b['j'], b['x0'], b['x1'], b['y0'], b['y1'], f(b['cx']), f(b['cy']), b['dk'], b['type'], b['special'] or '-'))
    for bi, b in enumerate(W.blocks):
        for (x, y, a) in b['spots']: out.append('SPOT %d %s %s %s' % (bi, f(x), f(y), '%.4f' % a))
    for b in W.buildings:
        out.append('BLD %d %d %d %d %d %s %s' % (b['x'], b['y'], b['w'], b['h'], b['nf'], b['dk'], b['label'] or '-'))
    for (x, y, r, s, dk) in W.trees: out.append('TREE %s %s %s' % (f(x), f(y), f(r)))
    for k in ['safe', 'hospital', 'police', 'gun1', 'gun2', 'spray1', 'spray2', 'bank', 'garage', 'static', 'tide', 'gang', 'safeM']:
        out.append('LOC %s %s %s' % (k, f(W.L[k][0]), f(W.L[k][1])))
    for (kind, x, y, idx) in W.fixed: out.append('FIXED %s %s %s %d' % (kind, f(x), f(y), idx))
    for (x, y, h) in W.lamps: out.append('LAMP %s %s %s' % (f(x), f(y), f(h)))
    for (x, y, a, i, j, d, h) in W.signals: out.append('SIGNAL %s %s %s %d %d %d %s' % (f(x), f(y), '%.4f' % a, i, j, d, f(h)))
    with open(os.path.join(DATA, 'city.txt'), 'w') as fh:
        fh.write('\n'.join(out) + '\n')

def sanity(W):
    solid = lambda t: t in (BLDG, WATER)
    for k, (x, y) in W.L.items():
        assert not solid(tile(W, int(x // T), int(y // T))), 'LOC on solid tile: ' + k
    for (kind, x, y, idx) in W.fixed:
        assert not solid(tile(W, int(x // T), int(y // T)))
    assert sum(1 for f in W.fixed if f[0] == 'token') == 20 and sum(1 for f in W.fixed if f[0] == 'health') == 7 and sum(1 for f in W.fixed if f[0] == 'armor') == 4, 'pickup counts'
    for c in W.vx:
        for y in range(W.hy[0], W.hy[-1] + 2): assert W.map[y][c] == ROAD and W.map[y][c + 1] == ROAD, 'building on road'
    for r in W.hy:
        for x in range(W.vx[0], W.vx[-1] + 2): assert W.map[r][x] == ROAD and W.map[r + 1][x] == ROAD, 'building on road'
    # road connectivity (flood fill)
    roads = {(x, y) for y in range(MH) for x in range(MW) if W.map[y][x] == ROAD}
    seen = set(); st = [next(iter(roads))]
    while st:
        p = st.pop()
        if p in seen: continue
        seen.add(p)
        for dx, dy in DIRS:
            q = (p[0] + dx, p[1] + dy)
            if q in roads and q not in seen: st.append(q)
    assert seen == roads, 'road network not connected'
    # every walkable special marker must be reachable on foot from the safehouse
    walk = {(x, y) for y in range(MH) for x in range(MW) if not solid(W.map[y][x])}
    s0 = (int(W.L['safe'][0] // T), int(W.L['safe'][1] // T)); seen = set(); st = [s0]
    while st:
        p = st.pop()
        if p in seen: continue
        seen.add(p)
        for dx, dy in DIRS:
            q = (p[0] + dx, p[1] + dy)
            if q in walk and q not in seen: st.append(q)
    for k, (x, y) in W.L.items(): assert (int(x // T), int(y // T)) in seen, 'unreachable LOC ' + k
    for (kind, x, y, idx) in W.fixed: assert (int(x // T), int(y // T)) in seen, 'unreachable pickup'
    print('SANITY ok: %d blocks, %d buildings, %d trees, %d lamps, %d signals, vx=%s hy=%s' % (len(W.blocks), len(W.buildings), len(W.trees), len(W.lamps), len(W.signals), W.vx, W.hy))

def build_all(report):
    W = generate()
    C = Chunks()
    build_ground(W, C); build_markings(W, C); build_buildings(W, C); build_furniture(W, C); build_trees(W, C)
    sanity(W); write_data(W)
    root = make_root('city')
    for (cx, cy), mb in sorted(C.mb.items()):
        mb.to_object('chunk_%d_%d' % (cx, cy), root)
    sea = MB(); E = 1800.0; mid = MW * T * S / 2
    sea.face([(mid - E, -mid - E, -0.15), (mid + E, -mid - E, -0.15), (mid + E, -mid + E, -0.15), (mid - E, -mid + E, -0.15)], 'water',
             [(0, 0), (E / 10, 0), (E / 10, E / 10), (0, E / 10)])
    sea.to_object('sea', root)
    export_fbx(root); report.append(('city', tri_count(root)))
    return W
