# WW2 Tank, Artillery & Fighter Plane Blockbench Models

Fourteen WW2 models for Blockbench, made for Minecraft servers: four tanks, four artillery pieces and six fighter planes. Every model has bones you can animate (turret, gun, barrel recoil, wheels, hatches and trails; on the planes, propeller, control surfaces, canopy and landing gear), a set of starter animations that use them, and a hand-painted-style panel texture.

![overview](previews/overview.png)

![fighter planes](previews/overview_fighters.png)

| Model | File | Cubes | Notes |
|---|---|---|---|
| M4A3 Sherman (75mm) | `models/tanks/m4a3_sherman.bbmodel` | 768 | VVSS bogies, .50 cal on cupola, olive drab, stars |
| Panzerkampfwagen IV Ausf. H | `models/tanks/panzer_iv_h.bbmodel` | 804 | hull and turret Schürzen (separate bones), 3-tone camo |
| Tiger I Ausf. E (mid) | `models/tanks/tiger_i.bbmodel` | 758 | interleaved road wheels, 8.8 cm KwK 36 |
| T-34-85 (1944) | `models/tanks/t34_85.bbmodel` | 707 | Christie suspension, external fuel tanks, rear drive sprocket |
| 8.8 cm Flak 36 | `models/artillery/flak_36_88mm.bbmodel` | 159 | emplaced on cruciform platform, kill rings |
| 7.5 cm Pak 40 | `models/artillery/pak_40_75mm.bbmodel` | 128 | spaced double shield, trails spread |
| 105 mm Howitzer M2A1 | `models/artillery/m2a1_105mm_howitzer.bbmodel` | 115 | pneumatic tyres, lunette on left trail |
| 76 mm ZiS-3 | `models/artillery/zis_3_76mm.bbmodel` | 120 | tubular split trails, muzzle brake |
| Supermarine Spitfire LF Mk IXc | `models/fighters/spitfire_mk9.bbmodel` | 587 | RAF Ocean Grey / Dark Green over Medium Sea Grey, Sky spinner and band; elliptical wing, Hispano cannon |
| North American P-51D Mustang | `models/fighters/p51d_mustang.bbmodel` | 615 | natural metal, olive drab anti-glare panel, red nose; bubble canopy, belly radiator scoop |
| Messerschmitt Bf 109 G-6 | `models/fighters/bf109_g6.bbmodel` | 555 | RLM 74/75/76 with mottled sides, yellow lower cowling; braced tailplane, outward-retracting gear |
| Focke-Wulf Fw 190 A-8 | `models/fighters/fw190_a8.bbmodel` | 560 | RLM 74/75/76, red Defence-of-the-Reich band; radial engine with cooling fan |
| Yakovlev Yak-3 | `models/fighters/yak3.bbmodel` | 548 | VVS grey over light blue, red spinner; wing-root intakes, ventral radiator |
| Mitsubishi A6M5 Zero | `models/fighters/a6m5_zero.bbmodel` | 585 | IJN dark green over grey, black cowling, yellow leading-edge ID stripes |

Previews from four angles for each model are in `previews/`. Every file has been loaded and checked in the Blockbench web app (version 5.2.4): models, both textures and all animations load, and the animations play as intended.

## Conventions

* **Format:** Blockbench *Generic Model* (`model_format: free`), saved as project format 4.10, which Blockbench 4.10 and later (including 5.x) open.
* **Scale:** 16 units = 1 m, which is true 1:1 scale against a Minecraft player.
* **Orientation:** the vehicle or aircraft faces **north (−Z)**, +X is its right-hand side, Y = 0 is the ground and the model is centred on X = 0.
* **Textures:** every model has two textures. Both are embedded in the `.bbmodel` and also stored in `textures/`.
  * `textures/<model>_panels.png` (128–512 px square): every visible face of every model is painted on its own patch, at 1 px per unit (vanilla Minecraft texel density), in a chunky panel style: dark outlines, lighter top edges, rivets, and camouflage that carries over from one face to the next. The planes also get panel lines and their upper/lower colour split.
  * `textures/<model>.png` (256×256): an 8×8 grid of 32 px material swatches. It holds the national markings, track links, fans, gun muzzles and intakes, plus the faces that are completely buried inside other cubes of the same bone. Those can never be seen, so they take no space on the panel texture.
