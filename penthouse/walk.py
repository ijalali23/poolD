"""The walkthrough: one unbroken first-person walk through every room of the flat.

It starts in the stair lobby, comes in through the main door, goes north to the three bedrooms, their toilets, the
walk-in wardrobe and the sitout, comes back through the dining room and the kitchen, crosses the living room and
steps out onto the terrace. The route is a list of stops in plan metres; it is checked against the walls and the
furniture before a frame is rendered.

Run:
  python walk.py --check                        # draw the route on the plan, list anything it walks into (no Blender)
  python walk.py --res 960x540 --samples 12     # every frame; frames already on disk are skipped
  python walk.py --step 2 ...                   # every second frame first: a complete draft at half the frame rate
  python walk.py --stills 0,300,900 ...         # single moments for checks
  python walk.py --encode [--step 2]            # caption each frame with its room and write out/walkthrough.mp4
Frames land in out/walk/.
"""
import json
import math
import os
import subprocess
import sys

from shared import HERE, build_scene, fit, options, render_frames

OPTS = options(sys.argv[1:])
PLAN = json.load(open(os.path.join(HERE, "plan.json")))
WALLS = json.load(open(os.path.join(HERE, "walls.json")))
OUT = os.environ.get("BLUEPRINT_OUT", os.path.join(HERE, "out"))
FRAMES_DIR = os.path.join(OUT, "walk")
FPS = 24
EYE = 1.5  # metres above the floor
WALK = 1.35  # metres per second
TURN = math.radians(75)  # the fastest the head turns, per second
SMOOTH = 9  # frames each side the path is averaged over: corners round off into one move
CLEAR = 0.2  # the closest the eye may come to a wall or a piece of furniture

