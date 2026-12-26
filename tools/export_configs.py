"""Write the ready-to-use server pack: server/WW2Vehicles/, a MythicMobs pack for ModelEngine 4.

usage: python tools/export_configs.py [--check]

The pack holds one mob per vehicle, their skills and its own copies of the lightweight models:

  server/WW2Vehicles/packinfo.yml
  server/WW2Vehicles/Mobs/ww2_<category>.yml      the vehicles: health, speed, model
  server/WW2Vehicles/Skills/ww2_common.yml        shared: boarding check, shell impact, wreck
  server/WW2Vehicles/Skills/ww2_<category>.yml    boarding, engine, landing gear, firing
  server/WW2Vehicles/models/<category>/ww2_<id>.bbmodel

The models are the ModelEngine copies that export_plugin.py makes, and on top of that:
  * the file name (= ModelEngine model id) starts with ww2_, so it cannot clash with other models,
  * tanks: `turret` becomes `hi_turret`, and on the Flak 36 `carriage` becomes `hi_carriage`: a
    ModelEngine head bone, which turns towards where the driver looks and takes everything
    inside it along,
  * tanks and guns get an empty `muzzle` bone at the end of the barrel, for the muzzle flash,
  * the hitbox is at most MAX_HITBOX wide, so planes and guns are not stopped by every tree,
  * the driver's eyes are always inside the hitbox: firing is a right-click on their own vehicle,
    which only registers from in there. The hitbox is raised above the driver's head and, in the
    tanks, the seat (an empty marker inside the hull) is moved back towards the middle.

Edit VEHICLES below (or the .yml files on the server) to change health, speed or damage.

Every run checks the result (check_pack): the files parse, every skill, model, animation and bone
the configs name exists, and every mechanic, condition, targeter and trigger is one of those in
KNOWN with attributes its documentation lists. --check compares the pack with what is committed and
exits 1 if it is out of date.
"""
import glob
import json
import os
import re
import sys
import uuid

import numpy as np
import yaml

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
ROOT = os.path.dirname(HERE)

from export_plugin import bones, dumps, export  # noqa: E402
from validate import world_points  # noqa: E402

PACK = os.path.join("server", "WW2Vehicles")
MAX_HITBOX = 64.0      # units (4 blocks)
HEADROOM = 32.0        # units from the driver's seat to the top of the hitbox (eyes: 16-26)
EYE_MARGIN = 4.0       # units from the driver's seat to the side of the hitbox, at least
SHOT_RADIUS = 0.6      # blocks
BURST = 6              # rounds each gun of a plane fires per click
TURNING = {"flak_36_88mm": "carriage"}          # head bone; tanks: the turret

# id: (name, health, movement speed, step height, main gun: damage, blast radius, reload seconds)
VEHICLES = {
    "tanks": {
        "m4a3_sherman": ("M4A3 Sherman", 500, 0.20, 1.0, 110, 3.0, 5),
        "panzer_iv_h": ("Panzer IV Ausf. H", 500, 0.19, 1.0, 120, 3.0, 5),
        "t34_85": ("T-34-85", 550, 0.23, 1.0, 135, 3.5, 6),
        "tiger_i": ("Tiger I", 900, 0.16, 1.0, 170, 3.5, 7),
    },
    "artillery": {
        "flak_36_88mm": ("8.8 cm Flak 36", 250, 0.0, 0.5, 170, 3.5, 5),
        "m2a1_105mm_howitzer": ("105 mm Howitzer M2A1", 200, 0.05, 1.0, 180, 5.0, 8),
        "pak_40_75mm": ("7.5 cm Pak 40", 150, 0.06, 1.0, 140, 2.5, 5),
        "zis_3_76mm": ("76 mm ZiS-3", 150, 0.06, 1.0, 120, 3.0, 4),
    },
    # planes: damage of one burst if every round hits, (unused), seconds between bursts
    "fighters": {
        "a6m5_zero": ("A6M5 Zero", 160, 0.60, 1.0, 70, 0, 1),
        "bf109_g6": ("Bf 109 G-6", 200, 0.65, 1.0, 70, 0, 1),
        "fw190_a8": ("Fw 190 A-8", 240, 0.65, 1.0, 100, 0, 1),
        "p51d_mustang": ("P-51D Mustang", 220, 0.70, 1.0, 70, 0, 1),
        "spitfire_mk9": ("Spitfire Mk IX", 200, 0.65, 1.0, 80, 0, 1),
        "yak3": ("Yak-3", 190, 0.65, 1.0, 70, 0, 1),
    },
}
HEAD = """# WW2 vehicles - {what}
# Written by tools/export_configs.py. Safe to edit here; see server/README.md.

"""


