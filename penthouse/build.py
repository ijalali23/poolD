"""The penthouse in Blender, built from plan.pdf.

Walls and columns are traced off the plan (walls.json); rooms, doors, windows and furniture are read off it
(plan.json). Every slab panel, column, wall, lintel, floor tile, plank, frame, pane and piece of furniture is its own
object tagged with its build stage, so film.py can fly them in by stage and count them. Materials and plants are CC0
from Poly Haven (fetch_assets.py).

Run (Blender as a Python module, or `blender -b -P build.py -- ...`):
  python build.py dollhouse living terrace --look day --samples 32 --res 960x540
Stills land in out/render_<shot>_<look>.png; --blend also saves the scene there.
"""
import json
import math
import os
import sys
import time

import bpy  # isort: skip (the bpy module must load before bmesh and mathutils)
import bmesh
from mathutils import Vector

HERE = os.path.dirname(os.path.abspath(__file__))
PLAN = json.load(open(os.path.join(HERE, "plan.json")))
WALLS = json.load(open(os.path.join(HERE, "walls.json")))
ASSET_DIR = os.environ.get("BLUEPRINT_ASSETS", os.path.join(HERE, "assets"))
ASSETS = json.load(open(os.path.join(ASSET_DIR, "assets.json")))
OUT = os.environ.get("BLUEPRINT_OUT", os.path.join(HERE, "out"))
os.makedirs(OUT, exist_ok=True)

argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else sys.argv[1:]
SHOTS, OPTS = [], {}
i = 0
while i < len(argv):
    if argv[i].startswith("--"):
        if i + 1 < len(argv) and not argv[i + 1].startswith("--"):
            OPTS[argv[i][2:]] = argv[i + 1]
            i += 2
        else:
            OPTS[argv[i][2:]] = True
            i += 1
    else:
        SHOTS.append(argv[i])
        i += 1
SAMPLES = int(OPTS.get("samples", 32))
RES = tuple(map(int, str(OPTS.get("res", "960x540")).split("x")))
LOOK = OPTS.get("look", "day")
DOOR_OPEN = float(OPTS.get("doors", 78))  # degrees the room doors stand open
FILM = bool(OPTS.get("film"))  # set by film.py: build only, no stills
if LOOK not in ("day", "dusk"):
    raise SystemExit("--look must be day or dusk")

A = PLAN["assumed"]
H, DOOR_HEAD, GLAZING_HEAD = A["height"], A["door_head"], A["glazing_head"]
PARAPET = 1.1
FLOOR_TOP = 0.02  # finished floor above the structural slab
CX, CY = 7.0, 11.9  # plan point that sits on the world origin
t0 = time.time()


def P(x, y):
    """Plan metres (x east, y south) to world XY (y north)."""
    return Vector((x - CX, CY - y))


# ---------------------------------------------------------------- scene
bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
scene.render.engine = "CYCLES"
scene.cycles.device = "CPU"
scene.cycles.samples = SAMPLES
scene.cycles.use_adaptive_sampling = True
scene.cycles.use_denoising = True
scene.cycles.max_bounces = 8
scene.cycles.diffuse_bounces = 4
scene.cycles.glossy_bounces = 3
scene.cycles.transmission_bounces = 6
scene.cycles.transparent_max_bounces = 12
scene.render.resolution_x, scene.render.resolution_y = RES
scene.render.resolution_percentage = 100
scene.render.image_settings.file_format = "PNG"
for transform in ("Khronos PBR Neutral", "Standard"):  # AgX washes warm light to beige
    try:
        scene.view_settings.view_transform = transform
        break
    except TypeError:
        pass

ROOT = scene.collection
INTERIOR = bpy.data.collections.new("interior_only")  # ceiling and its lights: hidden in the dollhouse view
ROOT.children.link(INTERIOR)

STAGE = ["misc"]  # the build stage new objects are tagged with
PARTS = []  # (object, stage), in build order: film.py flies these in


def link(o, coll=None):
    (coll or ROOT).objects.link(o)
    o["stage"] = STAGE[0]
    PARTS.append((o, STAGE[0]))
    return o


# ---------------------------------------------------------------- materials
def node_material(name):
    m = bpy.data.materials.new(name)
    if m.node_tree is None or "Principled BSDF" not in m.node_tree.nodes:  # Blender before 5.0
        m.use_nodes = True
    return m


def principled(name, color, rough=0.5, metal=0.0, emission=None, strength=0.0):
    m = node_material(name)
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*color, 1)
    b.inputs["Roughness"].default_value = rough
    b.inputs["Metallic"].default_value = metal
    if emission:
        b.inputs["Emission Color"].default_value = (*emission, 1)
        b.inputs["Emission Strength"].default_value = strength
    return m


def textured(name, tex, size, rot=0.0, value=1.0, sat=1.0, rough=(1.0, 0.0), normal=1.0):
    """A Poly Haven texture box-projected in world space, so neighbouring tiles each show a different patch."""
    m = node_material(name)
    N, L = m.node_tree.nodes, m.node_tree.links
    b = N["Principled BSDF"]
    geo = N.new("ShaderNodeNewGeometry")
    mp = N.new("ShaderNodeMapping")
    mp.inputs["Scale"].default_value = (1 / size,) * 3
    mp.inputs["Rotation"].default_value = (0, 0, rot)
    L.new(geo.outputs["Position"], mp.inputs["Vector"])
    maps = ASSETS[tex]

    def image(path, is_color):
        n = N.new("ShaderNodeTexImage")
        n.image = bpy.data.images.load(path, check_existing=True)
        if not is_color:
            n.image.colorspace_settings.name = "Non-Color"
        n.projection = "BOX"
        n.projection_blend = 0.2
        L.new(mp.outputs["Vector"], n.inputs["Vector"])
        return n.outputs["Color"]

    col = image(maps["diff"], True)
    if value != 1.0 or sat != 1.0:
        hs = N.new("ShaderNodeHueSaturation")
        hs.inputs["Saturation"].default_value = sat
        hs.inputs["Value"].default_value = value
        L.new(col, hs.inputs["Color"])
        col = hs.outputs["Color"]
    L.new(col, b.inputs["Base Color"])
    if "rough" in maps:
        ma = N.new("ShaderNodeMath")
        ma.operation = "MULTIPLY_ADD"
        ma.inputs[1].default_value, ma.inputs[2].default_value = rough
        L.new(image(maps["rough"], False), ma.inputs[0])
        L.new(ma.outputs["Value"], b.inputs["Roughness"])
    if "nor" in maps and normal > 0:
        nm = N.new("ShaderNodeNormalMap")
        nm.inputs["Strength"].default_value = normal
        L.new(image(maps["nor"], False), nm.inputs["Color"])
        L.new(nm.outputs["Normal"], b.inputs["Normal"])
    return m