# Each stop: where the eye is, what it looks at (plan metres), and optionally the height of what it looks at.
# Two stops at the same place are a look round. The toilets and the wardrobe are too tight to turn round in:
# the walk looks in from the door and backs out.
ROUTE = [
    ((3.4, 9.25), (7.2, 9.25)),  # stair lobby, facing the main door
    ((6.3, 9.25), (9.5, 9.6)),
    ((7.9, 9.35), (10.6, 11.6)),  # through the main door: the living room opens up
    ((8.5, 9.95), (11.3, 12.6)),
    ((9.5, 9.95), (11.3, 12.6)),
    ((9.5, 9.95), (9.0, 7.0)),  # turn north, to the dining room
    ((9.6, 8.3), (8.2, 7.2), 0.9),  # past the table
    ((9.5, 6.4), (7.9, 6.2), 1.0),
    ((8.3, 6.15), (7.7, 4.6)),
    ((7.85, 5.6), (7.85, 3.4)),
    ((7.9, 4.3), (9.6, 3.75)),  # the passage, east to bedroom 3
    ((9.0, 3.75), (11.6, 2.6)),
    ((10.2, 3.35), (12.0, 1.9), 0.8),  # master bedroom 2: the bed
    ((10.5, 3.3), (13.7, 3.65)),  # the east window
    ((10.5, 3.45), (10.45, 5.6)),  # the walk-in wardrobe, through its arch
    ((10.4, 4.72), (12.9, 4.95)),  # a step in, turning to toilet 3
    ((11.05, 4.8), (12.9, 5.1), 1.0),
    ((10.4, 4.72), (12.9, 4.95)),  # too tight to turn round in: back out the way the walk came
    ((10.45, 3.6), (12.2, 2.4)),
    ((10.3, 3.65), (8.8, 3.75)),
    ((9.0, 3.75), (7.4, 3.3)),
    ((7.58, 3.8), (7.6, 1.0)),  # the sitout, through its sliding door
    ((7.58, 2.45), (8.3, 0.2)),
    ((7.58, 2.45), (9.2, 1.2), 1.0),
    ((7.58, 2.9), (7.0, 4.2)),
    ((7.5, 3.85), (5.2, 3.3)),  # the lobby, west to master bedroom 1
    ((6.5, 3.3), (4.2, 3.0)),
    ((5.2, 3.15), (2.6, 2.1), 0.9),
    ((4.3, 2.75), (1.8, 1.9), 0.8),  # the bed
    ((4.3, 2.75), (3.2, 0.3)),  # the north glazing and its balcony
    ((4.6, 2.4), (6.4, 2.25)),  # toilet 1
    ((5.75, 2.3), (6.75, 1.2), 0.9),
    ((4.9, 2.4), (6.4, 2.0)),
    ((5.2, 2.5), (5.5, 3.6)),
    ((5.3, 3.15), (6.9, 3.4)),
    ((6.35, 3.45), (6.3, 4.6)),
    ((6.4, 4.15), (5.0, 4.35)),  # bedroom 2
    ((5.2, 4.3), (3.0, 4.9), 0.9),
    ((4.3, 4.4), (2.6, 5.1), 0.8),
    ((4.3, 4.4), (1.1, 5.2)),  # the west glazing
    ((5.2, 4.3), (6.9, 4.3)),
    ((6.75, 4.25), (6.75, 5.8)),  # toilet 2
    ((6.75, 4.95), (6.35, 6.2), 0.9),
    ((6.75, 4.3), (6.6, 5.8)),
    ((6.8, 4.3), (8.2, 4.4)),
    ((7.85, 4.5), (7.85, 6.5)),  # back south to the dining room
    ((7.9, 5.9), (8.1, 7.6), 0.8),  # the table
    ((8.5, 6.15), (10.0, 6.6)),
    ((9.6, 7.2), (11.6, 7.2)),
    ((10.9, 7.5), (12.3, 6.2), 1.0),  # the kitchen
    ((11.2, 7.6), (11.4, 9.4), 0.9),  # the island
    ((11.2, 7.6), (9.2, 9.6)),
    ((9.7, 8.4), (9.3, 10.6)),
    ((9.5, 9.95), (11.6, 12.5), 0.7),  # the living room: the sofas
    ((9.0, 11.6), (11.9, 12.8), 0.8),
    ((8.75, 12.3), (7.3, 12.5)),  # the television wall
    ((8.75, 12.3), (8.65, 16.5)),  # the terrace through the glass
    ((8.65, 14.2), (9.2, 17.5)),
    ((8.75, 15.4), (11.0, 19.5), 0.9),  # out onto the terrace
    ((9.6, 17.2), (12.6, 20.5), 0.8),
    ((11.9, 17.6), (13.6, 22.5), 1.0),  # the planters and the view
    ((12.2, 20.8), (11.0, 23.5), 1.2),
    ((12.2, 21.2), (9.6, 14.6), 1.5),  # turn back to the house
]
OPEN_PANES = ["glass_living_south_0", "glass_sitout_south_0"]  # these two sliding doors stand open


def inside(poly, x, y):
    hit = False
    for (ax, ay), (bx, by) in zip(poly, poly[1:] + poly[:1]):
        if (ay > y) != (by > y) and x < ax + (y - ay) * (bx - ax) / (by - ay):
            hit = not hit
    return hit


VESTIBULE = (7.24, 8.56, 8.97, 9.86)  # inside the main door, screened from the living room by a stub wall


def room_at(x, y):
    if VESTIBULE[0] <= x <= VESTIBULE[2] and VESTIBULE[1] <= y <= VESTIBULE[3]:
        return "vestibule"
    for r in PLAN["rooms"]:
        if ("poly" in r and inside(r["poly"], x, y)) or ("poly" not in r and r["x0"] <= x <= r["x1"] and r["y0"] <= y <= r["y1"]):
            return r["name"]
    return None


