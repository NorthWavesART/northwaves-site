# Wave City (Unity)

The Unity 6 version of Wave City, the original open-world game that also runs in the browser
(`wavecity.html` in the repository root). Every model and texture is made in Blender; the game is
built in Unity on the Universal Render Pipeline.

## Open and play

1. In Unity Hub choose **Add > Add project from disk** and pick this folder (`unity/WaveCity`).
   The project was written for Unity 6 (6000.0 or later). If the Hub says the exact editor version
   is not installed, pick the Unity 6 version you have.
2. Let the first import finish. A setup script then runs once on its own: it switches the project
   to linear colour, creates a URP pipeline asset if none is assigned, bakes five small material
   templates and creates `Assets/WaveCity/Scenes/WaveCity.unity`. You can run it again from the
   menu **Wave City > Set up project**.
3. If Unity asks whether to enable the new input backends, either answer works.
4. Press **Play**. The game builds itself at run time, so it starts in any scene.

## Controls

| | Keyboard and mouse | Gamepad | Touch |
|---|---|---|---|
| Move / drive | WASD or arrows | Left stick | Drag on the left half |
| Look | Mouse | Right stick | Drag on the right half |
| Fire / gas | Left click / W | RT | FIRE / GAS |
| Brake, reverse | S | LT | BRAKE |
| Enter, exit, use | E or F | Y | ENTER / EXIT |
| Handbrake | Space | A | |
| Sprint | Shift | Left stick click | RUN |
| Weapons | Q, wheel, 1-4 | RB / LB | WPN |
| Map | M | Select | Tap the minimap |
| Pause | Esc or P | Start | II |
| Mute | N | | Pause menu |

## How it is put together

```
Blender/                         Python that builds every asset in Blender, and the .blend sources
Assets/WaveCity/Resources/
  Models/*.fbx                   city, 8 vehicles, 20 people (npc_*), props, weapons
  Textures/*.png                 ground and facade textures; People/ holds skin, clothes and hair
  Data/city.txt                  tile map, road graph, buildings, locations (collision + gameplay)
  Data/people*                   who is who, their materials and the motion capture
  Data/materials.txt             every material: colour, metallic, smoothness, emission, textures
Assets/WaveCity/Scripts/Sim/     the game itself, plain C# with no Unity dependency
Assets/WaveCity/Scripts/         Unity layer: model loading, city, camera, input, HUD, audio
Assets/WaveCity/Editor/          one-time project setup and model import settings
```

- **One source of truth for the city.** `Blender/build_assets.py` generates the city geometry and
  `city.txt` together, so what you see and what you collide with always match. If you move
  buildings by hand in the .blend file, re-export through the script or the collision map will be
  out of date.
- **Materials by name.** Unity materials are built at run time from `materials.txt`, looked up by
  the Blender material name. Change a colour there (or in the script) and it changes everywhere.
- **Import-proof models.** Each FBX carries four marker empties (`_mo`, `_mx`, `_my`, `_mz`). The
  loader reads them to undo whatever axis and scale conversion the importer applied, so models
  face the right way whatever the export settings were.
- **Realistic people.** The heroine, 14 townspeople, 2 gang members, 2 police officers and a SWAT
  officer are skinned, photo-textured characters from
  [Microsoft Rocketbox](https://github.com/microsoft/Microsoft-Rocketbox) (MIT licence, see
  `Assets/WaveCity/ThirdParty/Rocketbox/LICENSE.md`). `Blender/wc_people.py` converts them, picks who
  plays what (the `PEOPLE` table) and bakes Rocketbox motion capture (idle, walk, run) to
  `people_anim.bytes`. `Scripts/People.cs` blends the clips by speed and adds aiming, punching and
  falling, so no Animator controllers are needed. 6,000-12,500 triangles each.
- **Sound is synthesised** at start-up; there are no audio files.

## Rebuilding the art

See `Blender/README.md`. In short: run `build_assets.py` with Blender's Python (or the `bpy`
module) and it rewrites the FBX, PNG and data files under `Assets/WaveCity/Resources/`.

## Tested and not tested

The simulation (`Scripts/Sim`) is covered by a headless test run: traffic, all eight missions, the
police response, shops, saving and a 20-minute random-input soak. The character animation code was run
outside Unity against the real skeletons and its poses rendered in Blender. The Unity scripts compile against
the Unity 6000.0.87f1 engine assemblies with both input backends. The project was **not opened in the Unity
editor** when it was written, so the first import, the look in URP and the frame rate on real
hardware still need a first run on a machine with Unity installed.