def glass(name, tint=(0.94, 0.97, 0.97)):
    """Thin architectural glass: transparent with a Fresnel reflection on the outer face, no refraction."""
    m = node_material(name)
    N, L = m.node_tree.nodes, m.node_tree.links
    N.remove(N["Principled BSDF"])
    tr = N.new("ShaderNodeBsdfTransparent")
    tr.inputs["Color"].default_value = (*tint, 1)
    gl = N.new("ShaderNodeBsdfGlossy")
    gl.inputs["Roughness"].default_value = 0.0
    fr = N.new("ShaderNodeFresnel")
    fr.inputs["IOR"].default_value = 1.5
    geo = N.new("ShaderNodeNewGeometry")
    front = N.new("ShaderNodeMath")
    front.operation = "SUBTRACT"
    front.inputs[0].default_value = 1.0
    L.new(geo.outputs["Backfacing"], front.inputs[1])
    k = N.new("ShaderNodeMath")
    k.operation = "MULTIPLY"
    L.new(fr.outputs[0], k.inputs[0])
    L.new(front.outputs[0], k.inputs[1])
    mix = N.new("ShaderNodeMixShader")
    L.new(k.outputs[0], mix.inputs[0])
    L.new(tr.outputs[0], mix.inputs[1])
    L.new(gl.outputs[0], mix.inputs[2])
    L.new(mix.outputs[0], N["Material Output"].inputs["Surface"])
    return m


LIGHTS_ON = 1.0 if LOOK == "dusk" else 0.5  # day: the room lights at half
M = {
    "wall": principled("wall", (0.78, 0.77, 0.75), 0.85),
    "wall_ext": principled("wall_exterior", (0.80, 0.78, 0.74), 0.9),
    "cap": principled("wall_cap", (0.08, 0.08, 0.085), 0.7),
    "concrete": textured("concrete", "concrete_floor_02", 2.0, value=0.9, rough=(1.0, 0.05)),
    "column": principled("column", (0.62, 0.62, 0.60), 0.8),
    "wood": textured("wood_floor", "herringbone_parquet", 2.6, value=1.1, sat=0.8, rough=(0.85, 0.05)),
    "marble": textured("marble", "marble_01", 1.6, value=1.2, sat=0.25, rough=(0.5, 0.02), normal=0.3),
    "tile": textured("bath_tile", "long_white_tiles", 1.2, rough=(0.6, 0.05)),
    "deck": textured("deck", "wood_floor_deck", 1.8, rot=math.pi / 2, value=0.95, sat=0.6, rough=(1.0, 0.05)),
    "stone": textured("stone", "concrete_floor_02", 1.6, value=1.25, rough=(0.9, 0.0)),
    "terrace": principled("terrace_paver", (0.40, 0.385, 0.36), 0.75),
    "roof": principled("roof_screed", (0.46, 0.46, 0.44), 0.95),
    "oak": textured("oak", "oak_veneer_01", 1.8, value=1.05, sat=0.85, rough=(0.8, 0.1)),
    "linen": textured("linen", "rough_linen", 0.3, value=1.15, sat=0.5, rough=(1.0, 0.1), normal=0.5),
    "boucle": principled("boucle", (0.62, 0.58, 0.52), 0.95),
    "sofa": principled("sofa_fabric", (0.36, 0.38, 0.36), 0.95),
    "cushion": principled("cushion", (0.72, 0.45, 0.28), 0.95),
    "rug": principled("rug", (0.62, 0.58, 0.52), 1.0),
    "white": principled("white_matte", (0.84, 0.84, 0.82), 0.5),
    "cabinet": principled("cabinet", (0.20, 0.23, 0.22), 0.55),
    "black": principled("black_metal", (0.03, 0.03, 0.032), 0.4, 0.8),
    "steel": principled("steel", (0.78, 0.78, 0.78), 0.25, 1.0),
    "ceramic": principled("ceramic", (0.9, 0.9, 0.89), 0.08),
    "screen": principled("tv_glass", (0.006, 0.006, 0.007), 0.12),
    "frame": principled("window_frame", (0.09, 0.09, 0.10), 0.45, 0.5),
    "door": textured("door_leaf", "oak_veneer_01", 1.8, value=0.8, sat=0.9, rough=(0.8, 0.1)),
    "glass": glass("glass"),
    "planter": principled("planter", (0.30, 0.30, 0.29), 0.85),
    "soil": principled("soil", (0.05, 0.04, 0.03), 1.0),
    "tower": principled("tower_facade", (0.70, 0.68, 0.64), 0.9),
    "ground": principled("ground", (0.20, 0.22, 0.18), 1.0),
    "downlight": principled("downlight", (1, 0.95, 0.88), 0.3, emission=(1.0, 0.82, 0.62), strength=20.0 * LIGHTS_ON),
}


# ---------------------------------------------------------------- geometry helpers (plan metres in)
def box(name, x0, x1, y0, y1, z0, z1, mat, bevel=0.0, cap=None, coll=None):
    a, b = P(min(x0, x1), max(y0, y1)), P(max(x0, x1), min(y0, y1))
    size = Vector((b.x - a.x, b.y - a.y, abs(z1 - z0)))
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    for v in bm.verts:
        v.co = Vector((v.co.x * size.x, v.co.y * size.y, v.co.z * size.z))
    if bevel > 0:
        bmesh.ops.bevel(bm, geom=bm.edges[:], offset=min(bevel, 0.45 * min(size)), segments=2, affect="EDGES", profile=0.5)
    if cap is not None:
        bm.normal_update()
        for f in bm.faces:
            if f.normal.z > 0.9:
                f.material_index = 1
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    me.materials.append(mat)
    if cap is not None:
        me.materials.append(cap)
    o = bpy.data.objects.new(name, me)
    o.location = ((a.x + b.x) / 2, (a.y + b.y) / 2, (z0 + z1) / 2)
    return link(o, coll)


def cylinder(name, x, y, r, z0, z1, mat, verts=32, coll=None):
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=True, segments=verts, radius1=r, radius2=r, depth=z1 - z0)
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    me.materials.append(mat)
    for p in me.polygons:
        p.use_smooth = len(p.vertices) == 4
    o = bpy.data.objects.new(name, me)
    p = P(x, y)
    o.location = (p.x, p.y, (z0 + z1) / 2)
    return link(o, coll)