# ---- models -----------------------------------------------------------------------------------
def _bone(d, name):
    return next((b for b in bones(d["outliner"]) if b["name"] == name), None)


def pack_model(ident, cat):
    """(pack model, facts about it the configs need) for one vehicle."""
    path = os.path.join(ROOT, "lite", "models", cat, ident + "_lite.bbmodel")
    with open(path, encoding="utf-8") as fh:
        src = json.load(fh)
    d, _, _ = export(src, ident + "_lite", "modelengine")
    mid = "ww2_" + ident
    ns = uuid.uuid5(uuid.NAMESPACE_URL, "ww2-blockbench-models/" + mid)
    d["name"] = mid
    if "model_identifier" in d:
        d["model_identifier"] = mid
    muzzles = [b["name"] for b in bones(d["outliner"]) if b["name"].startswith("muzzle_")]
    if cat != "fighters":
        els = {e["uuid"]: e for e in d["elements"]}
        bore = [(b, els[c]) for b in bones(d["outliner"]) for c in b["children"]
                if isinstance(c, str) and els[c]["name"] == "bore"]
        if len(bore) != 1:
            raise ValueError(f"{ident}: expected one muzzle bore, found {len(bore)}")
        parent, cube = bore[0]
        parent["children"].append({
            "name": "muzzle", "origin": [round((a + b) / 2, 4) for a, b in zip(cube["from"], cube["to"])],
            "color": 0, "uuid": str(uuid.uuid5(ns, "muzzle")), "export": True, "mirror_uv": False,
            "isOpen": False, "locked": False, "visibility": True, "autouv": 0, "children": []})
        muzzles = ["muzzle"]
    turning = "turret" if cat == "tanks" else TURNING.get(ident)
    if turning:
        head = _bone(d, turning)
        head["name"] = "hi_" + turning
        for a in d.get("animations", []):
            if head["uuid"] in a.get("animators", {}):
                a["animators"][head["uuid"]]["name"] = head["name"]
    hit = next(e for e in d["elements"] if e["name"] == "hitbox")
    half = min(hit["to"][0], MAX_HITBOX / 2)
    for ax in (0, 2):
        hit["from"][ax], hit["to"][ax] = -half, half
    _, _, mats = world_points(d)

    def at(name):
        return (mats[name] @ np.array(list(_bone(d, name)["origin"]) + [1.0]))[:3]
    seat = at("mount")
    room = half - EYE_MARGIN
    if np.hypot(seat[0], seat[2]) > room:
        z = float(np.copysign(np.sqrt(room ** 2 - seat[0] ** 2), seat[2]))
        _bone(d, "mount")["origin"][2] = round(_bone(d, "mount")["origin"][2] + z - float(seat[2]), 4)
        seat = at("mount")
    hit["to"][1] = round(max(hit["to"][1], float(seat[1]) + HEADROOM), 4)
    # a shot must start outside the vehicle's own (square, never turning) hitbox whichever way the
    # driver looks: half its diagonal, plus the projectile's radius, plus how far the seat is off centre
    clear = half / 16 * 1.415 + SHOT_RADIUS + 0.2 + float(np.hypot(seat[0], seat[2])) / 16
    return d, {
        "clear": round(clear, 2),
        "in_hitbox": bool(np.hypot(seat[0], seat[2]) <= room + 0.01 and seat[1] + HEADROOM <= hit["to"][1] + 0.01),
        "mid": mid, "muzzles": muzzles, "turning": turning,
        "seats": [b["name"][2:] for b in bones(d["outliner"]) if b["name"].startswith("p_")],
        # every muzzle from the driver's seat, in blocks: (to the side, up, forward)
        "offsets": [tuple(round(float(v), 2) for v in ((at(m) - seat) / 16 * (1, 1, -1))) for m in muzzles],
        "anims": {a["name"]: a for a in d["animations"]},
    }


