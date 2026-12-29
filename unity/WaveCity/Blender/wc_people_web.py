"""Packs the people for the browser game (../../../people/*.js). Run after wc_people.py:
  WC_ROCKETBOX=<rocketbox folder> python wc_people_web.py <out folder> [name ...] | anim | guns | life
<name>.js holds the mesh and everyday textures, hd/<name>.js the sharp ones for the character being played.
Each file calls WCP(name, data). Everything is base64 inside a script, so the game also works from file://.
Coordinates: Blender (x right, y forward, z up) becomes (y, z, x), i.e. the game's x forward, y up, z right."""
import sys, os, io, json, base64
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy, numpy as np
from mathutils import Quaternion, Vector
from mathutils.bvhtree import BVHTree
import wc_common as C, struct, glob, math
import wc_people as WP

FACE = ['LEye', 'REye', 'LEyeBlinkTop', 'REyeBlinkTop', 'LEyeBlinkBottom', 'REyeBlinkBottom', 'LMouthCorner', 'RMouthCorner', 'MJaw', 'LCheek', 'RCheek', 'LInnerEyebrow', 'RInnerEyebrow']

def b64(b): return base64.b64encode(b).decode()
def write(out, name, d):
    p = os.path.join(out, name + '.js'); open(p, 'w').write('WCP(%s,%s)' % (json.dumps(name), json.dumps(d, separators=(',', ':')))); print('WEB', name, os.path.getsize(p) // 1024, 'kB')
def cyc(v): return [v[1], v[2], v[0]]

def table():
    T = open(os.path.join(C.DATA, 'people.txt')).read().split('\n'); body = T[1][5:].split('|'); fing = T[2][8:].split('|'); npc = {}
    for i, l in enumerate(T):
        if l.startswith('NPC '):
            q = l.split(); v = [float(x) for x in T[i + 1].split()[1:]]
            npc[q[1]] = dict(role=q[2], fem=q[3] == 'f', pz=float(q[4]), rest=[Quaternion(v[k:k + 4]) for k in range(0, len(v), 4)])
    return body, fing, npc

def clips(nb, nf):
    D = open(os.path.join(C.DATA, 'people_anim.bytes'), 'rb').read(); o = 12; n = struct.unpack_from('<i', D, 4)[0]; out = {}
    for _ in range(n):
        l = struct.unpack_from('<i', D, o)[0]; name = D[o + 4:o + 4 + l].decode(); o += 4 + l
        fr = struct.unpack_from('<i', D, o)[0]; o += 12
        first = [Quaternion([v / 32767 for v in struct.unpack_from('<4h', D, o + 12 + 8 * i)]) for i in range(nb)]
        o += fr * (12 + 8 * nb); out[name] = (first, [Quaternion([v / 32767 for v in struct.unpack_from('<4h', D, o + 8 * i)]) for i in range(nf)]); o += 8 * nf
    return out

def enc(im, q):
    f = io.BytesIO(); im.save(f, 'WEBP', quality=q, method=6); return 'data:image/webp;base64,' + b64(f.getvalue())

def source(name, mat):
    """The original textures of one material: colour, normal, specular (PIL images or None)."""
    from PIL import Image
    folder = os.path.join(os.environ['WC_ROCKETBOX'], 'Assets/Avatars', WP.PEOPLE[name][0]); files = {os.path.basename(f).lower(): f for f in glob.glob(folder + '/Textures/*.tga')}
    key = mat[4:].lower().replace('equpiment', 'equipment'); 
    def g(k):
        if key + k not in files: return None
        try: im = Image.open(files[key + k]); im.load(); return im
        except OSError: print('unreadable', key + k); return None
    return g('_color.tga'), g('_normal.tga'), g('_specular.tga')

def fit(im, size):
    from PIL import Image
    return im.resize([max(1, round(v * size / max(im.size))) for v in im.size], Image.LANCZOS) if max(im.size) > size else im

def colour(mat, src, rel, size):
    """Colour at up to 2048 px. Uses the cleaned 1024 px version wherever that differs from the source (painted-out prints, colour under hair)."""
    from PIL import Image, ImageChops, ImageFilter
    p = next(os.path.join(C.TEXTURES, rel + e) for e in ('.jpg', '.png') if os.path.exists(os.path.join(C.TEXTURES, rel + e))); clean = Image.open(p)
    if size <= max(clean.size): return fit(clean, size)
    if clean.mode == 'RGBA':
        big = clean.convert('RGB').resize(src.size, Image.LANCZOS); a = src.convert('RGBA').getchannel('A'); big.paste(src.convert('RGB'), (0, 0), a.point(lambda v: 255 if v > 90 else 0)); big.putalpha(a); return fit(big, size)
    src = src.convert('RGB'); small = fit(src, max(clean.size)); un = WP.unbrand(mat[4:], small.copy()); d = ImageChops.difference(small, un).convert('L').point(lambda v: 255 if v > 0 else 0)
    if d.getbbox():
        m = d.filter(ImageFilter.MaxFilter(5)).filter(ImageFilter.GaussianBlur(1)).resize(src.size, Image.BILINEAR); src = src.copy(); src.paste(un.resize(src.size, Image.LANCZOS), (0, 0), m)
    return fit(src, size)

def occlusion(me, cut):
    """How open each vertex is to the sky, 0..1, from rays against the opaque parts of the body."""
    me.calc_loop_triangles(); vs = [v.co.copy() for v in me.vertices]; tr = [tuple(t.vertices) for t in me.loop_triangles if t.material_index not in cut]; return BVHTree.FromPolygons(vs, tr)
DIRS = []
for i in range(48):
    z = (i + .5) / 48; a = i * 2.399963; q = math.sqrt(1 - z * z); DIRS.append(Vector((q * math.cos(a), q * math.sin(a), z)))
def ao_of(me, tree):
    nn = [Vector((0, 0, 0)) for _ in me.vertices]; ln = me.corner_normals
    for l in me.loops: nn[l.vertex_index] += ln[l.index].vector
    out = []
    for v in me.vertices:
        n = nn[v.index]; n = n.normalized() if n.length > .1 else v.normal; Q = Vector((0, 0, 1)).rotation_difference(n); o = v.co + n * .0015; hit = tot = 0
        for d in DIRS:
            w = d.z; tot += w; h = tree.ray_cast(o, Q @ d, .28)
            if h[0] is not None: hit += w * (1 - h[3] / .28) ** .7
        out.append(1 - hit / tot)
    return out

def pack(me, vg, joints, fix, nb, mats, tree):
    """Splits vertices by (vertex, uv, normal) and returns the buffers, triangles grouped by material."""
    me.calc_loop_triangles(); uv = me.uv_layers.active.data; ln = me.corner_normals; idx = {}; P, N, U, J, W, A = [], [], [], [], [], []; ao = ao_of(me, tree); tri = [[] for _ in mats]
    for t in me.loop_triangles:
        for li in t.loops:
            vi = me.loops[li].vertex_index; u = uv[li].uv; n = ln[li].vector
            k = (vi, round(u[0], 4), round(u[1], 4), round(n[0], 1), round(n[1], 1), round(n[2], 1)); i = idx.get(k)
            if i is None:
                i = idx[k] = len(P) // 3; w = {}; pos = Vector((0, 0, 0)); nn = Vector((0, 0, 0)); co = me.vertices[vi].co; tot = 0
                for g in me.vertices[vi].groups:
                    if g.weight <= 0: continue
                    b, R, T = fix[vg[g.group]]; w[b] = w.get(b, 0) + g.weight; tot += g.weight
                    pos += g.weight * (R @ co + T if R else co); nn += g.weight * (R @ n if R else n)
                pos /= tot; nn.normalize(); top = sorted(w.items(), key=lambda x: -x[1])[:4]; s = sum(x[1] for x in top); top += [(0, 0)] * (4 - len(top))
                ww = [round(x[1] / s * 255) for x in top]; ww[0] += 255 - sum(ww)
                P += cyc(pos); N += [round(v * 127) for v in cyc(nn)]; U += [u[0], u[1]]; J += [x[0] for x in top]; W += ww; A += [round(ao[vi] * 255), round(255 * sum(v for b, v in w.items() if b in (nb, nb + 1)) / tot)]
            tri[t.material_index].append(i)
    P = np.array(P, np.float32); assert len(P) / 3 < 65536 and abs(P).max() < 3.2
    return dict(n=len(P) // 3, p=b64((P * 10000).round().astype(np.int16).tobytes()), nr=b64(np.array(N, np.int8).tobytes()), uv=b64(np.array(U, np.float32).tobytes()),
                j=b64(np.array(J, np.uint8).tobytes()), w=b64(np.array(W, np.uint8).tobytes()), a=b64(np.array(A, np.uint8).tobytes()), i=b64(np.concatenate([np.array(t, np.uint16) for t in tri]).tobytes()), g=[len(t) for t in tri])

def person(out, name, body, fing, npc, clip):
    d = npc[name]; C.reset_scene(); bpy.ops.import_scene.fbx(filepath=os.path.join(C.MODELS, 'npc_%s.fbx' % name)); bpy.context.view_layer.update()
    arm = next(o for o in bpy.data.objects if o.type == 'ARMATURE'); ms = [o for o in bpy.data.objects if o.type == 'MESH']; assert len(ms) == 1
    ob = ms[0]; M = arm.matrix_world; J = {b.name: M @ b.head_local for b in arm.data.bones}
    # delta rotation / translation of every bone in the relaxed idle hand, relative to its hand
    first, fq = clip['f_idle' if d['fem'] else 'm_idle']; R = {}
    for i, n in enumerate(body): R[n] = first[i] @ d['rest'][i].inverted()
    for i, n in enumerate(fing): R[n] = fq[i] @ d['rest'][len(body) + i].inverted()
    fix = {}; X = {}
    for b in arm.data.bones:                   # parents come first
        n = b.name
        if n in body: fix[n] = (body.index(n), None, None); X[n] = J[n]; continue
        p = b.parent.name; f = n[6:]
        if f in FACE: fix[n] = (len(body) + FACE.index(f), None, None); continue
        if n in fing:
            hand = next(q for q in body if q.endswith(n[6] + ' Hand')); rel = lambda q: R[hand].inverted() @ R[q]
            X[n] = J[n] if p == hand else X[p] + rel(p) @ (J[n] - J[p])
            q = rel(n); fix[n] = (body.index(hand), q, X[n] - q @ J[n])
        else: fix[n] = (fix[p][0], None, None)
    me = ob.data; me.transform(ob.matrix_world); vg = [g.name for g in ob.vertex_groups]; mats = [s.material.name.split('.')[0] for s in ob.material_slots]
    tree = occlusion(me, {i for i, m in enumerate(mats) if 'opacity' in m.lower()}); lods = [pack(me, vg, J, fix, len(body), mats, tree)]
    ob.modifiers.clear(); ob.parent = None; ob.matrix_world.identity(); md = ob.modifiers.new('d', 'DECIMATE'); md.ratio = 0.3
    lods.append(pack(bpy.data.meshes.new_from_object(ob.evaluated_get(bpy.context.evaluated_depsgraph_get())), vg, J, fix, len(body), mats, tree))
    T = {l.split('|')[0]: l.strip().split('|') for l in open(os.path.join(C.DATA, 'people_materials.txt'))}; mm = []
    from PIL import Image; hd = []
    for m in mats:
        t = T[m]; cut = 'cutout' in t[7]; big = m.endswith(('_head', '_body')); col, nrm, spec = source(name, m); h = {}
        e = dict(c=enc(colour(m, col, t[5], 1024 if big or cut else 512), 84), r=round(1 - float(t[3]), 2)); h['c'] = enc(colour(m, col, t[5], 2048), 76)
        if cut: e['cut'] = 1
        if m.endswith('_head'): e['head'] = 1
        if nrm and not cut: nrm = nrm.convert('RGB'); e['n'] = enc(fit(nrm, 512), 82); h['n'] = enc(fit(nrm, 1024), 78)
        if spec and not cut:
            sp = spec.convert('L'); e['s'] = enc(fit(sp, 256), 80); h['s'] = enc(fit(sp, 512), 80); v = np.asarray(fit(sp, 256), np.float32); print('SPEC', m, [round(float(x)) for x in np.percentile(v, [5, 50, 95, 99.5])])
        mm.append(e); hd.append(h)
    fj = [round(v, 4) for f in FACE for v in cyc(J['Bip01 ' + f])] if 'Bip01 LEye' in J else None
    os.makedirs(os.path.join(out, 'hd'), exist_ok=True); p = os.path.join(out, 'hd', name + '.js'); open(p, 'w').write('WCH(%s,%s)' % (json.dumps(name), json.dumps(hd, separators=(',', ':')))); print('HD', name, os.path.getsize(p) // 1024, 'kB')
    par = [body.index(arm.data.bones[n].parent.name) if arm.data.bones[n].parent else -1 for n in body]
    write(out, name, dict(role=d['role'], fem=int(d['fem']), face=fj, pz=d['pz'], joints=[round(v, 4) for n in body for v in cyc(J[n])], parent=par,
                          restInv=[round(v, 5) for i in range(len(body)) for q in [d['rest'][i].inverted()] for v in (q.y, q.z, q.x, q.w)], lods=lods, mats=mm))

def guns(out):
    o = {}
    for g in ('pistol', 'smg', 'shotgun'):
        C.reset_scene(); bpy.ops.import_scene.fbx(filepath=os.path.join(C.MODELS, 'wpn_%s.fbx' % g)); bpy.context.view_layer.update(); P, N, K = [], [], []
        for ob in [x for x in bpy.data.objects if x.type == 'MESH']:
            me = ob.data; me.transform(ob.matrix_world); me.calc_loop_triangles()
            for t in me.loop_triangles:
                grip = 'grip' in ob.material_slots[t.material_index].material.name
                for li in t.loops: P += [round(v, 4) for v in cyc(me.vertices[me.loops[li].vertex_index].co)]; N += [round(v, 2) for v in cyc(me.corner_normals[li].vector)]; K.append(int(grip))
        o[g] = dict(p=P, n=N, k=K)
    write(out, 'guns', o)

# extra clips for the browser game only: street life and the club
LIFE = {'%s_%s' % (g, n): ('static/' + f, 1, last, step, 'loop') for g, n, f, last, step in [
    ('f', 'dance', 'f_dancing_cool', 420, 2), ('f', 'dance2', 'f_dancing_neutral', 420, 2), ('m', 'dance', 'm_dancing_cool', 420, 2), ('m', 'dance2', 'm_dancing_neutral', 420, 2),
    ('f', 'talk', 'f_gestic_talk_relaxed_01', 300, 3), ('m', 'talk', 'm_gestic_talk_relaxed_01', 300, 3), ('f', 'listen', 'f_gestic_listen_neutral_01', 300, 3), ('m', 'listen', 'm_gestic_listen_neutral_01', 300, 3),
    ('f', 'phone', 'f_cell_phone_textmessage', 300, 3), ('m', 'phone', 'm_cell_phone_textmessage', 300, 3)]}
def life(out):
    import tempfile
    keep, WP.CLIPS, C.DATA = C.DATA, LIFE, tempfile.mkdtemp()
    try: WP.bake(os.environ['WC_ROCKETBOX']); write(out, 'anim2', dict(nf=30, data=b64(open(os.path.join(C.DATA, 'people_anim.bytes'), 'rb').read())))
    finally: C.DATA = keep

if __name__ == '__main__':
    out = sys.argv[1]; os.makedirs(out, exist_ok=True); body, fing, npc = table()
    for a in sys.argv[2:] or list(npc) + ['anim', 'guns', 'life']:
        if a == 'guns': guns(out)
        elif a == 'life': life(out)
        elif a == 'anim': write(out, 'anim', dict(bones=body, nf=len(fing), data=b64(open(os.path.join(C.DATA, 'people_anim.bytes'), 'rb').read()), who={k: [v['role'], int(v['fem'])] for k, v in npc.items()}))
        else: person(out, a, body, fing, npc, clips(len(body), len(fing)))