def prism(name, poly, z0, z1, mat):
    """A plan polygon extruded between two heights."""
    bm = bmesh.new()
    face = bm.faces.new([bm.verts.new((*P(x, y), z0)) for x, y in poly])
    top = bmesh.ops.extrude_face_region(bm, geom=[face])
    bmesh.ops.translate(bm, verts=[g for g in top["geom"] if isinstance(g, bmesh.types.BMVert)], vec=(0, 0, z1 - z0))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    me.materials.append(mat)
    return link(bpy.data.objects.new(name, me))


def inside(poly, x, y):
    hit = False
    for (x0, y0), (x1, y1) in zip(poly, poly[1:] + poly[:1]):
        if (y0 > y) != (y1 > y) and x < x0 + (y - y0) * (x1 - x0) / (y1 - y0):
            hit = not hit
    return hit


def grid(name, room, sx, sy, z0, z1, mat, joint=0.003):
    """Lay a room's floor as separate tiles or planks of sx by sy, cut at the room's edges."""
    poly = room.get("poly")
    xs = [p[0] for p in poly] if poly else [room["x0"], room["x1"]]
    ys = [p[1] for p in poly] if poly else [room["y0"], room["y1"]]
    n = 0
    y = min(ys)
    while y < max(ys) - 0.01:
        x = min(xs)
        while x < max(xs) - 0.01:
            xe, ye = min(x + sx, max(xs)), min(y + sy, max(ys))
            if not poly or inside(poly, (x + xe) / 2, (y + ye) / 2):
                box(f"{name}_{n:03d}", x + joint, xe - joint, y + joint, ye - joint, z0, z1, mat)
                n += 1
            x += sx
        y += sy


def lies_along_x(o):
    return o["x1"] - o["x0"] > o["y1"] - o["y0"]


# ---------------------------------------------------------------- structure
XS = [v for w in WALLS["walls"] for v in (w[0], w[2])]
YS = [v for w in WALLS["walls"] for v in (w[1], w[3])]
FX0, FX1, FY0, FY1 = min(XS), max(XS), min(YS), max(YS)

STAGE[0] = "slab"
EDGE = 0.24  # the slab runs under the walls around each room
OUTLINES = {  # the two roof areas, drawn to the outside of their parapets
    "terrace": [[6.87, 14.57], [13.75, 14.57], [13.75, 23.52], [9.78, 23.52], [9.78, 22.74], [6.87, 22.74]],
    "west_block": [[0.16, 9.86], [7.03, 9.86], [7.03, 22.74], [3.15, 22.74], [3.15, 21.21], [0.16, 21.21]],
}
for r in PLAN["rooms"]:
    if r["name"] in OUTLINES:
        prism(f"slab_{r['name']}", OUTLINES[r["name"]], -0.25, 0.0, M["concrete"])
    elif r.get("open"):  # balconies cantilever: a thinner slab with no wall around it
        box(f"slab_{r['name']}", r["x0"], r["x1"], r["y0"], r["y1"], -0.18, 0.0, M["concrete"])
    else:
        box(f"slab_{r['name']}", r["x0"] - EDGE, r["x1"] + EDGE, r["y0"] - EDGE, r["y1"] + EDGE, -0.25, 0.0, M["concrete"])

STAGE[0] = "columns"
for n, c in enumerate(WALLS["columns"]):
    low = c[1] > 14.9 or (c[0] < 6.9 and c[1] > 10.2)  # out on the terrace and the west roof
    box(f"column_{n:02d}", c[0], c[2], c[1], c[3], 0.0, PARAPET if low else H, M["column"], cap=M["cap"])

STAGE[0] = "walls"
TOILET_T = (7.0, 15.95, 8.4, 19.05)  # the terrace toilet block: full-height walls inside the parapets


def wall_height(w):
    cx, cy = (w[0] + w[2]) / 2, (w[1] + w[3]) / 2
    if TOILET_T[0] < cx < TOILET_T[2] and TOILET_T[1] < cy < TOILET_T[3]:
        return 2.6
    if cy > 14.8 or (cx < 6.98 and cy > 10.1):
        return PARAPET
    return H


for n, w in enumerate(WALLS["walls"]):
    box(f"wall_{n:03d}", w[0], w[2], w[1], w[3], 0.0, wall_height(w), M["wall"], cap=M["cap"])
box("wall_terrace_toilet_west", 6.87, 7.03, 16.0, 19.0, PARAPET, 2.6, M["wall"], cap=M["cap"])
box("roof_terrace_toilet", 6.87, 8.40, 15.95, 19.0, 2.6, 2.72, M["concrete"])
for o in PLAN["openings"]:  # the wall above each opening, and below each window
    kind = o["kind"]
    if kind in ("vent", "lift_door"):
        continue
    top = 2.6 if o["name"] == "terrace_toilet" else H
    head = GLAZING_HEAD if kind in ("glazing", "window") else DOOR_HEAD
    box(f"lintel_{o['name']}", o["x0"], o["x1"], o["y0"], o["y1"], head, top, M["wall"], cap=M["cap"])
    if o.get("sill", 0) > 0:
        box(f"sill_wall_{o['name']}", o["x0"], o["x1"], o["y0"], o["y1"], 0.0, o["sill"], M["wall"])

# ---------------------------------------------------------------- floors
STAGE[0] = "floors"
LAYING = {"wood": (0.18, 1.2), "marble": (0.8, 0.8), "tile": (0.3, 0.3), "deck": (0.14, 2.4), "stone": (0.6, 0.6),
          "terrace": (0.6, 0.6), "roof": (1.5, 1.5)}
for r in PLAN["rooms"]:
    sx, sy = LAYING[r["floor"]]
    if r["floor"] == "deck" and "poly" not in r and r["x1"] - r["x0"] > r["y1"] - r["y0"]:
        sx, sy = sy, sx  # boards run the long way
    grid(f"floor_{r['name']}", r, sx, sy, 0.0, FLOOR_TOP, M[r["floor"]], joint=0.0015 if r["floor"] in ("wood", "marble") else 0.003)

# ---------------------------------------------------------------- stairs
STAGE[0] = "stairs"
S = PLAN["stairs"]
STEPS, RISE = 9, H / 2 / 10
run_x0, run_x1 = S["x0"] + 1.05, S["x1"]
tread = (run_x1 - run_x0) / STEPS
for n in range(STEPS):  # south flight, rising to the west
    box(f"step_s_{n}", run_x1 - (n + 1) * tread, run_x1 - n * tread, S["y1"] - S["flight_width"], S["y1"], 0.0, (n + 1) * RISE, M["stone"])