# ---- configs ----------------------------------------------------------------------------------
def mob(ident, cat, v, f):
    name, health, speed, step = v[:4]
    mid = f["mid"]
    s = [f"- model{{mid={mid};usm=true;drive=true;ride=true;save=true;step={step:g}}} @self ~onSpawn"]
    if f["turning"]:
        s += ["# the turret follows the driver's view sideways only"] if cat == "tanks" else \
             ["# the gun turns on its base with the gunner's view, sideways only"]
        s += [f"- lockmodelhead{{mid={mid};lockpitch=true;lockyaw=false}} @self ~onSpawnOrLoad"]
    walk = {"tanks": "drive", "artillery": "wheels_roll" if "wheels_roll" in f["anims"] else None}.get(cat)
    if walk:
        s += ["# tracks and wheels turn while it moves" if cat == "tanks" else "# wheels turn while the crew pushes it",
              f"- defaultstate{{mid={mid};type=walk;state={walk};li=4;lo=4}} @self ~onSpawnOrLoad"]
    s += [f"- skill{{s={mid}_click}} @trigger ~onInteract",
          f"- skill{{s={mid}_fire}} @self ~onSignal:WW2_FIRE",
          f"- skill{{s={mid}_engine}} @self ~onTimer:5"]
    if cat != "artillery":
        s += [f"- skill{{s=ww2_{cat}_noise}} @self ~onTimer:{40 if cat == 'fighters' else 5}"]
    if cat == "fighters":
        s += [f"- skill{{s={mid}_airborne}} @self ~onTimer:5"]
    s += [f"- dismountallmodel{{mid={mid}}} @self ~onDeath", "- skill{s=ww2_wreck} @self ~onDeath"]
    lines = "\n".join("  " + x for x in s)
    return f"""{mid}:
  Type: PIG
  Display: '&f{name}'
  Health: {health}
  Options:
    MovementSpeed: {speed:g}
    KnockbackResistance: 1
    Despawn: PERSISTENT
    Adult: true
    Interactable: true
    Silent: true
    PreventOtherDrops: true
    PreventLeashing: true
  AIGoalSelectors:
  - clear
  AITargetSelectors:
  - clear
  DamageModifiers:
  - ENTITY_ATTACK 0.1
  - ENTITY_SWEEP_ATTACK 0
  - PROJECTILE {0.1 if cat != 'fighters' else 0.5:g}
  - FALL 0
  - FIRE_TICK 0.2
  - DROWNING 0
  - SUFFOCATION 0
  - CRAMMING 0
  Skills:
{lines}
"""


