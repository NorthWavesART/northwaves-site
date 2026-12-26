"""Cycles preview renders into ../Docs. Run: python render_previews.py [vehicles] [characters] [city] [street]"""
import sys, os, math
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy, addon_utils
from mathutils import Vector
import wc_common as C

SCRATCH = os.environ.get('WC_SCRATCH', C.DOCS)

def setup(res=(1600, 900), samples=48):
    addon_utils.enable('cycles')
    sc = bpy.context.scene
    sc.render.engine = 'CYCLES'
    sc.cycles.device = 'CPU'; sc.cycles.samples = samples
    try: sc.cycles.use_denoising = True
    except Exception: pass
    sc.render.resolution_x, sc.render.resolution_y = res
    sc.render.image_settings.file_format = 'PNG'
    try:
        sc.view_settings.view_transform = 'Standard'; sc.view_settings.exposure = -2.1
    except Exception: pass
    w = bpy.data.worlds.new('sky'); sc.world = w; w.use_nodes = True
    bg = w.node_tree.nodes['Background']
    sky = w.node_tree.nodes.new('ShaderNodeTexSky')
    try:
        sky.sun_elevation = math.radians(38); sky.sun_rotation = math.radians(140)
    except Exception: pass
    w.node_tree.links.new(sky.outputs[0], bg.inputs[0]); bg.inputs[1].default_value = 0.35
    return sc

def camera(sc, pos, target, lens=35):
    cd = bpy.data.cameras.new('cam'); cd.lens = lens; cd.clip_end = 5000
    cam = bpy.data.objects.new('cam', cd); sc.collection.objects.link(cam)
    cam.location = pos
    cam.rotation_euler = (Vector(target) - Vector(pos)).to_track_quat('-Z', 'Y').to_euler()
    sc.camera = cam

def ground(sc, size=80, z=0.0):
    bpy.ops.mesh.primitive_plane_add(size=size, location=(size / 4, 0, z))
    g = bpy.context.object
    m = bpy.data.materials.new('floor'); m.use_nodes = True
    m.node_tree.nodes['Principled BSDF'].inputs['Base Color'].default_value = (0.25, 0.26, 0.28, 1)
    g.data.materials.append(m)

def render(sc, name):
    sc.render.filepath = os.path.join(C.DOCS, name)
    bpy.ops.render.render(write_still=True)

def open_blend(n):
    bpy.ops.wm.open_mainfile(filepath=os.path.join(C.HERE, n))

def append_model(blend, root_name, loc, rotz=0.0, paint=None, hide=()):
    """Append a model root with its children from another .blend."""
    path = os.path.join(C.HERE, blend)
    with bpy.data.libraries.load(path) as (src, dst):
        dst.objects = [n for n in src.objects if n == root_name or n.startswith(root_name + '.')]
    root = None
    for o in dst.objects:
        bpy.context.scene.collection.objects.link(o)
        if o.name.split('.')[0] == root_name and o.parent is None: root = o
    return place(root, dst.objects, loc, rotz, paint, hide)

def duplicate(root):
    """Copy a model hierarchy inside the current file (mesh data copied too)."""
    out = []
    def rec(o, parent):
        c = o.copy()
        if o.data: c.data = o.data.copy()
        bpy.context.scene.collection.objects.link(c); c.parent = parent; out.append(c)
        for k in o.children: rec(k, c)
        return c
    r = rec(root, None)
    return r, out

def place(root, obs, loc, rotz, paint=None, hide=()):
    for o in obs:
        if o.type == 'MESH' and paint:
            for sl in o.material_slots:
                if sl.material and sl.material.name.split('.')[0] in paint:
                    base = sl.material.name.split('.')[0]
                    m = sl.material.copy(); c = paint[base]
                    m.node_tree.nodes['Principled BSDF'].inputs['Base Color'].default_value = (C.s2l(c[0]), C.s2l(c[1]), C.s2l(c[2]), 1)
                    sl.material = m
        if any(o.name.split('.')[-1 if '.' in o.name else 0] == h or ('.' + h) in o.name for h in hide):
            o.hide_render = True
    root.location = loc; root.rotation_euler = (0, 0, rotz)
    return root