box("stair_landing", S["x0"], run_x0, S["y0"], S["y1"], H / 2 - 0.15, H / 2, M["stone"])
for n in range(STEPS):  # north flight, rising back to the east
    z = H / 2 + (n + 1) * RISE
    box(f"step_n_{n}", run_x0 + n * tread, run_x0 + (n + 1) * tread, S["y0"], S["y0"] + S["flight_width"], z - 0.15, z, M["stone"])

# ---------------------------------------------------------------- doors and windows
STAGE[0] = "frames"
FRAME = 0.05


def door(o, leaf_mat, angle=75.0, glazed=False):
    along_x = lies_along_x(o)
    lo, hi = (o["x0"], o["x1"]) if along_x else (o["y0"], o["y1"])
    mid = (o["y0"] + o["y1"]) / 2 if along_x else (o["x0"] + o["x1"]) / 2
    t = 0.07

    def piece(name, a, b, z0, z1, mat=M["frame"]):
        if along_x:
            return box(name, a, b, mid - t, mid + t, z0, z1, mat)
        return box(name, mid - t, mid + t, a, b, z0, z1, mat)

    piece(f"jamb_a_{o['name']}", lo, lo + FRAME, 0.0, DOOR_HEAD)
    piece(f"jamb_b_{o['name']}", hi - FRAME, hi, 0.0, DOOR_HEAD)
    piece(f"head_{o['name']}", lo, hi, DOOR_HEAD - FRAME, DOOR_HEAD)
    width = hi - lo - 2 * FRAME
    hinge_end = lo + FRAME if o["hinge"].endswith("0") else hi - FRAME
    hinge = P(hinge_end, mid) if along_x else P(mid, hinge_end)
    closed = (1 if o["hinge"].endswith("0") else -1)
    closed_dir = Vector((closed, 0)) if along_x else Vector((0, -closed))
    swing = {"+x": Vector((1, 0)), "-x": Vector((-1, 0)), "+y": Vector((0, -1)), "-y": Vector((0, 1))}[o["swing"]]
    a = math.radians(angle)
    d = closed_dir * math.cos(a) + swing * math.sin(a)
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    for v in bm.verts:
        v.co = Vector(((v.co.x + 0.5) * width, v.co.y * 0.04, (v.co.z + 0.5) * (DOOR_HEAD - FRAME - 0.01)))
    me = bpy.data.meshes.new(f"leaf_{o['name']}")
    bm.to_mesh(me)
    bm.free()
    me.materials.append(leaf_mat)
    leaf = link(bpy.data.objects.new(me.name, me))
    leaf.location = (hinge.x, hinge.y, 0.005)
    leaf.rotation_euler = (0, 0, math.atan2(d.y, d.x))
    if glazed:  # a framed glass leaf reads as a pane: thin and clear
        leaf.scale = (1, 0.3, 1)


def window(o):
    along_x = lies_along_x(o)
    lo, hi = (o["x0"], o["x1"]) if along_x else (o["y0"], o["y1"])
    mid = (o["y0"] + o["y1"]) / 2 if along_x else (o["x0"] + o["x1"]) / 2
    z0 = o.get("sill", 0.0)
    z1 = GLAZING_HEAD if o["kind"] != "vent" else z0 + 0.45
    t = 0.035

    def piece(name, a, b, za, zb, mat=M["frame"], thick=t):
        if along_x:
            return box(name, a, b, mid - thick, mid + thick, za, zb, mat)
        return box(name, mid - thick, mid + thick, a, b, za, zb, mat)

    n = o["name"]
    piece(f"frame_l_{n}", lo, lo + FRAME, z0, z1)
    piece(f"frame_r_{n}", hi - FRAME, hi, z0, z1)
    piece(f"frame_t_{n}", lo, hi, z1 - FRAME, z1)
    piece(f"frame_b_{n}", lo, hi, z0, z0 + FRAME)
    panes = max(1, round((hi - lo) / 0.9))
    step = (hi - lo - 2 * FRAME) / panes
    for k in range(1, panes):
        piece(f"mullion_{n}_{k}", lo + FRAME + k * step - 0.02, lo + FRAME + k * step + 0.02, z0 + FRAME, z1 - FRAME)
    STAGE[0] = "glass"
    for k in range(panes):
        piece(f"glass_{n}_{k}", lo + FRAME + k * step, lo + FRAME + (k + 1) * step, z0 + FRAME, z1 - FRAME, M["glass"], thick=0.004)
    STAGE[0] = "frames"


for o in PLAN["openings"]:
    kind = o["kind"]
    if kind in ("door", "entrance"):
        door(o, M["door"], angle=20.0 if kind == "entrance" else DOOR_OPEN)
    elif kind == "glass_door":
        door(o, M["glass"], angle=85.0, glazed=True)
    elif kind in ("window", "glazing", "vent"):
        window(o)
    elif kind == "lift_door":
        box("lift_door_l", o["x0"], (o["x0"] + o["x1"]) / 2 - 0.004, o["y1"], o["y1"] + 0.03, 0.0, DOOR_HEAD, M["steel"])
        box("lift_door_r", (o["x0"] + o["x1"]) / 2 + 0.004, o["x1"], o["y1"], o["y1"] + 0.03, 0.0, DOOR_HEAD, M["steel"])
        box("lift_door_frame", o["x0"] - 0.08, o["x1"] + 0.08, o["y1"], o["y1"] + 0.02, DOOR_HEAD, DOOR_HEAD + 0.1, M["steel"])


# ---------------------------------------------------------------- rails
def rail(r):
    pts = r["path"]
    for k, ((x0, y0), (x1, y1)) in enumerate(zip(pts, pts[1:])):
        t = 0.02
        if abs(x1 - x0) > abs(y1 - y0):
            box(f"rail_top_{r['name']}_{k}", x0, x1, y0 - t, y0 + t, 1.03, 1.08, M["black"])
            box(f"rail_glass_{r['name']}_{k}", x0, x1, y0 - 0.006, y0 + 0.006, 0.08, 1.03, M["glass"])
        else:
            box(f"rail_top_{r['name']}_{k}", x0 - t, x0 + t, y0, y1, 1.03, 1.08, M["black"])
            box(f"rail_glass_{r['name']}_{k}", x0 - 0.006, x0 + 0.006, y0, y1, 0.08, 1.03, M["glass"])
    for k, (x, y) in enumerate(pts):
        box(f"rail_post_{r['name']}_{k}", x - 0.025, x + 0.025, y - 0.025, y + 0.025, 0.0, 1.08, M["black"])


