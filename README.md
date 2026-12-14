# WW2 Tank, Artillery & Fighter Plane Blockbench Models

Fourteen WW2 models for Blockbench, made for Minecraft servers: four tanks, four artillery pieces and six fighter planes. Every model has bones you can animate (turret, gun, barrel recoil, wheels, hatches and trails; on the planes, propeller, control surfaces, canopy and landing gear) and a textured, weathered paint scheme.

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

Previews from four angles for each model are in `previews/`.

## Conventions

* **Format:** Blockbench *Generic Model* (`model_format: free`), saved as project format 4.10. Blockbench 4.x and 5.x both open it.
* **Scale:** 16 units = 1 m, which is true 1:1 scale against a Minecraft player.
* **Orientation:** the vehicle or aircraft faces **north (−Z)**, +X is its right-hand side, Y = 0 is the ground and the model is centred on X = 0.
* **Turret panels:** each tank's turret is textured face by face in a chunky panel style: dark outlines, lighter top edges, rivets, and camo that carries over between panels. This lives in a second texture, `textures/<model>_panels.png`, which is also embedded in the `.bbmodel`.
* **Plane panels:** the fighters are painted the same way all over, not just on one part. Every face gets its own area of `textures/<model>_panels.png` (512×512) with the colour scheme, camouflage, outlines, panel lines and rivets.
* **Texture:** every model has one 256×256 PNG, embedded in the `.bbmodel` and also stored in `textures/`. The texture is an 8×8 grid of 32 px material swatches (paint, camo, track link, steel, rubber, grille, hatch, decals and so on). Ordinary faces sample at 1 px per unit, which matches vanilla Minecraft texel density. On the planes it only holds the national markings, gun muzzles and grilles.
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
2. **Cube rotations:** sloped armour, track links and trails use free angles. Some are multi-axis, and around 10–25 % of the cubes in each tank and gun aren't single-axis multiples of 22.5°. The planes use far more: their curved fuselages, tapered wings and propeller blades put about 55–65 % of their cubes at free angles. Generic Model format supports this. Plugins that bake cubes into vanilla Java item models may not; check your plugin's docs, especially before using the planes. Both validators print the count per model.

## Rebuilding / editing

The models are generated by Python scripts, so proportions, colours and markings can be changed in one place and rebuilt:

```bash
pip install numpy pillow
python tools/build_all.py              # all tanks and guns + textures + previews
python tools/build_all.py tiger_i      # just one
python tools/validate.py               # structural checks on every .bbmodel
python tools/aircraft/build_all.py         # all fighter planes + textures + previews
python tools/aircraft/build_all.py yak3    # just one
python tools/aircraft/validate.py          # structural and aircraft checks on the planes
```

The planes have their own toolkit in `tools/aircraft/`. It is based on the tank scripts, but its `bbgen.py`, `paint.py` and `validate.py` are aircraft versions, so keep the two folders separate. The aircraft validator also checks each plane in world space:

* every animation bone is present;
* the main wheels and tail wheel touch the ground and nothing is below it;
* the propeller clears the ground at any blade angle;
* every moving part pivots on itself.

| File | Purpose |
|---|---|
| `tools/bbgen.py` | model builder, procedural texture painter, `.bbmodel` writer |
| `tools/parts.py` | wheels, sprockets, idlers, tracks, barrels, muzzle brakes, tools |
| `tools/turrets.py` | the panel-style tank turrets |
| `tools/paint.py` | paints the turret panel texture (outlines, highlights, rivets, camo) |
| `tools/tanks.py`, `tools/artillery.py` | the vehicles |
| `tools/build_all.py` | builds every model, texture and preview |
| `tools/render_preview.py` | standalone software renderer for the preview images |
| `tools/validate.py` | checks outliner refs, UUIDs, bone names, UV ranges and texture sizes |
| `tools/aircraft/aircraft.py` | fuselage lofts, wings and tail surfaces, propeller, landing gear, ground-attitude solver |
| `tools/aircraft/planes.py` | the six fighters |
| `tools/aircraft/bbgen.py`, `paint.py` | aircraft versions of the model builder and panel painter (paint schemes, insignia) |
| `tools/aircraft/build_all.py`, `render_preview.py`, `validate.py` | build, preview and check the planes |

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
