"""Vehicles: lofted bodies with boolean wheel arches, separate wheels, light bars."""
import bpy, bmesh, math
from wc_common import MB, make_root, export_fbx, stash, tri_count, get_mat, descendants, empty

VEH_MATS = ['paint', 'glass', 'tire', 'rim', 'chrome', 'trim', 'light_head', 'light_tail', 'interior', 'plate', 'cargo', 'taxi_sign', 'light_red', 'light_blue']
P, G = 'paint', 'glass'

# stations: (f, zb, belt, top, wk, tumble, upper-side material, top material); f = 0 rear .. 1 front
ST = {
 'sedan': [(0, .36, .80, .84, .86, .03, P, P), (.02, .30, .84, .90, .97, .03, P, P), (.10, .26, .88, .93, 1, .03, P, P),
           (.20, .26, .90, .96, 1, .04, G, G), (.30, .26, .90, 1.40, 1, .17, G, P), (.44, .26, .90, 1.42, 1, .17, P, P),
           (.458, .26, .90, 1.42, 1, .17, G, P), (.58, .26, .90, 1.40, 1, .17, G, G), (.71, .26, .90, .98, 1, .05, P, P),
           (.90, .26, .82, .88, 1, .04, P, P), (.975, .30, .76, .80, .96, .04, P, P), (1, .36, .72, .74, .86, .03, P, P)],
 'compact': [(0, .36, .82, .86, .88, .03, P, P), (.02, .28, .86, .95, .98, .03, G, G), (.13, .26, .90, 1.44, 1, .15, G, P),
             (.36, .26, .90, 1.48, 1, .15, P, P), (.376, .26, .90, 1.48, 1, .15, G, P), (.56, .26, .90, 1.46, 1, .15, G, G),
             (.72, .26, .92, 1.0, 1, .05, P, P), (.92, .26, .84, .90, 1, .04, P, P), (.98, .30, .78, .82, .95, .04, P, P),
             (1, .36, .74, .76, .86, .03, P, P)],
 'sports': [(0, .34, .74, .78, .86, .03, P, P), (.03, .24, .80, .86, .98, .03, P, P), (.14, .22, .82, .88, 1, .04, G, G),
            (.34, .22, .80, 1.20, 1, .22, G, P), (.50, .22, .80, 1.20, 1, .22, G, G), (.64, .22, .80, .86, 1, .06, P, P),
            (.86, .22, .76, .81, 1, .05, P, P), (.97, .26, .60, .66, .95, .05, P, P), (1, .32, .56, .58, .84, .03, P, P)],
 'van': [(0, .40, 1.0, 1.92, .97, .06, P, P), (.02, .30, 1.05, 1.98, 1, .08, P, P), (.62, .30, 1.05, 2.0, 1, .08, P, P),
         (.635, .30, 1.05, 2.0, 1, .08, G, P), (.80, .30, 1.05, 1.96, 1, .10, G, G), (.90, .30, 1.08, 1.14, 1, .05, P, P),
         (.985, .34, .92, .98, .97, .04, P, P), (1, .40, .86, .90, .90, .03, P, P)],
 'swat': [(0, .50, 1.45, 2.20, .97, .05, P, P), (.02, .42, 1.45, 2.28, 1, .06, P, P), (.60, .42, 1.45, 2.30, 1, .06, P, P),
          (.615, .42, 1.45, 2.30, 1, .08, G, P), (.75, .42, 1.45, 2.24, 1, .10, G, G), (.82, .42, 1.45, 1.52, 1, .05, P, P),
          (.97, .46, 1.30, 1.38, .98, .04, P, P), (1, .52, 1.20, 1.26, .92, .03, P, P)],
 'truck': [(.66, .50, 1.35, 2.30, .98, .06, P, P), (.675, .45, 1.35, 2.35, 1, .08, G, P), (.84, .45, 1.35, 2.30, 1, .10, G, G),
           (.92, .45, 1.38, 1.46, 1, .05, P, P), (.985, .50, 1.15, 1.22, .97, .04, P, P), (1, .56, 1.05, 1.10, .90, .03, P, P)],
}
# type: (L, W, base profile, wheel radius, tyre width, front axle f, rear axle f)
SPEC = {
 'compact': (3.8, 2.0, 'compact', .30, .20, .80, .19), 'sedan': (4.4, 2.1, 'sedan', .32, .21, .81, .19),
 'sports': (4.4, 2.1, 'sports', .33, .25, .82, .17), 'van': (5.0, 2.4, 'van', .35, .23, .84, .20),
 'truck': (6.0, 2.6, 'truck', .46, .28, .86, .20), 'taxi': (4.4, 2.1, 'sedan', .32, .21, .81, .19),
 'police': (4.5, 2.1, 'sedan', .33, .22, .81, .19), 'swat': (5.4, 2.5, 'swat', .44, .30, .84, .20),
}
INFO = {}