STAGE[0] = "rails"
for r in PLAN["rails"]:
    rail(r)

# ---------------------------------------------------------------- furniture
STAGE[0] = "furniture"
FT = FLOOR_TOP
FACE = {"+x": (1, 0), "-x": (-1, 0), "+y": (0, 1), "-y": (0, -1)}  # plan directions


def bed(f):
    x0, x1, y0, y1 = f["x0"], f["x1"], f["y0"], f["y1"]
    n = f["room"]
    hx, hy = FACE[f["head"]]
    box(f"bed_base_{n}", x0, x1, y0, y1, FT + 0.08, FT + 0.30, M["oak"], bevel=0.01)
    box(f"mattress_{n}", x0 + 0.03, x1 - 0.03, y0 + 0.03, y1 - 0.03, FT + 0.30, FT + 0.52, M["white"], bevel=0.04)
    # the duvet covers the foot two thirds; the headboard and pillows sit at the head end
    if hx:
        length = x1 - x0
        head_x = x0 if hx < 0 else x1
        box(f"headboard_{n}", head_x - 0.03 * hx - 0.03, head_x - 0.03 * hx + 0.03, y0 - 0.05, y1 + 0.05, FT, FT + 1.05, M["boucle"], bevel=0.02)
        foot0, foot1 = (x0 + 0.33 * length, x1 + 0.02) if hx < 0 else (x0 - 0.02, x1 - 0.33 * length)
        box(f"duvet_{n}", foot0, foot1, y0 - 0.02, y1 + 0.02, FT + 0.50, FT + 0.58, M["linen"], bevel=0.03)
        px = x0 + 0.1 if hx < 0 else x1 - 0.5
        for k, yy in enumerate((y0 + 0.08, (y0 + y1) / 2 + 0.03)):
            box(f"pillow_{n}_{k}", px, px + 0.4, yy, yy + (y1 - y0) / 2 - 0.11, FT + 0.52, FT + 0.66, M["white"], bevel=0.06)
        for k, yy in enumerate((y0 - 0.5, y1 + 0.05)):
            nightstand(f"{n}_{k}", head_x + (0.03 if hx < 0 else -0.48), yy)
    else:
        length = y1 - y0
        head_y = y0 if hy < 0 else y1
        box(f"headboard_{n}", x0 - 0.05, x1 + 0.05, head_y - 0.03 * hy - 0.03, head_y - 0.03 * hy + 0.03, FT, FT + 1.05, M["boucle"], bevel=0.02)
        foot0, foot1 = (y0 + 0.33 * length, y1 + 0.02) if hy < 0 else (y0 - 0.02, y1 - 0.33 * length)
        box(f"duvet_{n}", x0 - 0.02, x1 + 0.02, foot0, foot1, FT + 0.50, FT + 0.58, M["linen"], bevel=0.03)
        py = y0 + 0.1 if hy < 0 else y1 - 0.5
        for k, xx in enumerate((x0 + 0.08, (x0 + x1) / 2 + 0.03)):
            box(f"pillow_{n}_{k}", xx, xx + (x1 - x0) / 2 - 0.11, py, py + 0.4, FT + 0.52, FT + 0.66, M["white"], bevel=0.06)
        for k, xx in enumerate((x0 - 0.5, x1 + 0.05)):
            nightstand(f"{n}_{k}", xx, head_y + (0.03 if hy < 0 else -0.48))


def nightstand(name, x, y):
    box(f"nightstand_{name}", x, x + 0.45, y, y + 0.45, FT, FT + 0.45, M["oak"], bevel=0.008)
    cylinder(f"lamp_base_{name}", x + 0.22, y + 0.22, 0.05, FT + 0.45, FT + 0.62, M["black"])
    cylinder(f"lamp_shade_{name}", x + 0.22, y + 0.22, 0.11, FT + 0.62, FT + 0.82, M["downlight"])


def wardrobe(f):
    x0, x1, y0, y1 = f["x0"], f["x1"], f["y0"], f["y1"]
    along_x = x1 - x0 > y1 - y0
    doors = max(2, round(((x1 - x0) if along_x else (y1 - y0)) / 0.55))
    box(f"wardrobe_{f['room']}", x0, x1, y0, y1, FT, FT + 2.4, M["cabinet"])
    for k in range(doors):  # door fronts stand 2 cm proud on the room side, with a shadow gap between
        if along_x:
            w = (x1 - x0) / doors
            front = y0 - 0.02 if f["room"] == "wic" else y1 + 0.0
            box(f"wardrobe_door_{f['room']}_{k}", x0 + k * w + 0.004, x0 + (k + 1) * w - 0.004, front, front + 0.02, FT + 0.06, FT + 2.39, M["oak"])
        else:
            w = (y1 - y0) / doors
            box(f"wardrobe_door_{f['room']}_{k}", x0 - 0.02, x0, y0 + k * w + 0.004, y0 + (k + 1) * w - 0.004, FT + 0.06, FT + 2.39, M["oak"])


def sofa(f, n):
    x0, x1, y0, y1 = f["x0"], f["x1"], f["y0"], f["y1"]
    fx, fy = FACE[f["face"]]
    box(f"sofa_base_{n}", x0, x1, y0, y1, FT + 0.05, FT + 0.26, M["sofa"], bevel=0.03)
    arm = 0.16
    if fy:  # runs east-west
        back0, back1 = (y0, y0 + 0.2) if fy > 0 else (y1 - 0.2, y1)
        box(f"sofa_back_{n}", x0, x1, back0, back1, FT + 0.26, FT + 0.78, M["sofa"], bevel=0.05)
        box(f"sofa_arm_a_{n}", x0, x0 + arm, y0, y1, FT + 0.26, FT + 0.60, M["sofa"], bevel=0.05)
        box(f"sofa_arm_b_{n}", x1 - arm, x1, y0, y1, FT + 0.26, FT + 0.60, M["sofa"], bevel=0.05)
        seat0, seat1 = (y0 + 0.2, y1) if fy > 0 else (y0, y1 - 0.2)
        w = (x1 - x0 - 2 * arm) / 3
        for k in range(3):
            box(f"sofa_seat_{n}_{k}", x0 + arm + k * w + 0.005, x0 + arm + (k + 1) * w - 0.005, seat0, seat1, FT + 0.26, FT + 0.44, M["sofa"], bevel=0.05)
        cy = back1 + 0.02 if fy > 0 else back0 - 0.14
        box(f"sofa_cushion_{n}", x0 + arm + 0.05, x0 + arm + 0.45, cy, cy + 0.12, FT + 0.44, FT + 0.80, M["cushion"], bevel=0.05)
    else:  # runs north-south
        back0, back1 = (x0, x0 + 0.2) if fx > 0 else (x1 - 0.2, x1)
        box(f"sofa_back_{n}", back0, back1, y0, y1, FT + 0.26, FT + 0.78, M["sofa"], bevel=0.05)
        box(f"sofa_arm_a_{n}", x0, x1, y0, y0 + arm, FT + 0.26, FT + 0.60, M["sofa"], bevel=0.05)
        box(f"sofa_arm_b_{n}", x0, x1, y1 - arm, y1, FT + 0.26, FT + 0.60, M["sofa"], bevel=0.05)
        seat0, seat1 = (x0 + 0.2, x1) if fx > 0 else (x0, x1 - 0.2)
        w = (y1 - y0 - 2 * arm) / 3
        for k in range(3):
            box(f"sofa_seat_{n}_{k}", seat0, seat1, y0 + arm + k * w + 0.005, y0 + arm + (k + 1) * w - 0.005, FT + 0.26, FT + 0.44, M["sofa"], bevel=0.05)
        cx = back1 + 0.02 if fx > 0 else back0 - 0.14
        box(f"sofa_cushion_{n}", cx, cx + 0.12, y0 + arm + 0.05, y0 + arm + 0.45, FT + 0.44, FT + 0.80, M["cushion"], bevel=0.05)


