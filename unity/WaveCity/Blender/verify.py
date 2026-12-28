"""Re-imports every exported FBX into an empty scene and checks hierarchy, markers, materials, triangle counts."""
import sys, os, glob
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy
import wc_common as C

VEH = ['body', 'wheel_fl', 'wheel_fr', 'wheel_rl', 'wheel_rr', 'seat', 'light_fl', 'light_fr', 'light_rl', 'light_rr']
EXPECT = {'prop_signal': ['housing', 'red', 'yellow', 'green'], 'veh_police': VEH + ['lightbar'], 'veh_swat': VEH + ['lightbar']}

def main():
    lines = [l.strip() for f in ('materials.txt', 'people_materials.txt') for l in open(os.path.join(C.DATA, f)) if l.strip()]
    mats = {l.split('|')[0] for l in lines}
    texs = {os.path.splitext(f)[0] for f in os.listdir(C.TEXTURES)} | {'People/' + os.path.splitext(f)[0] for f in os.listdir(os.path.join(C.TEXTURES, 'People'))}
    BONES = open(os.path.join(C.DATA, 'people.txt')).read().split('\n')[1][5:].split('|')
    for l in lines:
        p = l.split('|')
        assert len(p) in (8, 9), l
        for t in p[5:7] + p[8:]: assert t == '-' or t in texs, 'missing texture ' + t
    ok = True; total = 0; used = set()
    print('%-16s %8s %8s  %s' % ('model', 'tris', 'kB', 'objects'))
    for path in sorted(glob.glob(os.path.join(C.MODELS, (sys.argv[1] if len(sys.argv) > 1 else '*') + '.fbx'))):
        name = os.path.splitext(os.path.basename(path))[0]
        C.reset_scene()
        bpy.ops.import_scene.fbx(filepath=path)
        obs = list(bpy.data.objects)
        roots = [o for o in obs if o.parent is None]
        errs = []
        if len(roots) != 1 or roots[0].name != name: errs.append('root: %s' % [o.name for o in roots])
        root = roots[0]
        names = {o.name: o for o in obs}
        bpy.context.view_layer.update()
        o0 = names['_mo'].matrix_world.translation if '_mo' in names else None
        for mk, ax in (('_mx', (1, 0, 0)), ('_my', (0, 1, 0)), ('_mz', (0, 0, 1))):
            if mk not in names or o0 is None: errs.append('missing marker ' + mk); continue
            if names[mk].parent != root: errs.append(mk + ' not child of root')
            d = names[mk].matrix_world.translation - o0
            if max(abs(d[i] - ax[i]) for i in range(3)) > 1e-3: errs.append('%s off: %s' % (mk, tuple(round(v, 3) for v in d)))
        exp = EXPECT.get(name, VEH if name.startswith('veh_') else [])
        if name.startswith('npc_'):
            arm = names.get('rig'); sk = [o for o in obs if o.type == 'MESH']
            if not arm or arm.type != 'ARMATURE': errs.append('no rig')
            else: errs += ['missing bone ' + b for b in BONES if b not in arm.data.bones]
            for o in sk:
                if not any(m.type == 'ARMATURE' and m.object == arm for m in o.modifiers): errs.append('not skinned: ' + o.name)
                loose = sum(1 for v in o.data.vertices if not v.groups)
                if loose: errs.append('%d vertices without weights' % loose)
                h = o.dimensions[2]
                if not 1.5 < h < 2.1: errs.append('height %.2f' % h)
        for e in exp:
            if e not in names: errs.append('missing ' + e)
        tris = 0
        for o in obs:
            if o.type == 'MESH':
                tris += sum(len(p.vertices) - 2 for p in o.data.polygons)
                for sl in o.material_slots:
                    used.add(sl.material.name)
                    if sl.material.name not in mats: errs.append('material not in table: ' + sl.material.name)
                if not o.data.uv_layers: errs.append('no uv: ' + o.name)
            if not name == 'city' and o is not root and max(abs(v - 1) for v in o.scale) > 1e-3: errs.append('scale on ' + o.name)
            if o is not root and max(abs(v) for v in o.rotation_euler) > 1e-3: errs.append('rotation on ' + o.name)
        if name == 'city':
            ch = [o.name for o in obs if o.name.startswith('chunk_')]
            if len(ch) != 25: errs.append('chunks: %d' % len(ch))
        total += tris
        kids = [o.name for o in obs if o is not root and not o.name.startswith('_m')]
        print('%-16s %8d %8.1f  %s %s' % (name, tris, os.path.getsize(path) / 1024, ' '.join(kids) if len(kids) < 20 else '%d objects' % len(kids), ('  !! ' + '; '.join(errs)) if errs else ''))
        ok = ok and not errs
    print('TOTAL tris %d, materials used %d / table %d, unused: %s' % (total, len(used), len(mats), sorted(mats - used)))
    print('VERIFY', 'OK' if ok else 'FAILED')
    # city.txt structure
    recs = {}
    lines = open(os.path.join(C.DATA, 'city.txt')).read().split('\n')
    assert lines[0] == 'WAVECITY 1' and lines[1] == 'T 48' and lines[2] == 'MAP 120 120'
    assert all(len(l) == 120 and l.isdigit() for l in lines[3:123])
    for l in lines[123:]:
        if l: recs[l.split()[0]] = recs.get(l.split()[0], 0) + 1
    print('city.txt records:', recs)
    return ok

if __name__ == '__main__':
    sys.exit(0 if main() else 1)