def ring(s, L, w):
    f, zb, belt, top, wk, tum, up, topm = s
    y = (f - 0.5) * L
    crown = 0.03 if top - belt < 0.12 else 0.045
    if top - belt < 0.12:
        h = [(0, zb), (w - .10, zb), (w, zb + .10), (w, belt - .04), (w - .03, belt), (w - .06, (belt + top) / 2), (w - .12, top), (0, top + crown)]
    else:
        h = [(0, zb), (w - .10, zb), (w, zb + .10), (w, belt - .04), (w - .03, belt), (w - tum + .02, top - .06), (w - tum - .05, top), (0, top + crown)]
    pts = [(x * wk, y, z) for x, z in h] + [(-x * wk, y, z) for x, z in h[6:0:-1]]
    return pts

def loft(mb, L, w, st):
    rings = [ring(s, L, w) for s in st]
    for i in range(len(st) - 1):
        up, topm = st[i][6], st[i][7]
        bm = {0: 'trim', 1: P, 2: P, 3: P, 4: up, 5: P, 6: topm}
        a, b = rings[i], rings[i + 1]
        for k in range(14):
            band = k if k < 7 else 13 - k
            mb.face([a[k], a[(k + 1) % 14], b[(k + 1) % 14], b[k]], bm[band])
    mb.face(rings[0], P)
    mb.face(rings[-1][::-1], P)

def at(st, f):
    for a, b in zip(st[:-1], st[1:]):
        if a[0] <= f <= b[0]:
            t = (f - a[0]) / (b[0] - a[0] + 1e-9)
            return dict(zb=a[1] + (b[1] - a[1]) * t, belt=a[2] + (b[2] - a[2]) * t, top=a[3] + (b[3] - a[3]) * t, wk=a[4] + (b[4] - a[4]) * t)
    s = st[0] if f < st[0][0] else st[-1]
    return dict(zb=s[1], belt=s[2], top=s[3], wk=s[4])

def new_mb():
    mb = MB(); mb.mats = list(VEH_MATS); return mb

def wheel(root, name, x, y, r, tw):
    mb = MB()
    h = tw / 2
    mb.frustum((-h, 0, 0), (-h + .035, 0, 0), r - .035, r, 20, 'tire', axis='x', caps=False)
    mb.frustum((-h + .035, 0, 0), (h - .035, 0, 0), r, r, 20, 'tire', axis='x', caps=False)
    mb.frustum((h - .035, 0, 0), (h, 0, 0), r, r - .035, 20, 'tire', axis='x', caps=False)
    rr = r * 0.66
    for s in (-1, 1):   # side walls + rim on both faces so one mesh works on either side
        mb.frustum((s * h, 0, 0), (s * (h - .02), 0, 0), r - .035, rr, 20, 'tire', axis='x', caps=False)
        mb.frustum((s * (h - .02), 0, 0), (s * (h - .045), 0, 0), rr, rr * .82, 20, 'rim', axis='x', caps=False)
        mb.frustum((s * (h - .045), 0, 0), (s * (h - .045), 0, 0), rr * .82, 0.0, 20, 'rim', axis='x', caps=False)
        mb.frustum((s * (h - .045), 0, 0), (s * (h - .005), 0, 0), rr * .26, rr * .2, 10, 'chrome', axis='x', caps=True)
        for k in range(5):   # spokes
            a = 2 * math.pi * k / 5
            ca, sa = math.cos(a), math.sin(a)
            p = lambda u, v, xx: (xx, u * ca - v * sa, u * sa + v * ca)
            x0, x1 = (s * (h - .045), s * (h - .022))
            pts = [(rr * .2, -.035), (rr * .84, -.05), (rr * .84, .05), (rr * .2, .035)]
            lo = [p(u, v, x0) for u, v in pts]; hi = [p(u, v, x1) for u, v in pts]
            mb.face(hi, 'rim')
            for q in range(4):
                mb.face([lo[q], lo[(q + 1) % 4], hi[(q + 1) % 4], hi[q]], 'rim')
    ob = mb.to_object(name, root, origin=(0, 0, 0), smooth=38, weld=True, recalc=True)
    ob.location = (x, y, r)
    return ob

