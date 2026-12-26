# Ready-to-use server pack (ModelEngine 4 + MythicMobs)

`WW2Vehicles/` is a complete MythicMobs pack: the fourteen lightweight models and the configs that let players drive, fly and fire them. Nothing needs editing before use.

You need [MythicMobs](https://mythiccraft.io/) 5 and ModelEngine 4 (R4). MythicMobs Premium is not needed.

> **Try it on a test server first.** Every name in these configs has been checked against the models and the plugins' documentation, but they have not been run on a live server. Start with one tank and one plane; see [Things to check first](#things-to-check-first).

## Install

1. Copy the `WW2Vehicles` folder into `plugins/MythicMobs/packs/`.
2. Run `/meg reload models`, then `/mm reload`.
3. Give players the resource pack that ModelEngine writes to `plugins/ModelEngine/` (`resource pack.zip`), the same way you do for your other models.
4. Spawn a vehicle with `/mm mobs spawn ww2_tiger_i`, or get a spawn egg with `/mm egg get ww2_tiger_i`.

Don't also copy these models into `plugins/ModelEngine/blueprints/`: the pack brings its own.

| Tanks | Guns | Planes |
|---|---|---|
| `ww2_m4a3_sherman` | `ww2_flak_36_88mm` | `ww2_spitfire_mk9` |
| `ww2_panzer_iv_h` | `ww2_pak_40_75mm` | `ww2_p51d_mustang` |
| `ww2_t34_85` | `ww2_m2a1_105mm_howitzer` | `ww2_bf109_g6` |
| `ww2_tiger_i` | `ww2_zis_3_76mm` | `ww2_fw190_a8` |
| | | `ww2_yak3` |
| | | `ww2_a6m5_zero` |

## Controls

| Action | How |
|---|---|
| Get in | Right-click. The first player takes the controls; the next ones take the free crew seats (planes have one seat) |
| Drive | Movement keys. The towed guns can be pushed slowly; the Flak 36 is fixed in place |
| Fly | Movement keys, jump to climb, sneak to descend |
| Aim | Look. Tank turrets and the Flak 36 turn with the driver's view; the other guns and the planes turn as a whole |
| Fire | Right-click your own vehicle or another one while at the controls. Tanks and guns reload for 4–8 seconds; planes fire bursts |
| Get out | Sneak (planes: land first) |

Tracks, wheels and propellers turn, barrels recoil, and planes fold their landing gear when they are more than 5 blocks up. Shells and bullets hurt players and mobs but never damage blocks.

## Change things

| What | Where |
|---|---|
| Name, health, speed, armour (`DamageModifiers`) | `Mobs/ww2_<category>.yml` |
| Shell damage and blast radius | `ww2_<vehicle>_impact` in `Skills/ww2_<category>.yml` |
| Bullet damage (per round) | `ww2_<vehicle>_hit` in `Skills/ww2_fighters.yml` |
| Reload time | `Cooldown` of `ww2_<vehicle>_fire` |
| Range | `mr` of the `projectile` in `ww2_<vehicle>_shoot` |
| Explosion, tracers, engine sounds, craters | `Skills/ww2_common.yml` |

These files are written by `tools/export_configs.py`. If you use the generator, change the numbers in its `VEHICLES` table instead; running it again overwrites edits made here. It also checks that every model, animation, bone, seat and skill the configs name exists.

## Things to check first

* **Planes look right.** The fuselage and wings are one large bone, and the ModelEngine documentation gives no size limit for a bone. If a plane does not show or ModelEngine reports an error, scale the model down in Blockbench (*Transform → Scale*).
* **The turret leads the hull.** The hull turns to follow the driver as well, after the turret. If they always turn together, add `syncbody=false` to the `model{...}` line of that tank.
* **Jumping.** Tanks and guns use ModelEngine's walking controls, so the jump key makes them hop.
* **Level flight.** Planes use ModelEngine's flying controls: they climb and descend but do not bank or dive, and they can hover.
* **Barrels.** Barrels do not tilt on screen with the driver's view, but shots do go where the driver looks.
* **Firing from the seat.** A shot is a right-click on the vehicle you are driving. The driver's eyes are inside its hitbox, so this should work wherever they look; try it in every direction.
* **Hitboxes** are square and at most 4 blocks wide, so wing tips and long barrels cannot be hit.
