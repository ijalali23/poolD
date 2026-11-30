"""The film: the penthouse building itself on its own plan sheet.

It opens on the plan seen straight down through a 200 mm lens, so the first frame is the drawing. The camera spirals
down while the lens shortens (the plan keeps its size, the perspective opens) and the parts fly in by stage in white
clay, each stage flashing its own colour as it lands. Then a wave runs out from the living room: clay turns into the
real materials, the sky brightens and the lights come on. A slow hold, the roof lands, and the camera dives over the
terrace, in through the living room glass, turns round to the terrace and pulls back to the sofa.

Run:
  python film.py --res 640x360 --samples 12            # every frame; frames already on disk are skipped
  python film.py --stills 0,150,330,470 --res 960x540  # single moments for checks
  python film.py --step 6 --res 480x270 --samples 6    # a quick preview of the whole film
Frames land in out/film/, timeline.json (every landing, the wave, the lights, the dive) in out/.
"""
import json
import math
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
argv = sys.argv[1:]
FILM_OPTS = {}
i = 0
while i < len(argv):
    key = argv[i].lstrip("-")
    if i + 1 < len(argv) and not argv[i + 1].startswith("--"):
        FILM_OPTS[key] = argv[i + 1]
        i += 2
    else:
        FILM_OPTS[key] = True
        i += 1

# build.py reads its options from sys.argv: build the day scene, no stills
sys.argv = ["build.py", "--", "--film", "--look", "day", "--res", str(FILM_OPTS.get("res", "640x360")),
            "--samples", str(FILM_OPTS.get("samples", 12))]
G = {"__name__": "build", "__file__": os.path.join(HERE, "build.py")}
exec(compile(open(G["__file__"], encoding="utf-8").read(), G["__file__"], "exec"), G)

import bpy  # noqa: E402  (loaded by build.py above)
from mathutils import Vector  # noqa: E402

scene, P, PARTS, M, ROOT, INTERIOR, OUT, H = (G[k] for k in ("scene", "P", "PARTS", "M", "ROOT", "INTERIOR", "OUT", "H"))
FRAMES_DIR = os.path.join(OUT, "film")
os.makedirs(FRAMES_DIR, exist_ok=True)
FPS = 24
scene.render.fps = FPS

# ---------------------------------------------------------------- the clock (frames)
STAGES = [  # stage, first landing, last landing, flash colour
    ("slab", 30, 58, (0.55, 0.55, 0.60)),
    ("columns", 60, 78, (0.95, 0.35, 0.25)),
    ("walls", 80, 140, (0.95, 0.75, 0.25)),
    ("floors", 142, 212, (0.30, 0.65, 0.95)),
    ("stairs", 214, 222, (0.60, 0.45, 0.90)),
    ("frames", 224, 248, (0.15, 0.15, 0.18)),
    ("glass", 250, 260, (0.35, 0.85, 0.85)),
    ("rails", 262, 272, (0.35, 0.85, 0.60)),
    ("furniture", 274, 304, (0.95, 0.50, 0.70)),
    ("terrace", 306, 320, (0.40, 0.80, 0.35)),
]
FALL = 10  # frames a part takes to land
WAVE0, WAVE1 = 328, 372
ROOF0 = 420
DIVE0, GLASS, END = 408, 470, 524
FOCUS = (10.1, 11.9)  # the wave starts at the living room rug
for o in INTERIOR.objects:  # the downlight discs travel with the ceiling
    o["stage"] = "ceiling"

# the tower and the far ground give way to the plan sheet on a desk
for o, stage in PARTS:
    if stage == "site":
        o.hide_render = True
film_parts = [(o, s) for o, s in PARTS if s not in ("site", "ceiling")]
roof_parts = [(o, s) for o, s in PARTS if s == "ceiling"]

# ---------------------------------------------------------------- the plan sheet on the desk
import pymupdf  # noqa: E402

PT_PER_M, ORIGIN = G["WALLS"]["pt_per_m"], G["WALLS"]["origin_pt"]
page = pymupdf.open(os.path.join(HERE, "plan.pdf"))[0]
sheet_png = os.path.join(OUT, "plan_sheet.png")
if not os.path.exists(sheet_png):
    page.get_pixmap(matrix=pymupdf.Matrix(4, 4)).save(sheet_png)
# the sheet's corners in plan metres, so the drawing lies at its real size under the model
SX0, SY0 = -ORIGIN[0] / PT_PER_M, -ORIGIN[1] / PT_PER_M
SX1, SY1 = SX0 + page.rect.width / PT_PER_M, SY0 + page.rect.height / PT_PER_M
SHEET_C = ((SX0 + SX1) / 2, (SY0 + SY1) / 2)
SHEET_H = SY1 - SY0
PAPER_Z = -0.27