def skills(ident, cat, v, f):
    mid, reload_s = f["mid"], v[6]
    mode = "flying" if cat == "fighters" else "walking"
    driver = {"tanks": "driver", "artillery": "gunner", "fighters": "pilot"}[cat]
    anims = f["anims"]
    head = f"# ---- {v[0]} " + "-" * max(4, 80 - len(v[0]))
    leave = "sneak to descend, and to get out once landed" if cat == "fighters" else "sneak to get out"
    out = [head]
    # boarding
    out.append(f"""{mid}_click:
  Conditions:
  - modelhasdriver false
  TriggerConditions:
  - drivingmodel false
  - ridingmodel false
  FailedConditionsSkill: {mid}_occupied
  Skills:
  - aura{{auraName=ww2_boarding;d=20}} @self
  - mountmodel{{mid={mid};m={mode};int=true}} @trigger
  - actionmessage{{m="&f{v[0]}&7 - right-click to fire, {leave}"}} @trigger""")
    if f["seats"]:
        out.append(f"""# the {driver}'s seat is taken: use a free crew seat. Somebody already driving: fire
{mid}_occupied:
  TriggerConditions:
  - drivingmodel false
  - ridingmodel false
  FailedConditionsSkill: ww2_trigger_pulled
  Skills:
  - mountmodel{{mid={mid};d=false;p={','.join(f['seats'])}}} @trigger""")
    else:
        out.append(f"""# single-seater: only a player who is driving something can fire
{mid}_occupied:
  Skills:
  - skill{{s=ww2_trigger_pulled}} @trigger""")
    # engine / crew
    if cat == "fighters":
        start = [f"- state{{mid={mid};s=propeller;l=LOOP;pr=2;li=10;lo=10}} @self",
                 "- sound{s=entity.firework_rocket.launch;v=1;p=0.5} @self"]
        end = [f"- state{{mid={mid};s=propeller;r=true;pr=2}} @self"]
    elif cat == "tanks":
        start = ["- sound{s=block.iron_trapdoor.close;v=1;p=0.6} @self"]
        end = ["- sound{s=block.iron_trapdoor.open;v=1;p=0.6} @self"]
    else:
        start, end = ["- sound{s=block.iron_trapdoor.open;v=1;p=0.8} @self"], None
    aura = f"auraName=ww2_crewed;d=10;onStart={mid}_engine_on"
    if end:
        aura += f";onEnd={mid}_engine_off"
    out.append(f"""{mid}_engine:
  Conditions:
  - modelhasdriver true
  Skills:
  - aura{{{aura}}} @self
{mid}_engine_on:
  Skills:
""" + "\n".join("  " + x for x in start))
    if end:
        out.append(f"{mid}_engine_off:\n  Skills:\n" + "\n".join("  " + x for x in end))
    if cat == "fighters":
        out.append(f"""# wheels up more than 5 blocks above the ground, down again when lower
{mid}_airborne:
  Conditions:
  - modelhasdriver true
  - altitude{{h=>5;mH=256}} true
  Skills:
  - aura{{auraName=ww2_airborne;d=10;onStart={mid}_gear_up;onEnd={mid}_gear_down}} @self
{mid}_gear_up:
  Skills:
  - state{{mid={mid};s=gear_retract;l=HOLD;pr=3}} @self
  - sound{{s=block.piston.contract;v=1;p=0.6}} @self
{mid}_gear_down:
  Skills:
  - state{{mid={mid};s=gear_retract;r=true;pr=3;i=true}} @self
  - state{{mid={mid};s=gear_extend;l=ONCE;pr=3}} @self
  - sound{{s=block.piston.extend;v=1;p=0.6}} @self""")
    # firing: the vehicle shows it, the driver casts it (so it goes where they look)
    if cat == "fighters":
        flash = "\n".join(f"  - particles{{p=flame;a=2;hs=0.05;vs=0.05;s=0.02;repeat={BURST - 1};repeatInterval=2}} "
                          f"@modelpart{{mid={mid};pid={m}}}" for m in f["muzzles"])
        shots, lines = [], {}
        for o in f["offsets"]:              # guns less than a block apart share one line of fire
            lines.setdefault(round(o[0]), []).append(o)
        for group in lines.values():
            side, up, fwd = (round(float(x), 2) + 0.0 for x in np.mean(group, 0))
            shots.append(f"  - projectile{{onTick=ww2_tracer;onHit={mid}_hit;onEnd=ww2_bullet_end;v=90;i=1;mr=90;"
                         f"hR={SHOT_RADIUS:g};vR={SHOT_RADIUS:g};hp=true;hnp=true;ham=true;ti=3;syo={up:g};"
                         f"sfo={max(fwd, f['clear']):g};sso={side:g};eso=0;repeat={BURST - 1};repeatInterval=2}} "
                         "@Forward{f=60;uel=true}")
        out.append(f"""{mid}_fire:
  Conditions:
  - modelhasdriver true
  - hasaura{{aura=ww2_boarding}} false
  Cooldown: {reload_s}
  Skills:
  - sudoskill{{s={mid}_shoot}} @modeldriver
  - sound{{s=entity.firework_rocket.blast;v=3;p=0.7;repeat={BURST - 1};repeatInterval=2}} @self
{flash}
{mid}_shoot:
  Skills:
""" + "\n".join(shots) + f"""
{mid}_hit:
  Skills:
  - damage{{a={v[4] / BURST / len(shots):.1f};pi=true}}""")
    else:
        side, up, fwd = f["offsets"][0]
        out.append(f"""{mid}_fire:
  Conditions:
  - modelhasdriver true
  - hasaura{{aura=ww2_boarding}} false
  Cooldown: {reload_s}
  OnCooldownSkill: ww2_reloading
  Skills:
  - state{{mid={mid};s=fire;l=ONCE;pr=10}} @self
  - sudoskill{{s={mid}_shoot}} @modeldriver
  - sound{{s=entity.generic.explode;v=5;p=0.7}} @self
  - sound{{s=entity.firework_rocket.large_blast;v=5;p=0.5}} @self
  - particles{{p=flame;a=20;hs=0.2;vs=0.2;s=0.08}} @modelpart{{mid={mid};pid=muzzle}}
  - particles{{p=large_smoke;a=25;hs=0.4;vs=0.4;s=0.04}} @modelpart{{mid={mid};pid=muzzle}}
  - recoil{{r=1;pitch=-2to-1}} @modeldriver
{mid}_shoot:
  Skills:
  - projectile{{onTick=ww2_shell_trail;onEnd={mid}_impact;v=90;i=1;mr=110;hR={SHOT_RADIUS:g};vR={SHOT_RADIUS:g};hp=true;hnp=true;ham=true;ti=4;syo={up:g};sfo={max(fwd, f['clear']):g}}} @Forward{{f=80;uel=true}}
{mid}_impact:
  Skills:
  - skill{{s=ww2_explosion}} @origin
  - damage{{a={v[4]}}} @EntitiesNearOrigin{{r={v[5]:g};targetself=false;targetplayers=true;targetanimals=true;targetcreatures=true;targetvillagers=true}}""")
    assert "fire" in anims or cat == "fighters"
    return "\n\n".join(out) + "\n"


