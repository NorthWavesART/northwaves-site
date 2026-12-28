"""Realistic people: converts Microsoft Rocketbox avatars and motion capture (MIT licence) for the game.

  git clone https://github.com/microsoft/Microsoft-Rocketbox
  python wc_people.py <rocketbox folder> npc <name> ...   convert characters (no names = all)
  python wc_people.py <rocketbox folder> clips            bake the animation clips
  python wc_people.py <rocketbox folder> tex              redo only the hair textures
  python wc_people.py <rocketbox folder> table            write Data/people.txt and the material lines

Each character becomes Models/npc_<name>.fbx: a skinned mesh in metres, facing +Y, with the usual
_mo/_mx/_my/_mz markers. Bone rotations are stored in model space, so the game can play them
whatever axis conversion the Unity importer applies.
"""
import sys, os, glob, json, math, struct
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy
from mathutils import Matrix, Quaternion, Vector
import wc_common as C

PEOPLE = {  # name: (Rocketbox avatar, role)
    'hero': ('Adults/Female_Adult_08', 'hero'),
    'f1': ('Adults/Female_Adult_01', 'civ'), 'f2': ('Adults/Female_Adult_03', 'civ'), 'f3': ('Adults/Female_Adult_07', 'civ'),
    'f4': ('Adults/Female_Adult_11', 'civ'), 'f5': ('Adults/Female_Adult_13', 'civ'), 'f6': ('Adults/Female_Adult_17', 'civ'),
    'f7': ('Professions/Business_Female_01', 'civ'),
    'm1': ('Adults/Male_Adult_04', 'civ'), 'm2': ('Adults/Male_Adult_06', 'civ'), 'm3': ('Adults/Male_Adult_09', 'civ'),
    'm4': ('Adults/Male_Adult_12', 'civ'), 'm5': ('Adults/Male_Adult_16', 'civ'), 'm6': ('Adults/Male_Adult_17', 'civ'),
    'm7': ('Professions/Business_Male_05', 'civ'),
    'gang1': ('Adults/Male_Adult_18', 'gang'), 'gang2': ('Adults/Male_Adult_10', 'gang'),
    'cop1': ('Professions/Police_Male_03', 'cop'), 'cop2': ('Professions/Police_Male_07', 'cop'), 'swat': ('Professions/Police_Male_02', 'swat'),
}
B = 'Bip01 '
BODY = ['Pelvis', 'Spine', 'Spine1', 'Spine2', 'Neck', 'Head'] + [s + p for s in ('L ', 'R ') for p in ('Clavicle', 'UpperArm', 'Forearm', 'Hand')] + \
       [s + p for s in ('L ', 'R ') for p in ('Thigh', 'Calf', 'Foot', 'Toe0')]
FINGERS = [s + 'Finger' + f for s in ('L ', 'R ') for f in ('0', '01', '02', '1', '11', '12', '2', '21', '22', '3', '31', '32', '4', '41', '42')]
BONES = BODY + FINGERS
CLIPS = {  # name: (file, first frame, last frame, step, kind)
    'f_idle': ('static/f_idle_neutral_01', 1, 300, 3, 'loop'), 'm_idle': ('static/m_idle_neutral_01', 1, 300, 3, 'loop'),
    'f_walk': ('xy/f_walk_neutral_01', None, None, 1, 'move'), 'm_walk': ('xy/m_walk_neutral_01', None, None, 1, 'move'),
    'f_run': ('xy/f_run_neutral_01', None, None, 1, 'move'), 'm_run': ('xy/m_run_neutral_01', None, None, 1, 'move'),
    'f_fast': ('xy/f_run_fast_01', None, None, 1, 'move'), 'm_fast': ('xy/m_run_fast_01', None, None, 1, 'move'),
    'hero_walk': ('xy/f_walk_cool_01', None, None, 1, 'move'),
}
FLIP = Quaternion((0, 0, 1), math.pi)       # Rocketbox faces -Y, the game's models face +Y
NPC = os.path.join(os.path.dirname(C.TEXTURES), 'Textures', 'People')
TMP = os.environ.get('WC_SCRATCH', '/tmp')

def quat(m):
    return m.to_quaternion().normalized()

def unbrand(mat, im):
    """Paints out a brand name and a cartoon print, on the 1024 px colour textures."""
    from PIL import Image, ImageFilter
    if mat == 'm022_body':
        px = im.load()
        for y in range(506, 534):
            for x in range(530, 578):
                if min(px[x, y][:3]) > 34: px[x, y] = (25, 25, 26)
    elif mat == 'm017_body':
        box = (446, 544, 600, 696); w, h = box[2] - box[0], box[3] - box[1]
        mask = Image.new('L', (w, h), 0); mask.paste(255, (8, 8, w - 8, h - 8)); mask = mask.filter(ImageFilter.GaussianBlur(4))
        im.paste(im.crop((446, 200, 446 + w, 200 + h)), box[:2], mask)
    return im