def plane(name, x0, y0, x1, y1, z, mat):
    me = bpy.data.meshes.new(name)
    a, b = P(x0, y1), P(x1, y0)
    me.from_pydata([(a.x, a.y, z), (b.x, a.y, z), (b.x, b.y, z), (a.x, b.y, z)], [], [(0, 1, 2, 3)])
    uv = me.uv_layers.new()
    for loop, co in zip(uv.data, ((0, 0), (1, 0), (1, 1), (0, 1))):
        loop.uv = co
    me.materials.append(mat)
    o = bpy.data.objects.new(name, me)
    ROOT.objects.link(o)
    return o


paper_mat = G["node_material"]("plan_sheet")
pn, pl = paper_mat.node_tree.nodes, paper_mat.node_tree.links
tex = pn.new("ShaderNodeTexImage")
tex.image = bpy.data.images.load(sheet_png)
pl.new(tex.outputs["Color"], pn["Principled BSDF"].inputs["Base Color"])
pn["Principled BSDF"].inputs["Roughness"].default_value = 0.9
plane("plan_sheet", SX0, SY0, SX1, SY1, PAPER_Z, paper_mat)
desk_mat = G["textured"]("desk", "oak_veneer_01", 45.0, value=0.55, sat=0.8, rough=(0.8, 0.15))
plane("desk", SHEET_C[0] - 300, SHEET_C[1] - 300, SHEET_C[0] + 300, SHEET_C[1] + 300, PAPER_Z - 0.02, desk_mat)

# ---------------------------------------------------------------- clay first, real materials on the wave
def wrap_in_clay(mat):
    """Mix a material with white clay by the object's 'reveal' property; the clay takes the object's colour."""
    nt = mat.node_tree
    out = next(n for n in nt.nodes if n.type == "OUTPUT_MATERIAL" and n.is_active_output)
    real = out.inputs["Surface"].links[0].from_socket
    clay = nt.nodes.new("ShaderNodeBsdfPrincipled")
    clay.inputs["Roughness"].default_value = 0.9
    info = nt.nodes.new("ShaderNodeObjectInfo")
    nt.links.new(info.outputs["Color"], clay.inputs["Base Color"])
    attr = nt.nodes.new("ShaderNodeAttribute")
    attr.attribute_type = "OBJECT"
    attr.attribute_name = "reveal"
    mix = nt.nodes.new("ShaderNodeMixShader")
    nt.links.new(attr.outputs["Fac"], mix.inputs[0])
    nt.links.new(clay.outputs[0], mix.inputs[1])
    nt.links.new(real, mix.inputs[2])
    nt.links.new(mix.outputs[0], out.inputs["Surface"])


wrapped = set()
for o, _ in film_parts + roof_parts:
    for slot in o.material_slots:
        if slot.material and slot.material.name not in wrapped:
            wrapped.add(slot.material.name)
            wrap_in_clay(slot.material)

WHITE = (0.86, 0.86, 0.84, 1.0)
timeline = {"fps": FPS, "frames": END + 1, "landings": []}


def key(o, path, frame, value, index=-1):
    if path.startswith("["):
        o[path[2:-2]] = value
    else:
        setattr(o, path, value)
    o.keyframe_insert(path, frame=frame, index=index)


def fly_in(o, stage, land, colour, reveal_at):
    rest = o.location.copy()
    start = land - FALL
    key(o, "hide_render", start - 1, True)
    key(o, "hide_render", start, False)
    o.location = rest + Vector((0, 0, 7.0))
    o.keyframe_insert("location", frame=start)
    o.location = rest
    o.keyframe_insert("location", frame=land)
    key(o, "color", land, (*colour, 1.0))
    key(o, "color", land + 14, WHITE)
    key(o, '["reveal"]', reveal_at, 0.0)
    key(o, '["reveal"]', reveal_at + 8, 1.0)
    timeline["landings"].append({"t": round(land / FPS, 3), "frame": land, "stage": stage, "name": o.name})


def plan_xy(o):
    return o.location.x + G["CX"], G["CY"] - o.location.y


far = max(math.dist(plan_xy(o), FOCUS) for o, _ in film_parts)
for stage, first, last, colour in STAGES:
    group = sorted((o for o, s in film_parts if s == stage), key=lambda o: (round(plan_xy(o)[1] / 1.5), plan_xy(o)[0]))
    for n, o in enumerate(group):
        land = round(first + (last - first) * n / max(1, len(group) - 1))
        reveal_at = round(WAVE0 + (WAVE1 - WAVE0 - 8) * math.dist(plan_xy(o), FOCUS) / far)
        fly_in(o, stage, land, colour, reveal_at)
for n, (o, _) in enumerate(roof_parts):  # the roof arrives already real, after the hold
    fly_in(o, "ceiling", ROOF0 + FALL + n % 6, (0.86, 0.86, 0.84), 0)
    o["reveal"] = 1.0