COMMON = """# Right-click while driving. The click may land on any vehicle (your own, or the one you aim
# at), so it is passed on to the vehicle the player is really driving.
ww2_trigger_pulled:
  TriggerConditions:
  - drivingmodel true
  Skills:
  - sudoskill{s=ww2_send_fire} @trigger
ww2_send_fire:
  Skills:
  - signal{s=WW2_FIRE} @mountedmodel

ww2_reloading:
  Skills:
  - actionmessage{m="&7Reloading..."} @modeldriver

# engines, only while somebody is at the controls
ww2_tanks_noise:
  Conditions:
  - modelhasdriver true
  Skills:
  - sound{s=block.piston.extend;v=0.3;p=0.5} @self
ww2_fighters_noise:
  Conditions:
  - modelhasdriver true
  Skills:
  - sound{s=entity.bee.loop_aggressive;v=2;p=0.5} @self

ww2_shell_trail:
  Skills:
  - particles{p=smoke;a=2;hs=0.03;vs=0.03;s=0} @origin
ww2_tracer:
  Skills:
  - particles{p=crit;a=1;s=0} @origin
ww2_bullet_end:
  Skills:
  - particles{p=smoke;a=4;hs=0.1;vs=0.1;s=0.02} @origin

# Looks and sounds only: blocks are never damaged. For craters add
#   - explosion{yield=3;blockdamage=true} @origin
# but note that MythicMobs says this ignores region protection.
ww2_explosion:
  Skills:
  - particles{p=explosion_emitter;a=1;s=0} @origin
  - particles{p=large_smoke;a=40;hs=1;vs=0.8;s=0.05} @origin
  - sound{s=entity.generic.explode;v=5;p=0.9} @origin

ww2_wreck:
  Skills:
  - particles{p=explosion_emitter;a=2;hs=1;vs=0.5;s=0;y=1} @self
  - particles{p=large_smoke;a=80;hs=1.5;vs=1;s=0.05;y=1} @self
  - particles{p=flame;a=60;hs=1.2;vs=0.8;s=0.05;y=1} @self
  - sound{s=entity.generic.explode;v=6;p=0.6} @self
"""