def chair(f, n):
    x, y = f["at"]
    fx, fy = FACE[f["face"]]
    box(f"chair_seat_{n}", x - 0.22, x + 0.22, y - 0.22, y + 0.22, FT + 0.42, FT + 0.48, M["boucle"], bevel=0.02)
    bx, by = x - fx * 0.21, y - fy * 0.21
    box(f"chair_back_{n}", bx - (0.22 if fy else 0.02), bx + (0.22 if fy else 0.02), by - (0.22 if fx else 0.02), by + (0.22 if fx else 0.02),
        FT + 0.48, FT + 0.88, M["boucle"], bevel=0.015)
    for k, (dx, dy) in enumerate(((-0.19, -0.19), (0.19, -0.19), (-0.19, 0.19), (0.19, 0.19))):
        box(f"chair_leg_{n}_{k}", x + dx - 0.015, x + dx + 0.015, y + dy - 0.015, y + dy + 0.015, FT, FT + 0.42, M["black"])


def table(name, x0, x1, y0, y1, height, top_mat, thick=0.04, inset=0.08):
    box(f"{name}_top", x0, x1, y0, y1, FT + height - thick, FT + height, top_mat, bevel=0.006)
    for k, (x, y) in enumerate(((x0 + inset, y0 + inset), (x1 - inset, y0 + inset), (x0 + inset, y1 - inset), (x1 - inset, y1 - inset))):
        box(f"{name}_leg_{k}", x - 0.025, x + 0.025, y - 0.025, y + 0.025, FT, FT + height - thick, M["black"])


def fixtures(room, wc, basin, shower):
    """Toilet fixtures are not drawn on the plan: a WC, a basin and a shower screen placed where they fit."""
    n = room
    x, y = wc
    box(f"wc_pan_{n}", x - 0.18, x + 0.18, y - 0.26, y + 0.26, FT + 0.05, FT + 0.40, M["ceramic"], bevel=0.05)
    box(f"wc_seat_{n}", x - 0.19, x + 0.19, y - 0.27, y + 0.27, FT + 0.40, FT + 0.43, M["white"], bevel=0.01)
    x, y = basin
    box(f"vanity_{n}", x - 0.3, x + 0.3, y - 0.22, y + 0.22, FT + 0.35, FT + 0.80, M["oak"], bevel=0.005)
    box(f"basin_{n}", x - 0.24, x + 0.24, y - 0.17, y + 0.17, FT + 0.80, FT + 0.92, M["ceramic"], bevel=0.03)
    if shower:
        box(f"shower_glass_{n}", shower[0], shower[1], shower[2], shower[3], FT, FT + 2.0, M["glass"])


for n, f in enumerate(PLAN["furniture"]):
    t = f["type"]
    if t == "bed":
        bed(f)
    elif t == "rug":
        box(f"rug_{f['room']}", f["x0"], f["x1"], f["y0"], f["y1"], FT, FT + 0.012, M["rug"])
    elif t == "wardrobe":
        wardrobe(f)
    elif t == "sofa":
        sofa(f, n)
    elif t == "chair":
        chair(f, n)
    elif t == "dining_table":
        table("dining_table", f["x0"], f["x1"], f["y0"], f["y1"], 0.75, M["oak"])
    elif t == "coffee_table":
        box("living_rug", f["x0"] - 0.9, f["x1"] + 0.5, f["y0"] - 0.5, f["y1"] + 0.5, FT, FT + 0.012, M["rug"])
        table("coffee_table", f["x0"] + 0.1, f["x1"] - 0.1, f["y0"] + 0.25, f["y1"] - 0.25, 0.38, M["marble"], inset=0.06)
    elif t == "tv_unit":
        box("tv_unit", f["x0"], f["x1"], f["y0"], f["y1"], FT + 0.12, FT + 0.5, M["oak"], bevel=0.005)
        box("tv_panel", f["x0"], f["x0"] + 0.03, f["y0"], f["y1"], FT + 0.5, FT + 2.3, M["cabinet"])
        box("tv", f["x0"] + 0.03, f["x0"] + 0.07, f["tv"][0] - 0.3, f["tv"][1] + 0.3, FT + 0.95, FT + 1.80, M["screen"])

K = PLAN["kitchen"]
for key in ("counter_north", "counter_east", "island"):
    c = K[key]
    box(f"kitchen_{key}_base", c["x0"] + 0.02, c["x1"] - 0.02, c["y0"] + 0.02, c["y1"] - 0.02, FT + 0.1, FT + 0.86, M["cabinet"])
    box(f"kitchen_{key}_top", c["x0"], c["x1"], c["y0"], c["y1"], FT + 0.86, FT + 0.90, M["marble"], bevel=0.004)
c = K["counter_north"]
box("kitchen_uppers", c["x0"], c["x1"], c["y0"], c["y0"] + 0.35, FT + 1.5, FT + 2.3, M["oak"])
hob, sink = K["hob"], K["sink"]
box("hob", hob["x0"], hob["x1"], hob["y0"], hob["y1"], FT + 0.90, FT + 0.91, M["screen"])
for k, (dx, dy) in enumerate(((0.2, 0.14), (0.57, 0.14), (0.2, 0.38), (0.57, 0.38))):
    cylinder(f"hob_ring_{k}", hob["x0"] + dx, hob["y0"] + dy, 0.08, FT + 0.91, FT + 0.915, M["black"])