INTERIOR.hide_render = False
timeline["landings"].sort(key=lambda e: e["frame"])

# the sky and the sun come up with the wave, and the room lights switch on behind it
bg = scene.world.node_tree.nodes["Background"].inputs["Strength"]
sun = bpy.data.lights["sun"]
for frame, sky, sun_energy in ((WAVE0, 0.22, 1.3), (WAVE1, 0.45, 2.6)):
    bg.default_value = sky
    bg.keyframe_insert("default_value", frame=frame)
    sun.energy = sun_energy
    sun.keyframe_insert("energy", frame=frame)
for li in bpy.data.lights:
    if li.type == "SPOT":
        full = li.energy
        li.energy = 0.0
        li.keyframe_insert("energy", frame=WAVE1 - 6)
        li.energy = full
        li.keyframe_insert("energy", frame=WAVE1 + 6)
timeline.update({
    "stages": [{"stage": s, "t0": round(a / FPS, 3), "t1": round(b / FPS, 3)} for s, a, b, _ in STAGES],
    "wave": {"t0": round(WAVE0 / FPS, 3), "t1": round(WAVE1 / FPS, 3)},
    "lights_on": round(WAVE1 / FPS, 3),
    "roof": round((ROOF0 + FALL) / FPS, 3),
    "dive": round(DIVE0 / FPS, 3),
    "through_glass": round(GLASS / FPS, 3),
    "end": round(END / FPS, 3),
})

# ---------------------------------------------------------------- the camera
cam = bpy.data.cameras.new("film")
cam.clip_start, cam.clip_end = 0.05, 2000
cam_o = bpy.data.objects.new("film", cam)
ROOT.objects.link(cam_o)
scene.camera = cam_o
SENSOR_H = cam.sensor_width * 9 / 16
HOLD = 24  # frames on the drawing before the camera moves
SPIRAL1 = WAVE0 - 8
CENTRE = (7.2, 11.6)  # what the spiral circles: the middle of the flat


def smooth(t):
    t = min(1.0, max(0.0, t))
    return t * t * (3 - 2 * t)


def lerp(a, b, t):
    return tuple(x + (y - x) * t for x, y in zip(a, b))


def spiral(frame):
    """Top-down on the sheet at 200 mm, down a spiral to a 35 mm three-quarter view; the sheet keeps its size."""
    t = smooth((frame - HOLD) / (SPIRAL1 - HOLD))
    lens = 200 * (35 / 200) ** t
    dist = SHEET_H * lens / SENSOR_H * (1 - 0.42 * t * t)  # and, late in the move, it closes in on the building
    elev = math.radians(90 - 52 * t)
    azim = math.radians(-90 + 215 * t)  # starts due south of the sheet, so north stays up in frame one
    target = (*lerp(SHEET_C, CENTRE, t), 0.6 * t)
    eye = (target[0] + dist * math.cos(elev) * math.cos(azim), target[1] - dist * math.cos(elev) * math.sin(azim),
           target[2] + dist * math.sin(elev))
    return eye, target, lens


HOLD_EYE, HOLD_TARGET, HOLD_LENS = spiral(SPIRAL1)
DIVE = [  # frame, eye (plan x, y, z), target, lens
    (DIVE0, None, None, None),
    (DIVE0 + 26, (11.4, 26.0, 7.5), (8.9, 14.7, 1.4), 30),
    (GLASS - 14, (8.9, 19.2, 2.0), (8.6, 12.5, 1.4), 24),
    (GLASS, (8.6, 14.9, 1.5), (9.4, 10.0, 1.35), 22),
    (GLASS + 16, (8.8, 12.9, 1.45), (12.5, 11.6, 1.2), 20),  # turning east past the sofas, never at the TV wall
    (GLASS + 34, (9.6, 11.7, 1.35), (11.2, 15.2, 1.15), 20),
    (END, (10.4, 11.2, 1.25), (8.9, 17.5, 1.1), 20),
]


def hold(frame):
    """A slow drift round the finished house."""
    a = math.radians(6) * (frame - SPIRAL1) / (DIVE0 - SPIRAL1)
    dx, dy = HOLD_EYE[0] - HOLD_TARGET[0], HOLD_EYE[1] - HOLD_TARGET[1]
    eye = (HOLD_TARGET[0] + dx * math.cos(a) - dy * math.sin(a), HOLD_TARGET[1] + dx * math.sin(a) + dy * math.cos(a), HOLD_EYE[2])
    return eye, HOLD_TARGET, HOLD_LENS


