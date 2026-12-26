"""Wave City asset build. Run:  python build_assets.py [textures] [chars] [vehicles] [city]   (no args = everything)
Needs Blender's Python module (pip install bpy) or:  blender -b -P build_assets.py"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy
import wc_common as C, wc_materials

def main(what):
    allw = not what
    wc_materials.define_all()
    C.write_material_table()
    report = []
    if allw or 'textures' in what:
        import wc_textures; wc_textures.build_all()
    if allw or 'chars' in what:
        C.reset_scene()
        import wc_chars_props; wc_chars_props.build_all(report)
        C.save_blend('wavecity_characters_props.blend')
    if allw or 'vehicles' in what:
        C.reset_scene()
        import wc_vehicles; wc_vehicles.build_all(report)
        C.save_blend('wavecity_vehicles.blend')
        for k, v in wc_vehicles.INFO.items(): print('VEH', k, v)
    if allw or 'city' in what:
        C.reset_scene()
        import wc_city; wc_city.build_all(report)
        C.save_blend('wavecity_city.blend')
    for n, t in report:
        print('BUILT %-16s %7d tris  %8.1f kB' % (n, t, os.path.getsize(os.path.join(C.MODELS, n + '.fbx')) / 1024))

if __name__ == '__main__':
    main([a for a in sys.argv[1:] if not a.startswith('-') and not a.endswith('.py')])