def main(what):
    if not what or 'vehicles' in what:
        open_blend('wavecity_vehicles.blend'); sc = setup(); ground(sc)
        cols = {'veh_compact': (0.18, 0.53, 0.76), 'veh_sedan': (0.75, 0.22, 0.17), 'veh_sports': (0.90, 0.49, 0.13), 'veh_taxi': (0.95, 0.76, 0.19),
                'veh_police': (0.96, 0.96, 0.97), 'veh_van': (0.09, 0.63, 0.52), 'veh_swat': (0.14, 0.15, 0.18), 'veh_truck': (0.83, 0.84, 0.86)}
        for r, c in cols.items():
            root = bpy.data.objects[r]; place(root, C.descendants(root), tuple(root.location), 0.0, paint={'paint': c})
        camera(sc, (11.2 + 11, 19.0, 7.0), (11.6, 0, 0.6), 28); render(sc, 'preview_vehicles.png')
        if 'rear' in what:
            camera(sc, (11.2 - 9, -15.5, 5.0), (11.2, 0, 0.6), 30); render(sc, os.path.join(SCRATCH, 'veh_rear.png'))
            camera(sc, (3.2 + 4.5, 5.5, 1.6), (3.2, 0, 0.7), 35); render(sc, os.path.join(SCRATCH, 'veh_close.png'))
    if not what or 'characters' in what:
        open_blend('wavecity_characters_props.blend'); sc = setup((1600, 900), 64)
        ground(sc, 40)
        looks = [('ped_hero', (0.94, 0.48, 0.16), (0.15, 0.22, 0.31), (0.85, 0.64, 0.49), (0.23, 0.14, 0.09)),
                 ('ped', (0.20, 0.30, 0.55), (0.10, 0.13, 0.22), (0.83, 0.60, 0.42), (0.17, 0.11, 0.08)),
                 ('ped_f1', (0.80, 0.25, 0.30), (0.17, 0.18, 0.22), (0.91, 0.72, 0.59), (0.45, 0.25, 0.12)),
                 ('ped_m2', (0.30, 0.55, 0.38), (0.35, 0.28, 0.20), (0.66, 0.44, 0.28), (0.08, 0.07, 0.06)),
                 ('ped_f2', (0.95, 0.85, 0.45), (0.20, 0.30, 0.45), (0.48, 0.29, 0.17), (0.06, 0.05, 0.05)),
                 ('ped_m3', (0.25, 0.27, 0.33), (0.12, 0.13, 0.16), (0.94, 0.78, 0.66), (0.62, 0.48, 0.28)),
                 ('ped_f3', (0.55, 0.22, 0.50), (0.42, 0.44, 0.46), (0.83, 0.60, 0.42), (0.75, 0.62, 0.35)),
                 ('ped_m4', (0.85, 0.87, 0.90), (0.45, 0.40, 0.30), (0.83, 0.60, 0.42), (0.30, 0.18, 0.10))]
        n = len(looks)
        for k, (nm, shirt, pants, skin, hair) in enumerate(looks):
            src = bpy.data.objects[nm]
            obs = [src] + [o for o in bpy.data.objects if o.name.startswith(nm + '.')]
            place(src, obs, ((k - (n - 1) / 2) * 0.66, 0, 0), (k - (n - 1) / 2) * -0.10,
                  paint={'shirt': shirt, 'pants': pants, 'skin': skin, 'hair': hair}, hide=('cap', 'vest'))
        for o in bpy.data.objects:
            if o.name.startswith(('prop_', 'wpn_')): o.hide_render = True
        camera(sc, (0.0, 7.2, 1.25), (0.0, 0, 0.92), 50); render(sc, 'preview_characters.png')
        camera(sc, (-2.1, 2.6, 1.50), (-2.31, 0, 1.38), 60); render(sc, 'preview_faces.png')
    if not what or 'city' in what or 'street' in what:
        import wc_city_preview; wc_city_preview.run(what, setup, camera, render, append_model, open_blend)

if __name__ == '__main__':
    main([a for a in sys.argv[1:] if not a.endswith('.py')])