CAPTIONS = {
    "vestibule": "FOYER",
    "stair_lobby": "STAIR LOBBY", "foyer": "LIVING ROOM", "living": "LIVING ROOM", "dining": "DINING ROOM", "dining_north": "DINING ROOM",
    "kitchen": "KITCHEN", "passage": "PASSAGE", "passage_south": "PASSAGE", "lobby": "BEDROOM LOBBY",
    "m_bedroom_1": "MASTER BEDROOM 1", "m_bedroom_1_entry": "MASTER BEDROOM 1", "toilet_1": "TOILET 1",
    "bedroom_2": "BEDROOM 2", "bedroom_2_entry": "BEDROOM 2", "toilet_2": "TOILET 2",
    "m_bedroom_2": "MASTER BEDROOM 2", "wic": "WALK-IN WARDROBE", "toilet_3": "TOILET 3", "sitout": "SITOUT", "terrace": "OPEN TERRACE",
}


# ---------------------------------------------------------------- the path, frame by frame
def unwrap(angle, near):
    while angle - near > math.pi:
        angle -= 2 * math.pi
    while angle - near < -math.pi:
        angle += 2 * math.pi
    return angle


def keys():
    """(frame, x, y, yaw, target height) per stop: a leg takes as long as the walk or the turn, whichever is longer."""
    out, frame = [], 0.0
    for n, stop in enumerate(ROUTE):
        (x, y), (tx, ty) = stop[0], stop[1]
        tz = stop[2] if len(stop) > 2 else 1.3
        heading = math.atan2(ty - y, tx - x)
        if n:
            _, px, py, pyaw, _ = out[-1]
            heading = unwrap(heading, pyaw)
            seconds = max(math.hypot(x - px, y - py) / WALK, abs(heading - pyaw) / TURN, 0.5)
            frame += seconds * FPS
        out.append((frame, x, y, heading, (tz, math.hypot(tx - x, ty - y))))
    return out


def raw_path():
    ks = keys()
    hold = FPS  # a second still at each end
    end = int(round(ks[-1][0]))
    frames, k = [], 0
    for frame in range(-hold, end + hold + 1):
        f = min(max(frame, 0), end)
        while k + 1 < len(ks) - 1 and ks[k + 1][0] <= f:
            k += 1
        (f0, x0, y0, a0, (z0, d0)), (f1, x1, y1, a1, (z1, d1)) = ks[k], ks[k + 1]
        t = (f - f0) / (f1 - f0)
        t = t * t * (3 - 2 * t) if (x0, y0) == (x1, y1) else t  # a look round eases in and out
        pitch0, pitch1 = math.atan2(z0 - EYE, d0), math.atan2(z1 - EYE, d1)
        frames.append((x0 + (x1 - x0) * t, y0 + (y1 - y0) * t, a0 + (a1 - a0) * t, pitch0 + (pitch1 - pitch0) * t))
    return frames


def path():
    """The raw path averaged over a few frames each side, so no stop is a hard corner."""
    raw = raw_path()
    out = []
    for i in range(len(raw)):
        window = raw[max(0, i - SMOOTH):i + SMOOTH + 1]
        out.append(tuple(sum(c) / len(window) for c in zip(*window)))
    return out


PATH = path()
END = len(PATH) - 1


# ---------------------------------------------------------------- check the route against the plan
def obstacles():
    solid = [(*w, "wall") for w in WALLS["walls"]] + [(*c, "column") for c in WALLS["columns"]]
    for name, k in PLAN["kitchen"].items():
        if name in ("counter_north", "counter_east", "island"):
            solid.append((k["x0"], k["y0"], k["x1"], k["y1"], name))
    for f in PLAN["furniture"]:
        if f["type"] == "chair":
            solid.append((f["at"][0] - 0.25, f["at"][1] - 0.25, f["at"][0] + 0.25, f["at"][1] + 0.25, "chair"))
        elif f["type"] != "rug":
            solid.append((f["x0"], f["y0"], f["x1"], f["y1"], f["type"]))
    return solid