* **Plane ground attitude:** the fighters sit on their main wheels and tail wheel. The whole aircraft is pitched nose-up (12–14°) by the rotation of the root `plane` bone; set it to 0 for level flight.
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

The `seat_*` and `muzzle_*` bones are empty markers at crew positions and gun muzzles. Rename them to whatever your mount plugin expects (ModelEngine, for example, uses bone-name prefixes for seats). Bone names are unique within each model.

## Using them on a server

These are source models. Import them with your entity-model plugin (ModelEngine, BetterModel, etc.) as you would any Generic Model. Two things to know:

1. **Size:** the tanks are about 6–9 m long and the fighters 9–11 m across at true scale. Java item models limit how big a single bone can be, so plugins either scale big bones down or reject them. If yours complains, scale the model down in Blockbench (*Transform → Scale*) or split the `hull` (or `fuselage` and wing) bones.
2. **Cube rotations:** sloped armour, track links and trails use free angles. Some are multi-axis, and around 10–25 % of the cubes in each tank and gun aren't single-axis multiples of 22.5°. The planes use far more: their curved fuselages, tapered wings and propeller blades put about 55–65 % of their cubes at free angles. Generic Model format supports this. Plugins that bake cubes into vanilla Java item models may not; check your plugin's docs, especially before using the planes. The validator prints the count per model.

## Rebuilding / editing

The models are generated by Python scripts, so proportions, colours and markings can be changed in one place and rebuilt:

```bash
pip install -r requirements.txt
python tools/build_all.py              # every model + textures + previews + overview images
python tools/build_all.py tiger_i yak3 # just these
python tools/build_all.py --no-preview # skip the (slow) preview renders
python tools/validate.py               # check every .bbmodel
```

All three kinds of model share one toolkit in `tools/`. The validator checks each file's structure (outliner references, UUIDs, bone names, UV ranges, texture sizes) and its animations (every animator points at a real bone, keyframes are inside the animation, values are numbers). It also checks each model in world space:

* every animation bone is present;
* the model stands on the ground and nothing is below it (the gun trail spades are dug in on purpose). Tank tracks, plane main wheels and plane tail wheels must touch the ground;
* every moving part pivots on itself (tank guns pivot on trunnions just behind the mantlet);
* the propeller clears the ground at any blade angle.

A GitHub Actions workflow (`.github/workflows/validate.yml`) runs the linter and the validator on every push and pull request. It then rebuilds the models and checks they still match the committed files (`tools/compare_models.py`).

| File | Purpose |
|---|---|
| `tools/bbgen.py` | model builder, materials and paint schemes, insignia, animation and `.bbmodel` writer, buried-face culling |
| `tools/paint.py` | paints the panel texture (outlines, highlights, rivets, panel lines, camouflage) |
| `tools/animations.py` | the starter animations |
| `tools/parts.py` | wheels, sprockets, idlers, tracks, barrels, muzzle brakes, tools |
| `tools/turrets.py` | the tank turrets |
| `tools/tanks.py`, `tools/artillery.py` | the tanks and guns |
| `tools/aircraft.py` | fuselage lofts, wings and tail surfaces, propeller, landing gear, ground-attitude solver |
| `tools/planes.py` | the six fighters |
| `tools/build_all.py` | builds every model, texture and preview |
| `tools/render_preview.py` | standalone software renderer for the preview images (can also pose animations) |
| `tools/validate.py` | structure, world-space and animation checks |
| `tools/compare_models.py` | compares rebuilt models with the committed ones |

You can also edit the `.bbmodel` files directly in Blockbench. Re-running the generator will overwrite those edits.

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
