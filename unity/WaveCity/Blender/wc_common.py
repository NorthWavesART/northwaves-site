"""Shared helpers for the Wave City Blender asset build (mesh builder, materials, export)."""
import bpy, bmesh, math, os

HERE = os.path.dirname(os.path.abspath(__file__))
RES = os.path.normpath(os.path.join(HERE, '..', 'Assets', 'WaveCity', 'Resources'))
MODELS, TEXTURES, DATA = (os.path.join(RES, d) for d in ('Models', 'Textures', 'Data'))
DOCS = os.path.normpath(os.path.join(HERE, '..', 'Docs'))
for d in (MODELS, TEXTURES, DATA, DOCS):
    os.makedirs(d, exist_ok=True)

# ---------------------------------------------------------------- material table
# name -> dict(col=(r,g,b,a) sRGB, metal, smooth, emis=(r,g,b) sRGB, tex, etex, flags)
MATS = {}

def hexc(h, a=1.0):
    h = h.lstrip('#')
    return (int(h[0:2], 16) / 255, int(h[2:4], 16) / 255, int(h[4:6], 16) / 255, a)

def defmat(name, col, metal=0.0, smooth=0.3, emis=(0, 0, 0), tex=None, etex=None, flags=()):
    if isinstance(col, str):
        col = hexc(col)
    if len(col) == 3:
        col = (*col, 1.0)
    MATS[name] = dict(col=col, metal=metal, smooth=smooth, emis=emis, tex=tex, etex=etex, flags=tuple(flags))

def s2l(c):
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4

def get_mat(name):
    """Blender material built from the table (Principled BSDF + textures, relative paths)."""
    m = bpy.data.materials.get(name)
    if m:
        return m
    d = MATS[name]
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    bsdf = next(n for n in nt.nodes if n.type == 'BSDF_PRINCIPLED')
    col = tuple(s2l(c) for c in d['col'][:3]) + (1.0,)
    bsdf.inputs['Base Color'].default_value = col
    bsdf.inputs['Metallic'].default_value = d['metal']
    bsdf.inputs['Roughness'].default_value = 1.0 - d['smooth']
    m.diffuse_color = d['col'][:3] + (d['col'][3],)
    if d['tex']:
        tn = nt.nodes.new('ShaderNodeTexImage')
        tn.image = load_img(d['tex'])
        tn.location = (-600, 300)
        mx = nt.nodes.new('ShaderNodeMix')
        mx.data_type = 'RGBA'; mx.blend_type = 'MULTIPLY'; mx.location = (-300, 300)
        mx.inputs[0].default_value = 1.0
        nt.links.new(tn.outputs['Color'], mx.inputs[6])
        mx.inputs[7].default_value = col
        nt.links.new(mx.outputs[2], bsdf.inputs['Base Color'])
    e = tuple(s2l(c) for c in d['emis']) + (1.0,)
    night = 'night' in d['flags']
    if any(d['emis']):
        bsdf.inputs['Emission Color'].default_value = e
        bsdf.inputs['Emission Strength'].default_value = 0.0 if night else 2.0
        if d['etex']:
            en = nt.nodes.new('ShaderNodeTexImage')
            en.image = load_img(d['etex'])
            en.location = (-600, -100)
            nt.links.new(en.outputs['Color'], bsdf.inputs['Emission Color'])
    if 'transparent' in d['flags']:
        bsdf.inputs['Alpha'].default_value = d['col'][3]
        try:
            m.surface_render_method = 'BLENDED'
        except Exception:
            pass
    return m

_imgs = {}
def load_img(base):
    if base in _imgs:
        return _imgs[base]
    p = os.path.join(TEXTURES, base + '.png')
    img = bpy.data.images.load(p)
    img.name = base
    _imgs[base] = img
    return img

def relink_images():
    """Make image paths relative to the saved .blend."""
    for img in bpy.data.images:
        if img.filepath:
            try:
                img.filepath = bpy.path.relpath(bpy.path.abspath(img.filepath))
            except Exception:
                pass

def write_material_table():
    lines = []
    f3 = lambda t: ','.join('%.3f' % v for v in t)
    for name in sorted(MATS):
        d = MATS[name]
        lines.append('|'.join([name, f3(d['col']), '%.2f' % d['metal'], '%.2f' % d['smooth'], f3(d['emis']),
                               d['tex'] or '-', d['etex'] or '-', ','.join(d['flags']) or '-']))
    with open(os.path.join(DATA, 'materials.txt'), 'w') as f:
        f.write('\n'.join(lines) + '\n')

