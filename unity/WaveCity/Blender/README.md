# Wave City – Blender sources

Everything visual in the Unity project is generated here with Blender's Python API.

    pip install bpy            # or use Blender itself: blender -b -P build_assets.py
    python build_assets.py     # textures + props + vehicles + city (about 1 minute)
    python verify.py           # re-imports every FBX and checks names, markers, materials
    python render_previews.py  # Cycles previews into ../Docs (a few minutes on CPU)

`build_assets.py textures|chars|vehicles|city` rebuilds only one part.

Outputs
- `../Assets/WaveCity/Resources/Models/*.fbx`, `Textures/*.png`, `Data/city.txt`, `Data/materials.txt`
The people come from Microsoft Rocketbox (MIT) through `wc_people.py`; `preview_people.py` renders them.

- `wavecity_city.blend`, `wavecity_vehicles.blend`, `wavecity_characters_props.blend` (open these to look at or edit the models)

Conventions (the game code relies on them)
- Units are metres, Z up. Simulation pixels map to Blender as `x = simx * 0.1`, `y = -simy * 0.1`.
- Models face +Y, right side is +X, origin on the ground at the centre.
- Every FBX has one root empty named like the file, with child empties `_mo _mx _my _mz` at the origin and one unit
  along each axis. The game reads them to undo whatever axis and scale conversion the importer applied. Do not remove them.
- Moving parts are separate objects with their own pivots and no rotation or scale (wheels, limbs, signal lamps, light bar).
- Unity builds all materials from `Data/materials.txt` by material *name*; imported FBX materials are ignored.
  A new material needs a line in `wc_materials.py`.
- In the .blend files the children of each model are prefixed with the model name (`veh_sedan.body`). The exported
  FBX files use the bare names (`body`), so export through `build_assets.py`, not by hand.
- Vehicle paint, clothes, skin and hair are tinted per instance in the game; the red paint here is only a default.
  Materials flagged `night` (windows, lamps, car lights) have their emission turned up by the game at night and are
  dark in the .blend.

Changing the city layout
- The layout comes from the seeded generator in `wc_city.py` (`generate()`); it also writes `Data/city.txt`, which the
  game uses for collision, traffic, missions and the minimap. If you move roads or buildings by hand in the .blend the
  game will not know: change the generator (or its seed) and rebuild so that model and data stay in step.
