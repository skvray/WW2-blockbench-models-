# WW2 Tank, Artillery & Fighter Plane Blockbench Models

Fourteen WW2 models for Blockbench, made for Minecraft servers: four tanks, four artillery pieces and six fighter planes. Every model has bones you can animate (turret, gun, barrel recoil, wheels, hatches and trails; on the planes, propeller, control surfaces, canopy and landing gear), a set of starter animations that use them, and a hand-painted-style panel texture.

![overview](previews/overview.png)

![fighter planes](previews/overview_fighters.png)

Every model comes in two versions:

* **Full** (`models/`): the detailed source models.
* **Lightweight** (`lite/models/`): the same models rebuilt for busy servers. They use 5–33 display entities instead of 14–264, and every cube is at an angle Minecraft supports (see [Lightweight versions](#lightweight-versions)).

Ready-to-use copies of both for the **BetterModel** and **ModelEngine** server plugins are in `plugin/` and `lite/plugin/` (see [Using them on a server](#using-them-on-a-server)). For ModelEngine 4 with MythicMobs there is also a **[complete server pack](server/README.md)** in `server/`: drop it in, and players can drive, fly and fire all fourteen. Every model's starter animations are shown as GIFs under [Animated previews](#animated-previews).

| Model | File | Cubes | Notes |
|---|---|---|---|
| M4A3 Sherman (75mm) | `models/tanks/m4a3_sherman.bbmodel` | 769 | VVSS bogies, .50 cal on cupola, olive drab, stars |
| Panzerkampfwagen IV Ausf. H | `models/tanks/panzer_iv_h.bbmodel` | 804 | hull and turret Schürzen (separate bones), 3-tone camo |
| Tiger I Ausf. E (mid) | `models/tanks/tiger_i.bbmodel` | 758 | interleaved road wheels, 8.8 cm KwK 36 |
| T-34-85 (1944) | `models/tanks/t34_85.bbmodel` | 708 | Christie suspension, external fuel tanks, rear drive sprocket |
| 8.8 cm Flak 36 | `models/artillery/flak_36_88mm.bbmodel` | 163 | emplaced on cruciform platform, kill rings |
| 7.5 cm Pak 40 | `models/artillery/pak_40_75mm.bbmodel` | 128 | spaced double shield, trails spread |
| 105 mm Howitzer M2A1 | `models/artillery/m2a1_105mm_howitzer.bbmodel` | 115 | pneumatic tyres, lunette on left trail |
| 76 mm ZiS-3 | `models/artillery/zis_3_76mm.bbmodel` | 120 | tubular split trails, muzzle brake |
| Supermarine Spitfire LF Mk IXc | `models/fighters/spitfire_mk9.bbmodel` | 587 | RAF Ocean Grey / Dark Green over Medium Sea Grey, Sky spinner and band; elliptical wing, Hispano cannon |
| North American P-51D Mustang | `models/fighters/p51d_mustang.bbmodel` | 615 | natural metal, olive drab anti-glare panel, red nose; bubble canopy, belly radiator scoop |
| Messerschmitt Bf 109 G-6 | `models/fighters/bf109_g6.bbmodel` | 555 | RLM 74/75/76 with mottled sides, yellow lower cowling; braced tailplane, outward-retracting gear |
| Focke-Wulf Fw 190 A-8 | `models/fighters/fw190_a8.bbmodel` | 560 | RLM 74/75/76, red Defence-of-the-Reich band; radial engine with cooling fan |
| Yakovlev Yak-3 | `models/fighters/yak3.bbmodel` | 548 | VVS grey over light blue, red spinner; wing-root intakes, ventral radiator |
| Mitsubishi A6M5 Zero | `models/fighters/a6m5_zero.bbmodel` | 585 | IJN dark green over grey, black cowling, yellow leading-edge ID stripes |

Previews from four angles for each model are in `previews/`, and animated ones in `previews/anim/`. Every file has been loaded and checked in the Blockbench web app (version 5.2.4): models, both textures and all animations load, and the animations play as intended.

## Conventions

* **Format:** Blockbench *Generic Model* (`model_format: free`), saved as project format 4.10, which Blockbench 4.10 and later (including 5.x) open.
* **Scale:** 16 units = 1 m, which is true 1:1 scale against a Minecraft player.
* **Orientation:** the vehicle or aircraft faces **north (−Z)**, +X is its right-hand side, Y = 0 is the ground and the model is centred on X = 0.
* **Textures:** every model has two textures. Both are embedded in the `.bbmodel` and also stored in `textures/`.
  * `textures/<model>_panels.png` (128–512 px square): every visible face of every model is painted on its own patch, at 1 px per unit (vanilla Minecraft texel density), in a chunky panel style: dark outlines, lighter top edges, rivets, and camouflage that carries over from one face to the next. The planes also get panel lines and their upper/lower colour split.
  * `textures/<model>.png` (256×256): an 8×8 grid of 32 px material swatches. It holds the national markings, track links, fans, gun muzzles and intakes, plus the faces that are completely buried inside other cubes of the same bone. Those can never be seen, so they take no space on the panel texture.
* **Plane ground attitude:** the fighters sit on their main wheels and tail wheel. The whole aircraft is pitched nose-up (12–14°) by the rotation of the root `plane` bone; set it to 0 for level flight.
* **No flickering surfaces:** where two visible faces would lie in the same plane (the stacked layers of a round wheel, a detail flush with a plate, a marking on a panel), the game cannot tell which is in front and the overlap flickers. When a model is built, every such face except the largest is moved out by a multiple of 0.03 px (at most 0.3 px), so the same one is always drawn on top. Markings always end up on top.
* **Markings:** generic national insignia only. There are no unit codes, tank or aircraft numbers, and no swastikas on the German aircraft tails.
* **Rotation:** Blockbench's convention (Euler ZYX, degrees). Positive X rotation of a `gun` bone raises the barrel.

### Bone layout (for animation and mounting)

```
tank root
├── hull                      (static hull, decals, tools)
├── track_left / track_right  (individual links)
├── suspension_left / _right
│   ├── sprocket_*, idler_*   (pivot on axle: spin about X)
│   ├── wheel_<side>_<n>      (pivot on axle: spin about X)
│   └── roller_<side>_<n>
├── skirts                    (Panzer IV only, hide to remove Schürzen)
├── turret                    (pivot on turret ring: traverse about Y)
│   ├── gun                   (pivot on trunnions: elevate about X)
│   │   └── barrel            (recoil: translate along +Z)
│   ├── hatch_commander / hatch_loader  (pivot on hinge; Panzer IV has no hatch_loader)
│   ├── turret_skirts         (Panzer IV only)
│   ├── mg_aa                 (Sherman .50 cal)
│   └── seat_commander / seat_gunner / seat_loader
└── seat_driver / seat_codriver / seat_radio_operator

gun root
├── platform / axle (wheel_left, wheel_right)
├── trail_left / trail_right  (pivot on hinge: fold about Y)
└── carriage                  (traverse about Y)
    ├── shield
    ├── gun → barrel
    └── seat_*

plane                         (root: ground attitude; pivot under the main wheels)
├── fuselage
│   ├── canopy                (sliding hood: move along +Z to open; Bf 109 hinges to the right)
│   ├── seat_pilot
│   └── muzzle_hub_cannon / muzzle_cowl_left / _right   (where fitted)
├── propeller                 (spin about Z)
├── wing_left / wing_right    (dihedral)
│   ├── aileron_left / _right (rotate about X)
│   ├── gear_left / _right    (retract: rotate about Z)
│   │   └── wheel_left / _right (spin about X)
│   └── muzzle_*              (at each wing gun muzzle)
└── tail
    ├── elevator              (rotate about X)
    ├── rudder                (rotate about Y)
    └── tailwheel
        └── wheel_tail        (spin about X)
```

### Starter animations

Each model comes with a few animations that show what its bones are for. They are a starting point to copy or adapt for your plugin, not finished game animations. *Loop* animations repeat, and *hold* animations stop on their last frame.

| Models | Animation | What it does |
|---|---|---|
| Tanks | `turret_traverse` (loop, 8 s) | full turn of the turret, clockwise seen from above |
| | `gun_elevation` (loop, 4 s) | gun to full elevation, then full depression (Sherman +25/−10°, Panzer IV +20/−8°, Tiger +15/−8°, T-34-85 +22/−5°) |
| | `fire` (once, 1 s) | barrel recoils and runs back out |
| | `drive` (loop, 2 s) | road wheels, sprockets, idlers and return rollers roll forward at about 1.5 m/s (track links don't move) |
| | `hatches_open` (hold, 1 s) | hatches swing open on their hinges |
| Towed guns | `fire`, `gun_elevation` | as for the tanks (Pak 40 +22°, M2A1 +65°, ZiS-3 +37°; −5° depression) |
| | `traverse` (loop, 4 s) | top carriage swings left and right (±32°, ±23°, ±27°) |
| | `trails_close` (hold, 1.5 s) | split trails swing together for towing, stopping where the legs meet |
| | `wheels_roll` (loop, 2 s) | wheels roll forward |
| Flak 36 | `fire`, `gun_elevation` (−3 to +85°), `traverse` (full turn) | as above |
| Planes | `propeller` (loop, 0.5 s) | propeller turns clockwise as seen from the cockpit |
| | `gear_retract` / `gear_extend` (hold, 2.5 s) | main gear folds up into the wing / comes back down |
| | `canopy_open` (hold, 1.5 s) | hood slides back (Bf 109: hinges open to the right) |
| | `control_check` (loop, 4 s) | ailerons, then elevator, then rudder, each moved both ways |

Gun limits and recoil lengths are approximate. The Flak 36 outriggers have their own bones but no fold animation, because they hinge underneath the turntable and would pass through it if raised.

Plane gear retraction (rotation of `gear_left` / `gear_right` about Z, roughly 85–90°):

| Aircraft | Folds | `gear_left` | `gear_right` |
|---|---|---|---|
| Spitfire, Bf 109 | outwards | negative | positive |
| P-51D, Fw 190, Yak-3, Zero | inwards | positive | negative |

The wings have no wheel wells, so retracted wheels sit flush under the wing.

The `seat_*` and `muzzle_*` bones are empty markers at crew positions and gun muzzles. The copies in `plugin/` already have the seats renamed for BetterModel and ModelEngine (below). Bone names are unique within each model.

### Animated previews

Each GIF plays all of the model's starter animations in order (long loops are sped up to fit). The lightweight versions have their own in `lite/previews/anim/`.

| | | |
|---|---|---|
| ![M4A3 Sherman](previews/anim/m4a3_sherman.gif) | ![Panzer IV H](previews/anim/panzer_iv_h.gif) | ![Tiger I](previews/anim/tiger_i.gif) |
| ![T-34-85](previews/anim/t34_85.gif) | ![Flak 36](previews/anim/flak_36_88mm.gif) | ![Pak 40](previews/anim/pak_40_75mm.gif) |
| ![M2A1 howitzer](previews/anim/m2a1_105mm_howitzer.gif) | ![ZiS-3](previews/anim/zis_3_76mm.gif) | ![Spitfire Mk IX](previews/anim/spitfire_mk9.gif) |
| ![P-51D Mustang](previews/anim/p51d_mustang.gif) | ![Bf 109 G-6](previews/anim/bf109_g6.gif) | ![Fw 190 A-8](previews/anim/fw190_a8.gif) |
| ![Yak-3](previews/anim/yak3.gif) | ![A6M5 Zero](previews/anim/a6m5_zero.gif) | |

## Lightweight versions

Entity-model plugins show every bone as a display entity. A bone needs one display for its cubes, plus one more for every extra angle among them that Minecraft can't show in a single item model. Minecraft only accepts no rotation, or 22.5° or 45° about one axis. The full models use many free angles (sloped armour, curved fuselages, tapered wings), so they need a lot of displays. Most of those displays are bones that never move. `lite/` holds copies rebuilt to need as few displays as possible:

| Model | Displays, full (estimate) | Displays, lightweight |
|---|---|---|
| M4A3 Sherman | ~79 | 15 |
| Panzer IV H | ~108 | 13 |
| Tiger I | ~100 | 14 |
| T-34-85 | ~79 | 14 |
| Flak 36 | ~14 | 5 |
| Pak 40 | ~20 | 11 |
| M2A1 howitzer | ~19 | 11 |
| ZiS-3 | ~21 | 11 |
| Spitfire Mk IX | ~264 | 28 |
| P-51D Mustang | ~240 | 33 |
| Bf 109 G-6 | ~209 | 31 |
| Fw 190 A-8 | ~221 | 32 |
| Yak-3 | ~218 | 26 |
| A6M5 Zero | ~211 | 31 |

What changes (`tools/lite.py` does this from the full models when they are built):

* **Every cube rotation is one Minecraft accepts**, so each bone with cubes is exactly one display. Plugins that only accept vanilla rotations can load these models too. Cubes keep their size, position, paint and markings. Their angles are snapped to the nearest one Minecraft can show. A part whose cubes share an angle (a sloped plate with its bolts and markings) is snapped as one piece, so it stays together. No corner of any cube moves more than 0.75 px (0.05 m) from the full model, or 1 px for the thin marking plates, which are lifted where a curved surface would cover them; the validator checks this. Where snapping would move a part further than that, the part goes into a static sub-bone named `<bone>_part<n>` that keeps its exact angle.
* **Parts that never move are merged** into the nearest animated bone above them, or into the body (`hull`, `fuselage` or the gun's root bone). Tracks, suspension, wings and tail are part of the body. Bones that end up empty are removed.
* **All animations are kept**, with one exception: the tanks' road wheels and return rollers are now part of the suspension, so `drive` turns only the sprockets and idlers. Bone names, pivots and keyframes are the same as in the full models.
* **Faces hidden inside other cubes have no texture** (Minecraft skips them), and cubes with nothing left to show are removed.

The lightweight files are named `<model>_lite` (for example `tiger_i_lite.bbmodel`), so both versions can be installed side by side. Up close, a few long, thin pieces may stand out from the surface by up to half a pixel. At normal viewing distance the two versions look the same:

![lightweight overview](lite/previews/overview.png)

![lightweight fighter planes](lite/previews/overview_fighters.png)

## Using them on a server

**ModelEngine 4 with MythicMobs:** use the ready-made pack in [`server/`](server/README.md). It has the lightweight models and configs for seats, driving, turrets, firing, sounds and landing gear. Copy `server/WW2Vehicles` into `plugins/MythicMobs/packs/` and reload. It has not been run on a live server yet, so try it on a test server first.

To use only the models, or another plugin:

`models/` and `lite/models/` hold plugin-neutral source models. `plugin/` and `lite/plugin/` hold copies with the seat bones (and, for ModelEngine, a hitbox) already tagged, so they can be dropped straight into the plugin. For a busy server, use the lightweight copies in `lite/plugin/`:

| Plugin | Copy from | Into | Controlling seat | Other seats | Hitbox |
|---|---|---|---|---|---|
| [BetterModel](https://github.com/toxicity188/BetterModel) | `lite/plugin/bettermodel/<category>/` (or `plugin/…`) | `plugins/BetterModel/models/` | `p_seat_driver` | `sp_seat_loader`, … | the entity's own |
| ModelEngine R4 | `lite/plugin/modelengine/<category>/` (or `plugin/…`) | `plugins/ModelEngine/blueprints/` | `mount` | `p_seat_loader`, … | `hitbox` bone |

* The controlling seat is the driver in the tanks, the pilot in the planes and the gun layer on the artillery (the traverse layer on the Flak 36). Everything else is a passenger seat.
* ModelEngine's `hitbox` bone holds one hidden cube. Its width is the narrower side of the model's footprint and its height the model's height (aerials left out). The bone's pivot sets the eye height: the controlling seat plus 10 px. Widen it, or add `ob_` oriented sub-hitboxes, if you want the whole hull or wingspan to be hittable.
* In these copies the planes are moved back so that the model's origin, where the entity stands, is under the cockpit. In `models/` it is just in front of the propeller.
* Bones, uuids and animations are otherwise the same as in `models/` (or `lite/models/`), so the starter animations play unchanged. No other bone name starts with a plugin tag.
* `python tools/export_plugin.py` rewrites `plugin/` and `lite/plugin/` from `models/` and `lite/models/`, so run it after editing a model.

The BetterModel tags were taken from its source code (`BoneTags`). The ModelEngine names follow its wiki (*Bone Behaviors*: `mount` for the driver, `p_` for passengers, a `hitbox` bone for the main hitbox). Neither set has been tested on a live server yet.

Things to know:

1. **Size:** the tanks are about 6–9 m long and the fighters 9–11 m across at true scale. Java item models limit how big a single bone can be. BetterModel scales large bones down and back up again for display. Other plugins may reject them instead. If yours complains, scale the model down in Blockbench (*Transform → Scale*) or split the `hull` (or `fuselage` and wing) bones.
2. **Cube rotations (full models):** sloped armour, track links and trails use free angles. Some are multi-axis, and around 10–25 % of the cubes in each tank and gun aren't single-axis multiples of 22.5°. The planes use far more: their curved fuselages, tapered wings and propeller blades put about 55–65 % of their cubes at free angles. Generic Model format supports this. BetterModel handles it by giving each bone one display entity per group of cubes that share a rotation (up to a vanilla 22.5° step). `tools/export_plugin.py` prints an estimate of the display entities per model:

   | Models | Display entities per model (estimate) |
   |---|---|
   | Flak 36, M2A1, Pak 40, ZiS-3 | 14–21 |
   | Sherman, T-34-85, Tiger I, Panzer IV | 79–108 |
   | Bf 109, Zero, Yak-3, Fw 190, P-51D, Spitfire | 209–264 |

   So the planes cost about two to three tanks each. Keep that in mind if many will be on screen at once. ModelEngine's documentation only allows the vanilla rotations, so use the lightweight copies with it. The [lightweight versions](#lightweight-versions) avoid both problems: they need 5–33 displays each and use only rotations Minecraft accepts.

## Rebuilding / editing

The models are generated by Python scripts, so proportions, colours and markings can be changed in one place and rebuilt:

```bash
pip install -r requirements.txt
python tools/build_all.py              # every model (full and lightweight) + textures + previews + overviews
python tools/build_all.py tiger_i yak3 # just these (both versions)
python tools/build_all.py --no-preview # skip the (slow) preview renders
python tools/validate.py               # check every .bbmodel
python tools/export_plugin.py          # refresh the BetterModel / ModelEngine copies in plugin/ and lite/plugin/
python tools/export_configs.py         # refresh the server pack in server/WW2Vehicles/ (and check it)
python tools/render_anim.py            # animated GIFs in previews/anim/ and lite/previews/anim/ (slow: about a minute per model)
```

All three kinds of model share one toolkit in `tools/`. The validator checks each file's structure (outliner references, UUIDs, bone names, UV ranges, texture sizes) and its animations (every animator points at a real bone, keyframes are inside the animation, values are numbers). It also checks each model in world space:

* every animation bone is present;
* the model stands on the ground and nothing is more than 0.1 px below it (the gun trail spades are dug in on purpose). Tank tracks, plane main wheels and plane tail wheels must touch the ground;
* every moving part pivots on itself (tank guns pivot on trunnions just behind the mantlet);
* the propeller clears the ground at any blade angle;
* no marking or gun muzzle is hidden behind the surface it sits on.

For the lightweight models it also checks that every cube rotation is one Minecraft accepts, and that every cube is within 0.75 px of the same cube in the full model (1 px for markings, which are lifted clear of curved surfaces). It also checks that each lightweight animation matches the full model's, minus the bones that were merged.

A GitHub Actions workflow (`.github/workflows/validate.yml`) runs the linter and the validator on every push and pull request, and checks that `plugin/`, `lite/plugin/` and the server pack are up to date with the models. It then rebuilds the models and checks they still match the committed files (`tools/compare_models.py`).

| File | Purpose |
|---|---|
| `tools/bbgen.py` | model builder, materials and paint schemes, insignia, animation and `.bbmodel` writer, buried-face culling, flicker fix for faces in the same plane |
| `tools/paint.py` | paints the panel texture (outlines, highlights, rivets, panel lines, camouflage) |
| `tools/animations.py` | the starter animations |
| `tools/parts.py` | wheels, sprockets, idlers, tracks, barrels, muzzle brakes, tools |
| `tools/turrets.py` | the tank turrets |
| `tools/tanks.py`, `tools/artillery.py` | the tanks and guns |
| `tools/aircraft.py` | fuselage lofts, wings and tail surfaces, propeller, landing gear, ground-attitude solver |
| `tools/planes.py` | the six fighters |
| `tools/build_all.py` | builds every model (both versions), texture and preview |
| `tools/lite.py` | turns a full model into its lightweight version |
| `tools/render_preview.py` | standalone software renderer for the preview images (can also pose animations) |
| `tools/validate.py` | structure, world-space and animation checks |
| `tools/compare_models.py` | compares rebuilt models with the committed ones |
| `tools/export_plugin.py` | writes the BetterModel and ModelEngine copies in `plugin/` and `lite/plugin/`, and counts BetterModel display entities |
| `tools/export_configs.py` | writes the MythicMobs / ModelEngine server pack in `server/WW2Vehicles/` and checks every name in it |
| `tools/render_anim.py` | renders the animated GIF previews |

You can also edit the `.bbmodel` files directly in Blockbench. Re-running the generator will overwrite those edits. If you edit a lightweight model by hand, keep cube rotations to 0, ±22.5 or ±45° about one axis, or it will need extra display entities again.

Folder layout:

| Folder | Contents |
|---|---|
| `models/`, `textures/`, `previews/`, `plugin/` | full models, their textures, preview images and plugin-ready copies |
| `lite/models/`, `lite/textures/`, `lite/previews/`, `lite/plugin/` | the same for the lightweight versions |
| `server/` | the MythicMobs / ModelEngine server pack and its guide |
| `tools/` | the generator, validator and helper scripts |

## Accuracy notes

Dimensions are based on published figures for each vehicle (hull length, width, height, wheel and track sizes, gun lengths) and aircraft (span, length, wing chord, propeller diameter, track), simplified to blocky, cube-based geometry. National insignia are generic; the tanks carry no unit or turret numbers and the planes no unit codes. The aircraft paint schemes are typical of each type in 1943–45.

## License

Copyright (C) 2026 skvray

These models, textures, previews and scripts are free software: you can
redistribute them and/or modify them under the terms of the GNU General
Public License as published by the Free Software Foundation, either
version 3 of the License, or (at your option) any later version.

They are distributed in the hope that they will be useful, but WITHOUT ANY
WARRANTY; without even the implied warranty of MERCHANTABILITY or FITNESS
FOR A PARTICULAR PURPOSE. See the [LICENSE](LICENSE) file for details.