box("sink", sink["x0"], sink["x1"], sink["y0"], sink["y1"], FT + 0.895, FT + 0.905, M["steel"])
cylinder("tap", sink["x1"] - 0.02, (sink["y0"] + sink["y1"]) / 2, 0.012, FT + 0.90, FT + 1.2, M["steel"])
isl = K["island"]
for k in range(3):
    x = isl["x0"] + 0.5 + k * 0.82
    cylinder(f"stool_seat_{k}", x, isl["y1"] + 0.3, 0.17, FT + 0.62, FT + 0.67, M["oak"])
    cylinder(f"stool_leg_{k}", x, isl["y1"] + 0.3, 0.02, FT, FT + 0.62, M["black"])

fixtures("toilet_1", wc=(6.75, 1.0), basin=(6.0, 0.95), shower=(5.68, 7.05, 1.72, 1.73))
fixtures("toilet_2", wc=(5.92, 6.25), basin=(5.95, 5.1), shower=(6.4, 6.41, 5.7, 6.57))
fixtures("toilet_3", wc=(12.6, 4.68), basin=(11.3, 5.5), shower=(12.1, 12.11, 4.36, 5.75))
fixtures("terrace_toilet", wc=(7.6, 18.5), basin=(7.4, 17.3), shower=None)


# ---------------------------------------------------------------- terrace and plants
MODEL_CACHE = {}  # Poly Haven key -> (mesh, rest matrix, bounds): copies of one plant share its mesh


def load_model(key):
    """Import a Poly Haven glTF once and join it into a single mesh."""
    if key not in MODEL_CACHE:
        before = set(bpy.data.objects)
        bpy.ops.import_scene.gltf(filepath=ASSETS[key])
        new = [o for o in bpy.data.objects if o not in before]
        meshes = [o for o in new if o.type == "MESH"]
        helpers = [o.name for o in new if o.type != "MESH"]
        bpy.context.view_layer.update()
        for o in meshes:
            world = o.matrix_world.copy()
            o.parent = None
            o.matrix_world = world
        if len(meshes) > 1:
            with bpy.context.temp_override(active_object=meshes[0], selected_editable_objects=meshes, selected_objects=meshes):
                bpy.ops.object.join()
        o = meshes[0]
        for helper in helpers:
            bpy.data.objects.remove(bpy.data.objects[helper], do_unlink=True)
        bpy.context.view_layer.update()
        pts = [o.matrix_world @ Vector(c) for c in o.bound_box]
        lo = Vector((min(p.x for p in pts), min(p.y for p in pts), min(p.z for p in pts)))
        hi = Vector((max(p.x for p in pts), max(p.y for p in pts), max(p.z for p in pts)))
        MODEL_CACHE[key] = (o.data, o.matrix_world.copy(), lo, hi)
        bpy.data.objects.remove(o, do_unlink=True)
    return MODEL_CACHE[key]


def model(name, key, x, y, z=FT, yaw=0.0, height=None):
    """Stand a Poly Haven model on the floor at a plan point, optionally scaled to a height."""
    mesh, rest, lo, hi = load_model(key)
    o = link(bpy.data.objects.new(name, mesh))
    o.matrix_world = rest
    k = height / (hi.z - lo.z) if height else 1.0
    p = P(x, y)
    centre = (lo + hi) / 2
    o.scale = o.scale * k
    o.rotation_euler.z += math.radians(yaw)
    o.location = Vector((p.x, p.y, z)) + (o.location - Vector((centre.x, centre.y, lo.z))) * k
    return o


STAGE[0] = "terrace"
PG = PLAN["pergola"]
for k, x in enumerate((PG["x0"] + 0.06, PG["x1"] - 0.06)):
    box(f"pergola_post_{k}", x - 0.06, x + 0.06, PG["y1"] - 0.12, PG["y1"], FT, 2.55, M["black"])
box("pergola_beam", PG["x0"], PG["x1"], PG["y1"] - 0.12, PG["y1"], 2.55, 2.70, M["black"])
n_slats = int((PG["x1"] - PG["x0"]) / 0.3)
for k in range(n_slats + 1):
    x = PG["x0"] + k * (PG["x1"] - PG["x0"]) / n_slats
    box(f"pergola_slat_{k:02d}", x - 0.02, x + 0.02, PG["y0"], PG["y1"] + 0.15, 2.70, 2.82, M["oak"])
PLANTERS = [(13.05, 16.6, 13.45, 21.9), (10.3, 22.75, 13.0, 23.2), (7.15, 19.3, 7.55, 22.4)]
PLANTS = ["potted_plant_02", "potted_plant_01", "potted_plant_04"]
count = 0
for n, (x0, y0, x1, y1) in enumerate(PLANTERS):
    box(f"planter_{n}", x0, x1, y0, y1, FT, FT + 0.5, M["planter"], bevel=0.01)
    box(f"planter_soil_{n}", x0 + 0.04, x1 - 0.04, y0 + 0.04, y1 - 0.04, FT + 0.44, FT + 0.47, M["soil"])
    long_x = x1 - x0 > y1 - y0
    span = (x1 - x0) if long_x else (y1 - y0)
    for k in range(int(span / 0.75)):
        d = 0.4 + k * 0.75
        px, py = (x0 + d, (y0 + y1) / 2) if long_x else ((x0 + x1) / 2, y0 + d)
        model(f"plant_{n}_{k}", PLANTS[count % 3], px, py, z=FT + 0.2, yaw=count * 67, height=0.7 + 0.2 * (count % 3))
        count += 1
model("terrace_table_set", "outdoor_table_chair_set_01", 10.4, 19.6, yaw=20)
model("living_plant", "potted_plant_02", 12.55, 9.75, height=1.4)
model("sitout_plant", "potted_plant_01", 7.5, 0.95, height=0.9)
model("sitout_chair", "modern_arm_chair_01", 8.5, 1.9, yaw=200)
model("balcony_plant", "potted_plant_04", 13.75, 14.2, height=0.8)

# ---------------------------------------------------------------- ceiling and room lights (interior shots only)
STAGE[0] = "ceiling"
CEILED = [r for r in PLAN["rooms"] if not r.get("open")]
box("ceiling", FX0, FX1, FY0, 14.79, H, H + 0.15, M["wall"], coll=INTERIOR)