def camera_at(frame):
    if frame <= SPIRAL1:
        return spiral(max(frame, HOLD))
    if frame <= DIVE0:
        return hold(frame)
    keys = [(DIVE0, *hold(DIVE0))] + DIVE[1:]
    for (f0, e0, t0_, l0), (f1, e1, t1_, l1) in zip(keys, keys[1:]):
        if frame <= f1:
            t = (frame - f0) / (f1 - f0)
            # ease only into the first leg and out of the last, so the move does not stop at each key
            t = smooth(t) if f0 == DIVE0 or f1 == END else t
            return lerp(e0, e1, t), lerp(t0_, t1_, t), l0 + (l1 - l0) * t
    return keys[-1][1:]


def blurred(frame, radius=5):
    """Average the path over a few frames: the straight legs of the dive round off into one move."""
    if frame < DIVE0 - radius or frame > END - radius:
        return camera_at(frame)
    frames = range(frame - radius, frame + radius + 1)
    eyes, targets, lenses = zip(*(camera_at(f) for f in frames))
    n = len(frames)
    return tuple(sum(c) / n for c in zip(*eyes)), tuple(sum(c) / n for c in zip(*targets)), sum(lenses) / n


for frame in range(0, END + 1):
    eye, target, lens = blurred(frame)
    e, t = P(eye[0], eye[1]), P(target[0], target[1])
    cam_o.location = (e.x, e.y, eye[2])
    look = Vector((t.x, t.y, target[2])) - cam_o.location
    # straight down the view has no horizon: keep north up on the sheet
    cam_o.rotation_euler = look.to_track_quat("-Z", "Y").to_euler() if abs(look.normalized().z) < 0.999 else (0, 0, 0)
    cam.lens = lens
    cam_o.keyframe_insert("location", frame=frame)
    cam_o.keyframe_insert("rotation_euler", frame=frame)
    cam.keyframe_insert("lens", frame=frame)

with open(os.path.join(OUT, "timeline.json"), "w") as f:
    json.dump(timeline, f, indent=1)
print(f"film: {END + 1} frames ({(END + 1) / FPS:.1f} s), {len(timeline['landings'])} landings")

FIT = not FILM_OPTS.get("nofit")
# ---------------------------------------------------------------- fit the machine: for the film only
# The scanned plants are most of the polygons; at film size a quarter of them reads the same.
for mesh, _, _, _ in G["MODEL_CACHE"].values() if FIT else []:
    if len(mesh.polygons) > 50000:
        carrier = bpy.data.objects.new("decimate_tmp", mesh)
        ROOT.objects.link(carrier)
        carrier.modifiers.new("decimate", "DECIMATE").ratio = 0.25
        light = bpy.data.meshes.new_from_object(carrier.evaluated_get(bpy.context.evaluated_depsgraph_get()))
        bpy.data.objects.remove(carrier, do_unlink=True)
        for o in bpy.data.objects:
            if o.data is mesh:
                o.data = light
for im in bpy.data.images if FIT else []:  # 2k maps are wasted on a 640 px frame
    if im.name != "plan_sheet.png" and not im.is_float and max(im.size) > 1024:
        im.scale(im.size[0] // 2, im.size[1] // 2)

if FILM_OPTS.get("stats"):  # what eats the memory: meshes by polygon count, textures by size
    meshes = sorted(((len(o.data.polygons), o.name) for o in bpy.data.objects if o.type == "MESH"), reverse=True)
    print("polygons total", sum(n for n, _ in meshes))
    for n, name in meshes[:12]:
        print(f"  {n:8d}  {name}")
    images = sorted(((im.size[0] * im.size[1] * 4 * (4 if im.is_float else 1) / 2 ** 20, im.name, tuple(im.size)) for im in bpy.data.images), reverse=True)
    print("textures total MB", round(sum(mb for mb, _, _ in images)))
    for mb, name, size in images[:12]:
        print(f"  {mb:7.1f} MB  {name}  {size}")
    raise SystemExit

# ---------------------------------------------------------------- render
scene.frame_start, scene.frame_end = 0, END
scene.render.use_persistent_data = True
if FILM_OPTS.get("stills"):
    frames = [int(v) for v in str(FILM_OPTS["stills"]).split(",")]
else:
    frames = list(range(0, END + 1, int(FILM_OPTS.get("step", 1))))
budget = float(FILM_OPTS.get("minutes", 1e9)) * 60  # stop cleanly after this long; the next run resumes
t_start = time.time()
done = 0
for frame in frames:
    path = os.path.join(FRAMES_DIR, f"f{frame:04d}.png")
    if os.path.exists(path) and os.path.getsize(path) > 0:
        continue
    if time.time() - t_start > budget:
        break
    scene.frame_set(frame)
    scene.render.filepath = path
    bpy.ops.render.render(write_still=True)
    done += 1
left = sum(1 for f in frames if not os.path.exists(os.path.join(FRAMES_DIR, f"f{f:04d}.png")))
print(f"rendered {done} frames in {time.time() - t_start:.0f}s, {left} left")