# ---------------------------------------------------------------- mesh builder
class MB:
    """Accumulates faces (unshared verts) with per-face material and per-loop UVs."""
    def __init__(self):
        self.v = []; self.f = []; self.uv = []; self.fm = []; self.mats = []; self.tf = None

    def mi(self, name):
        if name not in MATS:
            raise KeyError('material not in table: ' + name)
        if name not in self.mats:
            self.mats.append(name)
        return self.mats.index(name)

    def face(self, pts, mat, uvs=None):
        b = len(self.v)
        if self.tf:
            pts = [self.tf(p) for p in pts]
        self.v.extend(pts)
        self.f.append(tuple(range(b, b + len(pts))))
        self.uv.extend(uvs if uvs else [(0.0, 0.0)] * len(pts))
        self.fm.append(self.mi(mat))

    def quad(self, a, b, c, d, mat, uvs=None):
        self.face([a, b, c, d], mat, uvs)

    def box(self, x0, y0, z0, x1, y1, z1, mat, uvs=None, skip='', top=None):
        """Axis-aligned box. uvs = metres per texture repeat (world-scaled) or None. skip: chars from 'tbnsew'."""
        s = uvs
        def U(a, b):
            return (a / s, b / s) if s else (0.0, 0.0)
        tm = top or mat
        if 't' not in skip: self.face([(x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1)], tm, [U(x0, y0), U(x1, y0), U(x1, y1), U(x0, y1)])
        if 'b' not in skip: self.face([(x0, y1, z0), (x1, y1, z0), (x1, y0, z0), (x0, y0, z0)], mat, [U(x0, y1), U(x1, y1), U(x1, y0), U(x0, y0)])
        if 's' not in skip: self.face([(x0, y0, z0), (x1, y0, z0), (x1, y0, z1), (x0, y0, z1)], mat, [U(x0, z0), U(x1, z0), U(x1, z1), U(x0, z1)])
        if 'e' not in skip: self.face([(x1, y0, z0), (x1, y1, z0), (x1, y1, z1), (x1, y0, z1)], mat, [U(y0, z0), U(y1, z0), U(y1, z1), U(y0, z1)])
        if 'n' not in skip: self.face([(x1, y1, z0), (x0, y1, z0), (x0, y1, z1), (x1, y1, z1)], mat, [U(-x1, z0), U(-x0, z0), U(-x0, z1), U(-x1, z1)])
        if 'w' not in skip: self.face([(x0, y1, z0), (x0, y0, z0), (x0, y0, z1), (x0, y1, z1)], mat, [U(-y1, z0), U(-y0, z0), U(-y0, z1), U(-y1, z1)])

    def frustum(self, c0, c1, r0, r1, n, mat, caps=True, axis='z', sx=1.0, sy=1.0, cap_mat=None):
        """Tapered n-gon prism from c0 to c1 along axis ('x','y','z'); sx, sy squash the section."""
        def P(c, r, k):
            a = 2 * math.pi * (k + 0.5) / n
            u, w = math.cos(a) * r * sx, math.sin(a) * r * sy
            if axis == 'z': return (c[0] + u, c[1] + w, c[2])
            if axis == 'y': return (c[0] + w, c[1], c[2] + u)
            return (c[0], c[1] + u, c[2] + w)
        for k in range(n):
            self.face([P(c0, r0, k), P(c0, r0, k + 1), P(c1, r1, k + 1), P(c1, r1, k)], mat)
        if caps:
            cm = cap_mat or mat
            if r1 > 1e-6: self.face([P(c1, r1, k) for k in range(n)], cm)
            if r0 > 1e-6: self.face([P(c0, r0, k) for k in range(n - 1, -1, -1)], cm)

    def sphere(self, c, rx, ry, rz, seg, rings, mat, zmin=-1.0, zmax=1.0):
        """Ellipsoid (optionally cut between unit heights zmin..zmax)."""
        import math as m_
        t0 = m_.acos(max(-1, min(1, zmax))); t1 = m_.acos(max(-1, min(1, zmin)))
        def P(i, j):
            th = t0 + (t1 - t0) * j / rings; ph = 2 * m_.pi * i / seg
            return (c[0] + rx * m_.sin(th) * m_.cos(ph), c[1] + ry * m_.sin(th) * m_.sin(ph), c[2] + rz * m_.cos(th))
        for j in range(rings):
            for i in range(seg):
                self.face([P(i, j + 1), P(i + 1, j + 1), P(i + 1, j), P(i, j)], mat)
        if zmin > -1: self.face([P(i, rings) for i in range(seg - 1, -1, -1)], mat)
        if zmax < 1: self.face([P(i, 0) for i in range(seg)], mat)

    def add_mesh(self, me, mat, tf):
        """Append an existing Blender mesh (e.g. converted text) with transform tf(p)."""
        for p in me.polygons:
            self.face([tf(tuple(me.vertices[i].co)) for i in p.vertices], mat)

    def to_object(self, name, parent=None, origin=(0, 0, 0), smooth=None, weld=False, recalc=False, coll=None):
        """Create a mesh object. origin: pivot (verts are shifted so the object sits at origin)."""
        me = bpy.data.meshes.new(name)
        ox, oy, oz = origin
        me.from_pydata([(x - ox, y - oy, z - oz) for x, y, z in self.v], [], self.f)
        for n in self.mats:
            me.materials.append(get_mat(n))
        me.polygons.foreach_set('material_index', self.fm)
        uvl = me.uv_layers.new(name='UVMap')
        flat = [c for uv in self.uv for c in uv]
        uvl.data.foreach_set('uv', flat)
        me.update()
        if weld or recalc:
            bm = bmesh.new(); bm.from_mesh(me)
            if weld:
                bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=0.0004)
                bmesh.ops.dissolve_degenerate(bm, edges=bm.edges, dist=0.0003)
            if recalc:
                bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
            bm.to_mesh(me); bm.free()
        if smooth is not None:
            me.polygons.foreach_set('use_smooth', [True] * len(me.polygons))
            me.set_sharp_from_angle(angle=math.radians(smooth))
        me.update()
        ob = bpy.data.objects.new(name, me)
        ob.location = origin
        (coll or bpy.context.scene.collection).objects.link(ob)
        if parent:
            ob.parent = parent
        return ob