def textures(folder, mat, png):
    from PIL import Image, ImageFilter
    files = {os.path.basename(f).lower(): f for f in glob.glob(folder + '/Textures/*.tga')}
    key = mat.lower().replace('equpiment', 'equipment')      # typo in one source material
    src = files.get(key + '_color.tga')
    assert src, 'no colour texture for ' + mat
    os.makedirs(NPC, exist_ok=True)
    def out(f, name, size, alpha):
        im = Image.open(f); im = im.convert('RGBA' if alpha else 'RGB')
        if alpha:                             # hidden pixels hold junk colours: spread the hair colour under them
            a = im.getchannel('A'); pre = Image.new('RGBA', im.size, (0, 0, 0, 0)); pre.paste(im, (0, 0), a.point(lambda v: 255 if v > 40 else 0))
            fill = pre.convert('RGBa').resize((64, 64), Image.BOX).filter(ImageFilter.GaussianBlur(2)).convert('RGBA').resize(im.size, Image.BILINEAR).convert('RGB')
            fill.paste(im.convert('RGB'), (0, 0), a.point(lambda v: 255 if v > 40 else 0)); fill.putalpha(a); im = fill
        if max(im.size) > size: im = im.resize([max(1, round(v * size / max(im.size))) for v in im.size], Image.LANCZOS)
        if name.endswith('_color'): im = unbrand(mat, im)
        im.save(os.path.join(NPC, name + ('.png' if alpha else '.jpg')), **({'optimize': True} if alpha else {'quality': 90}))
    big = 1024 if mat.endswith(('_body', '_head', '_opacity')) else 512
    out(src, mat + '_color', big, png)
    n = files.get(key + '_normal.tga')
    if n and not png: out(n, mat + '_normal', big, False)
    return bool(n) and not png