def check():
    from PIL import Image, ImageDraw

    solid = obstacles()
    scale, pad = 40, 1.0
    im = Image.new("RGB", (int((15 + 2 * pad) * scale), int((24.5 + 2 * pad) * scale)), "white")
    d = ImageDraw.Draw(im)

    def px(x, y):
        return ((x + pad) * scale, (y + pad + 1.0) * scale)

    for x0, y0, x1, y1, kind in solid:
        d.rectangle((*px(x0, y0), *px(x1, y1)), fill=(60, 60, 60) if kind in ("wall", "column") else (205, 185, 150))
    hits = {}
    for frame, (x, y, _, _) in enumerate(PATH):
        for x0, y0, x1, y1, kind in solid:
            gap = math.hypot(max(x0 - x, 0, x - x1), max(y0 - y, 0, y - y1))
            if gap < CLEAR:
                hits.setdefault((kind, round(x0, 2), round(y0, 2)), []).append((frame, round(x, 2), round(y, 2), round(gap, 2)))
    d.line([px(x, y) for x, y, _, _ in PATH], fill=(220, 40, 40), width=2)
    for (x, y), *_ in ROUTE:
        d.ellipse((px(x, y)[0] - 3, px(x, y)[1] - 3, px(x, y)[0] + 3, px(x, y)[1] + 3), fill=(30, 90, 220))
    for frame in range(0, END + 1, 2 * FPS):
        x, y, yaw, _ = PATH[frame]
        d.line([px(x, y), px(x + 0.5 * math.cos(yaw), y + 0.5 * math.sin(yaw))], fill=(20, 150, 60), width=2)
    os.makedirs(OUT, exist_ok=True)
    im.save(os.path.join(OUT, "walk_route.png"))
    rooms = []
    for x, y, _, _ in PATH:
        r = CAPTIONS.get(room_at(x, y))
        if r and (not rooms or rooms[-1] != r):
            rooms.append(r)
    print(f"{END + 1} frames, {(END + 1) / FPS:.1f} s")
    print("rooms in order:", " > ".join(rooms))
    missing = sorted(set(CAPTIONS.values()) - set(rooms))
    print("rooms never entered:", missing or "none")
    for (kind, x0, y0), samples in sorted(hits.items(), key=lambda kv: kv[1][0][0]):
        worst = min(samples, key=lambda s: s[3])
        print(f"  too close to {kind} at ({x0}, {y0}): frame {worst[0]} eye ({worst[1]}, {worst[2]}) gap {worst[3]} m")
    print("route is clear" if not hits else f"{len(hits)} obstacles within {CLEAR} m")
    return not hits