def empty(name, loc=(0, 0, 0), parent=None, size=0.2):
    e = bpy.data.objects.new(name, None)
    e.empty_display_size = size
    e.location = loc
    bpy.context.scene.collection.objects.link(e)
    if parent:
        e.parent = parent
    return e

def make_root(name):
    r = empty(name, size=0.5)
    for n, p in (('_mo', (0, 0, 0)), ('_mx', (1, 0, 0)), ('_my', (0, 1, 0)), ('_mz', (0, 0, 1))):
        empty(n, p, r, 0.05)
    return r

def descendants(ob):
    out = []
    for c in ob.children:
        out.append(c); out.extend(descendants(c))
    return out

def tri_count(ob):
    n = 0
    for o in [ob] + descendants(ob):
        if o.type == 'MESH':
            n += sum(len(p.vertices) - 2 for p in o.data.polygons)
    return n

def export_fbx(root, filename=None):
    """Export root + descendants. The root is moved to the world origin for the export."""
    path = os.path.join(MODELS, (filename or root.name) + '.fbx')
    keep = tuple(root.location)
    root.location = (0, 0, 0)
    bpy.ops.object.select_all(action='DESELECT')
    obs = [root] + descendants(root)
    for o in obs:
        o.hide_set(False); o.select_set(True)
    for o in obs:
        assert '.' not in o.name, 'name clash before export: ' + o.name
    bpy.context.view_layer.objects.active = root
    bpy.context.view_layer.update()
    bpy.ops.export_scene.fbx(filepath=path, use_selection=True, object_types={'EMPTY', 'MESH'},
                             apply_unit_scale=True, apply_scale_options='FBX_SCALE_UNITS',
                             axis_forward='-Z', axis_up='Y', bake_space_transform=False,
                             mesh_smooth_type='OFF', use_mesh_modifiers=True, use_custom_props=False,
                             add_leaf_bones=False, bake_anim=False, path_mode='STRIP', embed_textures=False,
                             use_tspace=False, colors_type='NONE')
    root.location = keep
    return path

def stash(root, offset=(0, 0, 0)):
    """After export: prefix child names with the model name so the next model can reuse the clean names."""
    for o in descendants(root):
        o.name = root.name + '.' + o.name
        if o.type == 'MESH':
            o.data.name = o.name
    root.location = offset

def reset_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    _imgs.clear()
    import addon_utils
    addon_utils.enable('io_scene_fbx')

def save_blend(name):
    path = os.path.join(HERE, name)
    bpy.ops.wm.save_as_mainfile(filepath=path, compress=True)
    relink_images()
    bpy.ops.wm.save_mainfile(compress=True)
    for ext in ('1',):
        if os.path.exists(path + ext):
            os.remove(path + ext)
    return path