def convert(rb, name):
    av, role = PEOPLE[name]; folder = os.path.join(rb, 'Assets/Avatars', av)
    C.reset_scene()
    bpy.ops.import_scene.fbx(filepath=glob.glob(folder + '/Export/*[0-9].fbx')[0], use_anim=False)
    arm = next(o for o in bpy.data.objects if o.type == 'ARMATURE')
    meshes = [o for o in bpy.data.objects if o.type == 'MESH']
    for o in list(bpy.data.objects):
        if o is not arm and o not in meshes: bpy.data.objects.remove(o)
    bpy.context.view_layer.update()
    for m in meshes:                          # bake world transforms, turn to face +Y
        mw = m.matrix_world.copy(); m.parent = None; m.matrix_world = FLIP.to_matrix().to_4x4() @ mw
    aw = arm.matrix_world.copy(); arm.parent = None; arm.matrix_world = FLIP.to_matrix().to_4x4() @ aw
    bpy.ops.object.select_all(action='SELECT'); bpy.context.view_layer.objects.active = arm
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    root = C.make_root('npc_' + name); arm.name = 'rig'
    arm.parent = root
    mats = []
    for i, m in enumerate(meshes):
        m.name = 'body%d' % i; m.parent = arm
        for md in m.modifiers:
            if md.type == 'ARMATURE': md.object = arm
        for s in m.material_slots:
            old = s.material.name.split('.')[0]; new = 'npc_' + old
            cut = 'opacity' in old.lower()
            nrm = textures(folder, old, cut)
            nm = bpy.data.materials.new(new); s.material = nm
            mats.append((new, old, cut, nrm))
    rest = {}
    for b in arm.data.bones:
        rest[b.name] = b.matrix_local.copy()
    info = {'name': name, 'role': role, 'mats': mats, 'pelvis': list(rest[B + 'Pelvis'].translation),
            'rest': {b: list(quat(rest[B + b])) for b in BONES}, 'tris': C.tri_count(root)}
    path = os.path.join(C.MODELS, 'npc_' + name + '.fbx')
    bpy.ops.object.select_all(action='DESELECT')
    for o in [root] + C.descendants(root): o.select_set(True)
    bpy.context.view_layer.objects.active = root
    bpy.ops.export_scene.fbx(filepath=path, use_selection=True, object_types={'EMPTY', 'MESH', 'ARMATURE'}, apply_unit_scale=True,
                             apply_scale_options='FBX_SCALE_UNITS', axis_forward='-Z', axis_up='Y', bake_space_transform=False, mesh_smooth_type='OFF',
                             use_custom_props=False, add_leaf_bones=False, bake_anim=False, path_mode='STRIP', embed_textures=False, use_armature_deform_only=False)
    json.dump(info, open(os.path.join(TMP, 'npc_%s.json' % name), 'w'))
    print('NPC', name, info['tris'], 'tris', os.path.getsize(path) // 1024, 'kB', [m[0] for m in mats])

def bake(rb):
    """Animation.bytes: per clip, model-space bone rotations (int16) and pelvis offsets."""
    out = [struct.pack('<4sii', b'WCAN', len(CLIPS), len(BODY)), ]
    for name, (f, a, b, step, kind) in CLIPS.items():
        C.reset_scene()
        bpy.ops.import_scene.fbx(filepath=os.path.join(rb, 'Assets/Animations/all_animations_max_motextr_' + f + '.max.fbx'))
        arm = next(o for o in bpy.data.objects if o.type == 'ARMATURE'); sc = bpy.context.scene
        fr = arm.animation_data.action.frame_range
        a = int(fr[0]) if a is None else a; b = int(fr[1]) if b is None else min(b, int(fr[1]))
        rows, pel, lf = [], [], []
        for t in range(a, b + 1, step):
            sc.frame_set(t); W = FLIP.to_matrix().to_4x4() @ arm.matrix_world
            rows.append([quat(W @ arm.pose.bones[B + n].matrix) for n in BODY])
            pel.append((W @ arm.pose.bones[B + 'Pelvis'].matrix).translation.copy())
            lf.append((W @ arm.pose.bones[B + 'L Foot'].matrix).translation.y)
            if t == a: fing = [quat(W @ arm.pose.bones[B + n].matrix) for n in FINGERS]
        n = len(rows); travel = 0.0
        if kind == 'move':                    # last frame repeats the first: remove the forward travel
            travel = pel[-1].y - pel[0].y; n -= 1
            y0 = [p.y for p in pel]
            for i in range(len(pel)): pel[i].y = y0[i] - y0[0] - travel * i / n
            s = max(range(n), key=lambda i: lf[i] - (y0[i]))      # phase 0 = left foot furthest forward, so clips blend in step
            rows, pel = rows[s:n] + rows[:s], pel[s:n] + pel[:s]
            mx = sum(p.x for p in pel) / n; my = sum(p.y for p in pel) / n
        else:                                 # blend the tail into the head so the loop has no jump
            k = max(4, int(0.8 * 30 / step)); m = n - k
            for i in range(k):
                w = i / k
                w = w * w * (3 - 2 * w); j = m + i
                rows[i] = [rows[j][q].slerp(rows[i][q], w) for q in range(len(BODY))]
                pel[i] = pel[j].lerp(pel[i], w)
            rows, pel = rows[:m], pel[:m]; n = m; mx = my = 0
        ref = 0.923 if name[0] in 'fh' else 0.895
        nb = name.encode(); out.append(struct.pack('<i', len(nb)) + nb + struct.pack('<iff', n, 30.0 / step, travel))
        for r, p in zip(rows, pel):
            out.append(struct.pack('<fff', p.x - mx, p.y - my, p.z / ref))
            for q in r: out.append(struct.pack('<4h', *[round(v * 32767) for v in q]))      # w x y z
        for q in fing: out.append(struct.pack('<4h', *[round(v * 32767) for v in q]))
        print('CLIP', name, n, 'frames, stride %.2f m, %.2f s' % (travel, n * step / 30))
    open(os.path.join(C.DATA, 'people_anim.bytes'), 'wb').write(b''.join(out))

def table():
    """people.txt (roles, rest rotations) and people_materials.txt, read by the game next to materials.txt."""
    L = ['# generated by wc_people.py', 'BODY ' + '|'.join(B + b for b in BODY), 'FINGERS ' + '|'.join(B + b for b in FINGERS)]; M = {}
    for name in PEOPLE:
        i = json.load(open(os.path.join(TMP, 'npc_%s.json' % name)))
        L.append('NPC %s %s %s %.4f' % (name, i['role'], 'f' if name[0] in 'fh' else 'm', i['pelvis'][2]))
        L.append('REST ' + ' '.join('%.5f' % v for b in BONES for v in i['rest'][b]))
        for new, old, cut, nrm in i['mats']:
            smooth = 0.34 if old.endswith('_head') else 0.18 if not cut else 0.25
            M[new] = '%s|1,1,1,1|0|%.2f|0,0,0|People/%s_color|-|%s|%s' % (new, smooth, old, 'cutout' if cut else '-', 'People/%s_normal' % old if nrm else '-')
    open(os.path.join(C.DATA, 'people.txt'), 'w').write('\n'.join(L) + '\n')
    open(os.path.join(C.DATA, 'people_materials.txt'), 'w').write('\n'.join(M[k] for k in sorted(M)) + '\n')
    print('TABLE', len(PEOPLE), 'people', len(M), 'materials')

if __name__ == '__main__':
    rb, what, names = sys.argv[1], sys.argv[2], sys.argv[3:]
    if what == 'npc':
        for n in names or PEOPLE: convert(rb, n)
    elif what == 'clips': bake(rb)
    elif what == 'table': table()
    elif what == 'tex':                       # colour textures of the hair only
        for av, _ in PEOPLE.values():
            for f in glob.glob(os.path.join(rb, 'Assets/Avatars', av, 'Textures/*_opacity_color.tga')): textures(os.path.join(rb, 'Assets/Avatars', av), os.path.basename(f)[:-10], True)