def compact_materials(me):
    used = sorted({p.material_index for p in me.polygons})
    names = [me.materials[i].name for i in used]
    remap = {old: new for new, old in enumerate(used)}
    idx = [remap[p.material_index] for p in me.polygons]
    me.materials.clear()
    for n in names:
        me.materials.append(get_mat(n))
    me.polygons.foreach_set('material_index', idx)

def build_vehicle(kind):
    L, W, prof, r, tw, ff, fr = SPEC[kind]
    w = W / 2 - 0.09
    st = ST[prof]
    root = make_root('veh_' + kind)
    yF, yR = (ff - .5) * L, (fr - .5) * L
    wx = w - tw / 2 - 0.015
    # ---- body shell + boolean wheel arches
    mb = new_mb(); loft(mb, L, w, st)
    shell = mb.to_object('shell_tmp', None, weld=True, recalc=True)
    cut = new_mb()
    arches = [(yF, 1), (yF, -1)] + ([] if kind == 'truck' else [(yR, 1), (yR, -1)])
    for y, s in arches:
        x0, x1 = sorted((s * (w - .36), s * (w + .25)))
        cut.frustum((x0, y, r), (x1, y, r), r + .065, r + .065, 18, 'trim', axis='x')
    cutter = cut.to_object('cut_tmp', None, weld=True, recalc=True)
    md = shell.modifiers.new('arches', 'BOOLEAN'); md.operation = 'DIFFERENCE'; md.object = cutter; md.solver = 'EXACT'
    bpy.context.view_layer.update()
    dg = bpy.context.evaluated_depsgraph_get()
    body_me = bpy.data.meshes.new_from_object(shell.evaluated_get(dg))
    # ---- details
    d = new_mb()
    F, R = at(st, 1.0), at(st, st[0][0])
    yf, yr = L / 2, (st[0][0] - .5) * L
    fw, rw = w * F['wk'], w * R['wk']
    # bumpers
    d.box(-fw - .05, yf - .16, F['zb'] - .03, fw + .05, yf + .045, F['zb'] + .17, 'trim')
    d.box(-rw - .05, yr - .045, R['zb'] - .03, rw + .05, yr + .16, R['zb'] + .17, 'trim')
    d.box(-.24, yf + .045, F['zb'] + .02, .24, yf + .056, F['zb'] + .13, 'plate')
    d.box(-.24, yr - .056, R['zb'] + .02, .24, yr - .045, R['zb'] + .13, 'plate')
    # lights + grille
    hz1 = F['belt'] - .02; hz0 = hz1 - (.15 if prof != 'sports' else .09)
    for s in (-1, 1):
        x0, x1 = sorted((s * fw * .48, s * fw * .93))
        d.box(x0, yf - .08, hz0, x1, yf + .014, hz1, 'light_head')
        x0, x1 = sorted((s * rw * .50, s * rw * .95))
        tz1 = R['belt'] - .02 if prof not in ('van', 'swat') else R['zb'] + .75
        tz0 = tz1 - (.13 if prof not in ('van', 'swat') else .38)
        if prof in ('van', 'swat'):
            x0, x1 = sorted((s * rw * .80, s * rw * .97))
        if kind != 'truck':
            d.box(x0, yr - .014, tz0, x1, yr + .08, tz1, 'light_tail')
    gz0 = F['zb'] + .19
    d.box(-fw * .42, yf - .05, gz0, fw * .42, yf + .01, max(gz0 + .06, hz1 - .02), 'trim')
    # mirrors, handles, door seams
    fc = next(s[0] for s in st if s[7] == G and s[0] > .4)      # windshield top station
    cowl = next(s for s in st if s[0] > fc)
    my = (cowl[0] - .5) * L - .12
    for s in (-1, 1):
        x0, x1 = sorted((s * (w - .03), s * (W / 2)))
        d.box(x0, my - .05, cowl[2] + .01, x1, my + .05, cowl[2] + .13, P)
    doors = {'sedan': [.305, .455, .70], 'compact': [.19, .37, .71], 'sports': [.36, .63], 'van': [.30, .63, .89], 'swat': [.30, .61, .81], 'truck': [.68, .91]}[prof]
    for fdoor in doors:
        a = at(st, fdoor); y = (fdoor - .5) * L
        for s in (-1, 1):
            x0, x1 = sorted((s * (w - .001), s * (w + .004)))
            d.box(x0, y - .007, a['zb'] + .13, x1, y + .007, a['belt'] - .05, 'trim')
    for fdoor in doors[:-1]:
        a = at(st, fdoor + .03); y = (fdoor + .035 - .5) * L
        for s in (-1, 1):
            x0, x1 = sorted((s * (w - .001), s * (w + .016)))
            d.box(x0, y, a['belt'] - .13, x1, y + .13, a['belt'] - .10, 'chrome')
    # interior shelf + seats (visible through the glass)
    cab0 = next(s[0] for s in st if s[6] == G or s[7] == G)
    y0, y1 = (cab0 - .5) * L + .12, (cowl[0] - .5) * L - .02
    belt = cowl[2]
    d.box(-w + .10, y0, belt - .22, w - .10, y1, belt - .05, 'interior')
    rows = [y1 - .95] + ([y1 - 1.85] if prof in ('sedan', 'compact') else [])
    for ry in rows:
        if ry < y0 + .05: continue
        for s in (-1, 1):
            d.box(s * .40 - .22, ry - .08, belt - .05, s * .40 + .22, ry + .08, belt + .26, 'interior')
            d.box(s * .40 - .10, ry - .05, belt + .26, s * .40 + .10, ry + .05, belt + .40, 'interior')
    d.box(-w + .14, y1 - .30, belt - .05, w - .14, y1, belt + .03, 'interior')   # dashboard
    # type specific
    roof = at(st, {'sedan': .44, 'compact': .36, 'sports': .42, 'van': .40, 'swat': .40, 'truck': .76}[prof])
    lightbar = None
    if kind == 'sports':
        for s in (-1, 1):
            d.box(s * (w - .22) - .03, yr + .08, R['top'] - .01, s * (w - .22) + .03, yr + .16, R['top'] + .16, 'trim')
            d.frustum((s * .35, yr - .06, R['zb'] + .02), (s * .35, yr + .1, R['zb'] + .02), .045, .045, 8, 'chrome', axis='y')
        d.box(-w + .06, yr + .02, R['top'] + .16, w - .06, yr + .26, R['top'] + .20, P)
    if kind == 'taxi':
        y = (.44 - .5) * L
        d.box(-.26, y - .09, roof['top'] + .03, .26, y + .09, roof['top'] + .20, 'taxi_sign')
        d.box(-.30, y - .11, roof['top'] + .02, .30, y + .11, roof['top'] + .05, 'trim')
    if kind == 'police':
        a = at(st, .40)
        for s in (-1, 1):   # door band
            x0, x1 = sorted((s * (w - .001), s * (w + .003)))
            d.box(x0, (.305 - .5) * L + .02, a['zb'] + .30, x1, (.70 - .5) * L - .02, a['zb'] + .44, 'trim')
        d.box(-fw - .08, yf + .03, F['zb'] - .01, fw + .08, yf + .10, F['zb'] + .12, 'trim')   # push bar
    if kind == 'van':
        for s in (-1, 1):
            x0, x1 = sorted((s * .08, s * (rw - .16)))
            d.box(x0, yr - .012, 1.25, x1, yr + .05, 1.72, G)
        d.box(-.012, yr - .008, R['zb'] + .2, .012, yr + .05, 1.9, 'trim')
    if kind == 'swat':
        d.box(-fw - .10, yf + .04, F['zb'] - .08, fw + .10, yf + .12, F['zb'] + .30, 'trim')
        for s in (-1, 1):
            d.box(s * fw * .55 - .03, yf + .04, F['zb'] + .30, s * fw * .55 + .03, yf + .12, F['belt'] + .02, 'trim')
            x0, x1 = sorted((s * w, s * (w + .16)))
            d.box(x0, yR + r + .25, .40, x1, yF - r - .25, .46, 'trim')      # side steps
        d.box(-.45, -.9, roof['top'] + .03, .45, .1, roof['top'] + .10, 'trim')   # roof hatch
        for s in (-1, 1):
            x0, x1 = sorted((s * .10, s * (rw - .2)))
            d.box(x0, yr - .012, 1.55, x1, yr + .05, 1.85, G)
    if kind == 'truck':
        cab_back = (st[0][0] - .5) * L
        d.box(-.48, -L / 2 + .15, .52, .48, cab_back + .2, .92, 'trim')                     # frame
        d.box(-w, -L / 2 + .04, .92, w, cab_back - .10, 2.78, 'cargo')                       # cargo box
        d.box(-w - .012, -L / 2 + .04, .92, w + .012, cab_back - .10, 1.0, 'trim')
        d.box(-w + .05, -L / 2 + .028, 1.0, w - .05, -L / 2 + .04, 2.70, 'chrome')          # roller door
        d.box(-w, -L / 2 - .02, .50, w, -L / 2 + .10, .68, 'trim')                           # rear bar
        for s in (-1, 1):
            x0, x1 = sorted((s * (w - tw - .06), s * (w + .01)))
            d.box(x0, yR - r - .12, 2 * r + .06, x1, yR + r + .12, 2 * r + .12, 'trim')     # mud guards
            x0, x1 = sorted((s * w * .55, s * w * .95))
            d.box(x0, -L / 2 - .03, .54, x1, -L / 2 - .018, .64, 'light_tail')
            d.box(s * (w - .25) - .09, cab_back + .25, .55, s * (w - .25) + .09, cab_back + .9, .85, 'chrome')  # tanks
    if kind in ('police', 'swat'):
        lb = MB()
        y = (.44 - .5) * L if kind == 'police' else (.70 - .5) * L
        hw = .52 if kind == 'police' else .40
        zt = roof['top'] + .04
        lb.box(-hw, -.11, 0, hw, .11, .04, 'trim')
        lb.box(-hw + .02, -.09, .04, -.06, .09, .15, 'light_red')
        lb.box(.06, -.09, .04, hw - .02, .09, .15, 'light_blue')
        lb.box(-.06, -.07, .04, .06, .07, .13, 'chrome')
        lightbar = lb.to_object('lightbar', root, smooth=None, weld=True, recalc=True)
        lightbar.location = (0, y, zt)
    det = d.to_object('det_tmp', None, weld=True, recalc=True)
    # ---- join shell + details into "body"
    bm = bmesh.new(); bm.from_mesh(body_me); bm.from_mesh(det.data)
    bmesh.ops.triangulate(bm, faces=[f for f in bm.faces if len(f.verts) > 4])
    me = bpy.data.meshes.new('body'); bm.to_mesh(me); bm.free()
    for n in VEH_MATS: me.materials.append(get_mat(n))
    compact_materials(me)
    me.polygons.foreach_set('use_smooth', [True] * len(me.polygons))
    me.set_sharp_from_angle(angle=math.radians(32))
    body = bpy.data.objects.new('body', me); bpy.context.scene.collection.objects.link(body); body.parent = root
    for o in (shell, cutter, det):
        m = o.data; bpy.data.objects.remove(o); bpy.data.meshes.remove(m)
    bpy.data.meshes.remove(body_me)
    # ---- wheels
    for n, x, y in (('wheel_fl', -wx, yF), ('wheel_fr', wx, yF), ('wheel_rl', -wx, yR), ('wheel_rr', wx, yR)):
        wheel(root, n, x, y, r, tw)
    # ---- attachment points for the game
    seat_y = rows[0] - .05
    empty('seat', (-.40, seat_y, belt + .33), root, 0.1)
    lz = (hz0 + hz1) / 2
    empty('light_fl', (-fw * .70, yf + .02, lz), root, 0.06); empty('light_fr', (fw * .70, yf + .02, lz), root, 0.06)
    if kind == 'truck': tx, tzc, ty = w * .75, .59, -L / 2 - .03
    else: tx, tzc, ty = (rw * (.885 if prof in ('van', 'swat') else .725)), (tz0 + tz1) / 2, yr - .02
    empty('light_rl', (-tx, ty, tzc), root, 0.06); empty('light_rr', (tx, ty, tzc), root, 0.06)
    INFO[kind] = dict(seat=(-.40, round(seat_y, 3), round(belt + .33, 3)), lf=(round(fw * .70, 3), round(yf + .02, 3), round(lz, 3)), lr=(round(tx, 3), round(ty, 3), round(tzc, 3)),
                      L=L, W=W, r=r, tw=tw, wx=round(wx, 3), yF=round(yF, 3), yR=round(yR, 3),
                      H=round(max(s[3] for s in st) + (0.5 if kind == 'truck' else 0), 2),
                      lightbar=tuple(round(v, 3) for v in lightbar.location) if lightbar else None)
    return root

def build_all(report):
    for k, kind in enumerate(['compact', 'sedan', 'sports', 'taxi', 'police', 'van', 'swat', 'truck']):
        r = build_vehicle(kind)
        export_fbx(r); report.append((r.name, tri_count(r))); stash(r, (k * 3.2, 0, 0))
