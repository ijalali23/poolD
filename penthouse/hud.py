"""Overlay the part counter on the film frames and encode the silent film.

The counter reads timeline.json: how many parts have landed by each frame, and the stage being built, in that
stage's colour. It fades out once the wave has turned the clay into materials.

Run: python hud.py   (reads out/film/f*.png, writes out/silent.mp4)
"""
import json
import os
import subprocess

from PIL import Image, ImageDraw, ImageFont

OUT = os.environ.get("BLUEPRINT_OUT", os.path.join(os.path.dirname(os.path.abspath(__file__)), "out"))
FRAMES, HUD = os.path.join(OUT, "film"), os.path.join(OUT, "hud")
os.makedirs(HUD, exist_ok=True)
T = json.load(open(os.path.join(OUT, "timeline.json")))
FPS = T["fps"]
COLOURS = {"slab": (140, 140, 153), "columns": (242, 89, 64), "walls": (242, 191, 64), "floors": (77, 166, 242),
           "stairs": (153, 115, 230), "frames": (200, 200, 205), "glass": (89, 217, 217), "rails": (89, 217, 153),
           "furniture": (242, 128, 179), "terrace": (102, 204, 89)}
build = [e for e in T["landings"] if e["stage"] != "ceiling"]
total = len(build)
fade0, fade1 = T["wave"]["t1"] * FPS, T["wave"]["t1"] * FPS + 18


def font(size):
    for path in ("/usr/share/fonts/truetype/dejavu/DejaVuSansMono-Bold.ttf", "/usr/share/fonts/dejavu/DejaVuSansMono-Bold.ttf"):
        if os.path.exists(path):
            return ImageFont.truetype(path, size)
    return ImageFont.load_default(size)


n = 0
for frame in range(T["frames"]):
    src = os.path.join(FRAMES, f"f{frame:04d}.png")
    if not os.path.exists(src):
        raise SystemExit(f"missing frame {src}: finish film.py first")
    im = Image.open(src).convert("RGBA")
    W, H = im.size
    while n < total and build[n]["frame"] <= frame:
        n += 1
    alpha = 1.0 if frame <= fade0 else max(0.0, 1 - (frame - fade0) / (fade1 - fade0))
    if alpha > 0 and frame >= build[0]["frame"] - 12:
        layer = Image.new("RGBA", im.size, (0, 0, 0, 0))
        d = ImageDraw.Draw(layer)
        a = int(255 * alpha)
        big, small = font(H // 12), font(H // 30)
        x, y = W // 28, H - H // 5
        stage = build[min(n, total) - 1]["stage"] if n else build[0]["stage"]
        d.rectangle((x - 10, y - 8, x + W // 4, y + H // 7), fill=(12, 12, 14, int(150 * alpha)))
        d.rectangle((x - 10, y - 8, x - 4, y + H // 7), fill=(*COLOURS[stage], a))
        d.text((x + 6, y), f"{n:04d}", font=big, fill=(255, 255, 255, a))
        d.text((x + 8, y + H // 11), f"/ {total} PARTS  {stage.upper()}", font=small, fill=(*COLOURS[stage], a))
        im = Image.alpha_composite(im, layer)
    im.convert("RGB").save(os.path.join(HUD, f"f{frame:04d}.png"))

subprocess.run([os.environ.get("FFMPEG", "ffmpeg"), "-y", "-loglevel", "error", "-framerate", str(FPS), "-i", os.path.join(HUD, "f%04d.png"),
                "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "17", "-movflags", "+faststart", os.path.join(OUT, "silent.mp4")], check=True)
print("wrote", os.path.join(OUT, "silent.mp4"), f"{T['frames'] / FPS:.1f} s, counter to {total}")