def downlight(name, x, y):
    cylinder(f"downlight_{name}", x, y, 0.05, H - 0.012, H - 0.002, M["downlight"], verts=16, coll=INTERIOR)
    li = bpy.data.lights.new(f"spot_{name}", "SPOT")
    li.energy = 190 * LIGHTS_ON
    li.color = (1.0, 0.84, 0.66)
    li.spot_size = math.radians(115)
    li.spot_blend = 0.6
    li.shadow_soft_size = 0.06
    lo = bpy.data.objects.new(li.name, li)
    p = P(x, y)
    lo.location = (p.x, p.y, H - 0.03)
    ROOT.objects.link(lo)  # the lamps stay on with the ceiling lifted off for the dollhouse


for r in CEILED:
    w, d = r["x1"] - r["x0"], r["y1"] - r["y0"]
    if w * d < 2.0:
        continue
    nx, ny = max(1, round(w / 2.2)), max(1, round(d / 2.2))
    for a in range(nx):
        for b in range(ny):
            downlight(f"{r['name']}_{a}{b}", r["x0"] + (a + 0.5) * w / nx, r["y0"] + (b + 0.5) * d / ny)
for k, x in enumerate((3.9, 5.6)):  # the stair lobby's own grid lands in the lift: light the way to the main door
    downlight(f"main_door_{k}", x, 9.2)

# ---------------------------------------------------------------- the tower below, the ground, the sky
STAGE[0] = "site"
box("tower", FX0 + 0.05, FX1 - 0.05, FY0 + 0.05, 14.75, -32.0, -0.25, M["tower"])
for key, outline in OUTLINES.items():
    prism(f"tower_{key}", outline, -32.0, -0.25, M["tower"])
ground = box("ground", -400, 400, -400, 400, -32.3, -32.0, M["ground"])

world = bpy.data.worlds.new("sky")
scene.world = world
if world.node_tree is None or "Background" not in world.node_tree.nodes:  # Blender before 5.0
    world.use_nodes = True
WN, WL = world.node_tree.nodes, world.node_tree.links
bg = WN["Background"]
if LOOK == "day":  # a bright day after rain: a pale sky with clouds and a low sun from the south-east
    env = WN.new("ShaderNodeTexEnvironment")
    env.image = bpy.data.images.load(ASSETS["kloofendal_48d_partly_cloudy_puresky"], check_existing=True)
    WL.new(env.outputs["Color"], bg.inputs["Color"])
    bg.inputs["Strength"].default_value = 0.45
    sun = bpy.data.lights.new("sun", "SUN")
    sun.energy = 2.6
    sun.color = (1.0, 0.93, 0.82)
    sun.angle = math.radians(2.0)
    so = bpy.data.objects.new("sun", sun)
    ROOT.objects.link(so)
    to_sun = Vector((1.0, -1.0, 0.75)).normalized()  # south-east, about 28 degrees up
    so.rotation_euler = to_sun.to_track_quat("Z", "Y").to_euler()
else:  # blue hour: a deep blue sky, the rooms and the terrace lit from inside
    env = WN.new("ShaderNodeTexEnvironment")
    env.image = bpy.data.images.load(ASSETS["kloofendal_43d_clear_puresky"], check_existing=True)
    tint = WN.new("ShaderNodeMixRGB")
    tint.blend_type = "MULTIPLY"
    tint.inputs["Fac"].default_value = 1.0
    tint.inputs["Color2"].default_value = (0.22, 0.38, 1.0, 1)
    WL.new(env.outputs["Color"], tint.inputs["Color1"])
    WL.new(tint.outputs["Color"], bg.inputs["Color"])
    bg.inputs["Strength"].default_value = 0.10
    for k, (x, y) in enumerate(((9.1, 15.4), (11.6, 15.4), (12.6, 19.0), (8.6, 21.5), (11.6, 22.2))):  # terrace lamps
        lamp = bpy.data.lights.new(f"terrace_lamp_{k}", "POINT")
        lamp.energy = 60
        lamp.color = (1.0, 0.78, 0.55)
        lamp.shadow_soft_size = 0.08
        lo = bpy.data.objects.new(lamp.name, lamp)
        p = P(x, y)
        lo.location = (p.x, p.y, 2.4 if y < 16 else 0.75)
        ROOT.objects.link(lo)

# ---------------------------------------------------------------- cameras
CAMERAS = {  # eye (plan x, plan y, z), target, lens mm, interior (ceiling and room lights on)
    "dollhouse": ((22.5, 27.5, 21.0), (7.6, 10.2, 0.0), 35, False),
    "living": ((12.55, 9.75, 1.45), (8.6, 14.3, 1.05), 18, True),
    "terrace": ((12.9, 22.2, 1.6), (9.6, 13.2, 1.3), 22, True),
    "bedroom": ((13.3, 3.95, 1.5), (10.6, 1.2, 0.9), 18, True),
    "kitchen": ((9.5, 11.2, 1.5), (11.9, 6.4, 1.0), 18, True),
}


def look_from(name, eye, target, lens):
    cam = bpy.data.cameras.new(name)
    cam.lens = lens
    cam.clip_start, cam.clip_end = 0.05, 2000
    o = bpy.data.objects.new(name, cam)
    ROOT.objects.link(o)
    e, t = P(eye[0], eye[1]), P(target[0], target[1])
    o.location = (e.x, e.y, eye[2])
    o.rotation_euler = (Vector((t.x, t.y, target[2])) - o.location).to_track_quat("-Z", "Y").to_euler()
    return o


def set_interior(on):
    INTERIOR.hide_render = not on
    INTERIOR.hide_viewport = not on


print(f"built {len(PARTS)} parts in {time.time() - t0:.1f}s")
by_stage = {}
for _, s in PARTS:
    by_stage[s] = by_stage.get(s, 0) + 1
print("parts by stage:", by_stage)

if not FILM:
    for shot in SHOTS or ["dollhouse", "living"]:
        eye, target, lens, interior = CAMERAS[shot]
        scene.camera = look_from(shot, eye, target, lens)
        set_interior(interior)
        scene.render.filepath = os.path.join(OUT, f"render_{shot}_{LOOK}.png")
        t1 = time.time()
        bpy.ops.render.render(write_still=True)
        print(f"rendered {shot} ({LOOK}) in {time.time() - t1:.0f}s -> {scene.render.filepath}")
    if OPTS.get("blend"):
        bpy.ops.wm.save_as_mainfile(filepath=os.path.join(OUT, "penthouse.blend"))