PACKINFO = """Name: WW2 Vehicles
Version: 1.0.0
Author: skvray
Icon: MINECART
URL: https://github.com/skvray/WW2-blockbench-models-
Description:
- 4 tanks, 4 guns and 6 fighters to drive, fly and fire.
- Needs ModelEngine 4.
"""


def build():
    """{path inside the pack: text}, {model id: facts}"""
    files, facts = {"packinfo.yml": PACKINFO}, {}
    files["Skills/ww2_common.yml"] = HEAD.format(what="shared skills") + COMMON
    for cat, vs in VEHICLES.items():
        have = {os.path.basename(p)[:-len("_lite.bbmodel")]
                for p in glob.glob(os.path.join(ROOT, "lite", "models", cat, "*.bbmodel"))}
        if have != set(vs):
            raise ValueError(f"{cat}: VEHICLES and lite/models differ: {sorted(have ^ set(vs))}")
        mobs, sk = [], []
        for ident, v in vs.items():
            d, f = pack_model(ident, cat)
            facts[f["mid"]] = f | {"bones": {re.sub(r"^(hi|p)_", "", b["name"]) for b in bones(d["outliner"])}}
            files[f"models/{cat}/{f['mid']}.bbmodel"] = dumps(d)
            mobs.append(mob(ident, cat, v, f))
            sk.append(skills(ident, cat, v, f))
        files[f"Mobs/ww2_{cat}.yml"] = HEAD.format(what=cat) + "\n".join(mobs)
        files[f"Skills/ww2_{cat}.yml"] = HEAD.format(what=f"{cat}: skills") + "\n".join(sk)
    return files, facts


# ---- checks -----------------------------------------------------------------------------------
# Everything the pack uses, with the attributes it may set, as documented on wiki.mythiccraft.io
# (Dec 2026). None of it needs MythicMobs Premium.
UNIVERSAL = {"repeat", "repeatInterval"}
KNOWN = {
    "mechanic": {
        "model": {"mid", "usm", "drive", "ride", "save", "step"},
        "lockmodelhead": {"mid", "lockpitch", "lockyaw"},
        "defaultstate": {"mid", "type", "state", "li", "lo"},
        "state": {"mid", "s", "l", "pr", "li", "lo", "r", "i"},
        "mountmodel": {"mid", "m", "int", "d", "p"},
        "dismountallmodel": {"mid"},
        "skill": {"s"}, "sudoskill": {"s"}, "signal": {"s"},
        "aura": {"auraName", "d", "onStart", "onEnd"},
        "actionmessage": {"m"}, "sound": {"s", "v", "p"}, "recoil": {"r", "pitch"},
        "particles": {"p", "a", "hs", "vs", "s", "y"}, "damage": {"a", "pi"},
        "projectile": {"onTick", "onHit", "onEnd", "v", "i", "mr", "hR", "vR", "hp", "hnp", "ham", "ti",
                       "syo", "sfo", "sso", "eso"},
    },
    "condition": {"modelhasdriver": set(), "drivingmodel": set(), "ridingmodel": set(),
                  "hasaura": {"aura"}, "altitude": {"h", "mH"}},
    "targeter": {"self": set(), "trigger": set(), "origin": set(), "modeldriver": set(), "mountedmodel": set(),
                 "Forward": {"f", "uel"}, "modelpart": {"mid", "pid"},
                 "EntitiesNearOrigin": {"r", "targetself", "targetplayers", "targetanimals", "targetcreatures",
                                        "targetvillagers"}},
    "trigger": {"onSpawn", "onSpawnOrLoad", "onInteract", "onSignal", "onTimer", "onDeath"},
    "sound": {"entity.generic.explode", "entity.firework_rocket.blast", "entity.firework_rocket.large_blast",
              "entity.firework_rocket.launch", "entity.bee.loop_aggressive", "block.piston.extend",
              "block.piston.contract", "block.iron_trapdoor.open", "block.iron_trapdoor.close"},
    "particle": {"flame", "smoke", "large_smoke", "crit", "explosion_emitter"},
}
CALL = r"([A-Za-z]+)(?:\{(.*?)\})?"
LINE = re.compile(rf"^{CALL}(?: @{CALL})?(?: ~(\w+)(?::(\w+))?)?$")