# ---------------------------------------------------------------- caption and encode
def encode():
    from PIL import Image, ImageDraw, ImageFont

    step = int(OPTS.get("step", 1))
    titled = os.path.join(OUT, "walk_titled")
    os.makedirs(titled, exist_ok=True)
    font_path = next((p for p in ("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", "/usr/share/fonts/dejavu/DejaVuSans-Bold.ttf")
                      if os.path.exists(p)), None)
    shown, since = None, 0
    for n, frame in enumerate(range(0, END + 1, step)):
        src = os.path.join(FRAMES_DIR, f"f{frame:04d}.png")
        if not os.path.exists(src):
            raise SystemExit(f"missing frame {src}: finish the render first")
        im = Image.open(src).convert("RGBA")
        W, H = im.size
        x, y, _, _ = PATH[frame]
        label = CAPTIONS.get(room_at(x, y), shown)
        if label != shown:
            shown, since = label, frame
        if shown:
            alpha = min(1.0, (frame - since) / (0.4 * FPS))  # each new room fades its name in
            font = ImageFont.truetype(font_path, H // 26) if font_path else ImageFont.load_default(H // 26)
            layer = Image.new("RGBA", im.size, (0, 0, 0, 0))
            d = ImageDraw.Draw(layer)
            tx, ty = W // 28, H - H // 9
            width = d.textlength(shown, font=font)
            d.rectangle((tx - 12, ty - 9, tx + width + 14, ty + H // 26 + 11), fill=(12, 12, 14, int(140 * alpha)))
            d.rectangle((tx - 12, ty - 9, tx - 8, ty + H // 26 + 11), fill=(235, 190, 120, int(255 * alpha)))
            d.text((tx, ty), shown, font=font, fill=(255, 255, 255, int(255 * alpha)))
            im = Image.alpha_composite(im, layer)
        im.convert("RGB").save(os.path.join(titled, f"f{n:04d}.png"))
    final = os.path.join(OUT, "walkthrough.mp4")
    subprocess.run([os.environ.get("FFMPEG", "ffmpeg"), "-y", "-loglevel", "error", "-framerate", f"{FPS}/{step}",
                    "-i", os.path.join(titled, "f%04d.png"), "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "17",
                    "-r", str(FPS), "-movflags", "+faststart", final], check=True)
    print("wrote", final, f"{(END + 1) / FPS:.1f} s")


if OPTS.get("check"):
    raise SystemExit(0 if check() else 1)
if OPTS.get("encode"):
    encode()
    raise SystemExit

# ---------------------------------------------------------------- the scene
G = build_scene(OPTS, doors=90)  # doors back against their walls, out of the walk

import bpy  # noqa: E402  (loaded by build.py above)
from mathutils import Vector  # noqa: E402

scene, P, ROOT = G["scene"], G["P"], G["ROOT"]
scene.render.fps = FPS
scene.frame_start, scene.frame_end = 0, END
G["set_interior"](True)  # ceilings on

for name in OPEN_PANES:  # slide the pane behind its neighbour
    pane, neighbour = bpy.data.objects[name], bpy.data.objects[name[:-1] + "1"]
    pane.location = neighbour.location + Vector((0, 0.03, 0))

# the main door swings open as the walk reaches it
door = next(o for o in PLAN["openings"] if o["name"] == "main_door")
leaf = bpy.data.objects["leaf_main_door"]
ajar = leaf.rotation_euler.z
sign = 1 if door["swing"] == "+x" else -1
reach = next(f for f, (x, _, _, _) in enumerate(PATH) if x > door["x0"] - 2.2)
for frame, angle in ((reach, ajar), (reach + int(1.4 * FPS), ajar + sign * math.radians(68))):
    leaf.rotation_euler.z = angle
    leaf.keyframe_insert("rotation_euler", index=2, frame=frame)

cam = bpy.data.cameras.new("walk")
cam.lens = 16
cam.clip_start, cam.clip_end = 0.05, 2000
cam_o = bpy.data.objects.new("walk", cam)
ROOT.objects.link(cam_o)
scene.camera = cam_o
for frame, (x, y, yaw, pitch) in enumerate(PATH):
    e = P(x, y)
    cam_o.location = (e.x, e.y, EYE)
    look = Vector((math.cos(yaw) * math.cos(pitch), -math.sin(yaw) * math.cos(pitch), math.sin(pitch)))  # plan south is world -y
    cam_o.rotation_euler = look.to_track_quat("-Z", "Y").to_euler()
    cam_o.keyframe_insert("location", frame=frame)
    cam_o.keyframe_insert("rotation_euler", frame=frame)

if not OPTS.get("nofit"):
    fit(G)
    # indoors every extra bounce is paid for in every pixel: three is enough to fill the rooms
    scene.cycles.max_bounces, scene.cycles.diffuse_bounces, scene.cycles.glossy_bounces = 4, 3, 2
    scene.cycles.transmission_bounces, scene.cycles.transparent_max_bounces = 3, 6
    scene.cycles.light_sampling_threshold = 0.05

if OPTS.get("stills"):
    frames = [int(v) for v in str(OPTS["stills"]).split(",")]
else:
    frames = list(range(0, END + 1, int(OPTS.get("step", 1))))
render_frames(scene, FRAMES_DIR, frames, OPTS.get("minutes", 1e9))