def _attrs(text, where, errors):
    out = {}
    for part in filter(None, re.split(r';(?=(?:[^"]*"[^"]*")*[^"]*$)', text or "")):
        k, eq, v = part.partition("=")
        if not eq or not v or k in out:
            errors.append(f"{where}: bad attribute {part!r}")
        out[k] = v
    return out


def check_pack(files, facts):
    """Problems in the pack: [] when every reference resolves."""
    errors, skill, mobs, used, sent, heard = [], {}, {}, set(), set(), set()
    for path, text in files.items():
        if not path.endswith(".yml"):
            continue
        for no, line in enumerate(text.splitlines(), 1):
            if "\t" in line or line != line.rstrip():
                errors.append(f"{path}:{no}: tab or trailing space")
        keys = re.findall(r"^([\w]+):", text, re.M)
        for k in {k for k in keys if keys.count(k) > 1}:
            errors.append(f"{path}: {k} is defined twice")
        data = yaml.safe_load(text)
        if path == "packinfo.yml":
            continue
        group = mobs if path.startswith("Mobs/") else skill
        for k, v in data.items():
            if k in group:
                errors.append(f"{path}: {k} is defined twice")
            group[k] = v

    def attrs(kind, name, text, where):
        if name not in KNOWN[kind]:
            errors.append(f"{where}: unknown {kind} {name}")
            return {}
        a = _attrs(text, where, errors)
        extra = set(a) - KNOWN[kind][name] - (UNIVERSAL if kind == "mechanic" else set())
        if extra:
            errors.append(f"{where}: {name} has no attribute {', '.join(sorted(extra))}")
        return a

    def model(a, where, owner):
        f = facts.get(a.get("mid"))
        if f is None:
            errors.append(f"{where}: unknown model {a.get('mid')}")
        elif owner and a["mid"] != owner:
            errors.append(f"{where}: uses the model of another vehicle, {a['mid']}")
        return f

    def line(text, where, owner, in_mob):
        m = LINE.match(text)
        if not m:
            errors.append(f"{where}: cannot read {text!r}")
            return
        name, at, tgt, tat, trig, targ = m.groups()
        a = attrs("mechanic", name, at, where)
        if bool(trig) != in_mob:
            errors.append(f"{where}: triggers belong on mob lines, and only there")
        if trig and trig not in KNOWN["trigger"]:
            errors.append(f"{where}: unknown trigger {trig}")
        if trig == "onSignal":
            heard.add(targ)
        if name == "signal":
            sent.add(a.get("s"))
        if tgt:
            t = attrs("targeter", tgt, tat, where)
            if tgt == "modelpart":
                f = model(t, where, owner)
                if f and t.get("pid") not in f["bones"]:
                    errors.append(f"{where}: {t['mid']} has no bone {t.get('pid')}")
        f = model(a, where, owner) if "mid" in KNOWN["mechanic"].get(name, ()) else None
        if f:
            anim = a.get("s") if name == "state" else a.get("state") if name == "defaultstate" else None
            if anim and anim not in f["anims"]:
                errors.append(f"{where}: {a['mid']} has no animation {anim}")
            if name == "mountmodel":
                if a.get("d") == "false":
                    for p in a.get("p", "").split(","):
                        if p not in f["seats"]:
                            errors.append(f"{where}: {a['mid']} has no seat {p}")
                elif a.get("m") not in ("walking", "flying") or "mount" not in f["bones"]:
                    errors.append(f"{where}: bad driver seat or controller")
        if name == "sound" and a.get("s") not in KNOWN["sound"]:
            errors.append(f"{where}: unknown sound {a.get('s')}")
        if name == "particles" and a.get("p") not in KNOWN["particle"]:
            errors.append(f"{where}: unknown particle {a.get('p')}")
        refs = [a[k] for k in ("onStart", "onTick", "onHit", "onEnd") if k in a]
        if name in ("skill", "sudoskill"):
            refs.append(a.get("s"))
        ref_skills(refs, where)

    def ref_skills(refs, where):
        for r in refs:
            used.add(r)
            if r not in skill:
                errors.append(f"{where}: unknown skill {r}")

    for mname, m in mobs.items():
        if mname not in facts:
            errors.append(f"mob {mname}: no model of that name")
        for s in m["Skills"]:
            line(s, f"mob {mname}", mname, True)
    for sname, s in skill.items():
        owner = next((k for k in facts if sname.startswith(k + "_")), None)
        extra = set(s) - {"Conditions", "TriggerConditions", "FailedConditionsSkill", "Cooldown", "OnCooldownSkill",
                          "Skills"}
        if extra:
            errors.append(f"skill {sname}: unknown option {', '.join(sorted(extra))}")
        ref_skills([s[k] for k in ("FailedConditionsSkill", "OnCooldownSkill") if k in s], f"skill {sname}")
        for c in s.get("Conditions", []) + s.get("TriggerConditions", []):
            m = re.match(rf"^{CALL} (true|false)$", c)
            if not m:
                errors.append(f"skill {sname}: cannot read condition {c!r}")
            else:
                attrs("condition", m[1], m[2], f"skill {sname}")
        for x in s["Skills"]:
            line(x, f"skill {sname}", owner, False)
    errors += [f"skill {k} is never used" for k in skill if k not in used]
    errors += [f"{k}: the driver's eyes can be outside the hitbox" for k, f in facts.items() if not f["in_hitbox"]]
    errors += [f"model {k} has no mob" for k in facts if k not in mobs]
    if sent != heard:
        errors.append(f"signals sent {sorted(sent)} and heard {sorted(heard)} differ")
    return errors


def main(argv):
    files, facts = build()
    errors = check_pack(files, facts)
    for e in errors:
        print("!! " + e)
    if errors:
        return 1
    base = os.path.join(ROOT, PACK)
    old = {os.path.relpath(p, base).replace(os.sep, "/") for p in glob.glob(os.path.join(base, "**", "*"), recursive=True)
           if os.path.isfile(p)}
    extra = sorted(old - set(files))
    if "--check" in argv:
        stale = extra
        for rel, text in files.items():
            p = os.path.join(base, *rel.split("/"))
            if rel not in old or open(p, encoding="utf-8").read() != text:
                stale.append(rel)
        if stale:
            print("out of date (run python tools/export_configs.py): " + ", ".join(sorted(stale)))
            return 1
    else:
        for rel, text in files.items():
            p = os.path.join(base, *rel.split("/"))
            os.makedirs(os.path.dirname(p), exist_ok=True)
            with open(p, "w", encoding="utf-8", newline="\n") as fh:
                fh.write(text)
        if extra:
            print("not part of the pack, delete if unwanted: " + ", ".join(extra))
    n = sum(p.endswith(".yml") for p in files)
    print(f"{PACK}: {len(facts)} vehicles, {n} config files, {len(files) - n} models, all references resolve")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
