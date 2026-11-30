"""Tile the stills of one look into a contact sheet. Run: python sheet.py day|dusk"""
import os
import sys

from PIL import Image

OUT = os.environ.get("BLUEPRINT_OUT", os.path.join(os.path.dirname(os.path.abspath(__file__)), "out"))
look = sys.argv[1]
names = ["dollhouse", "living", "terrace", "bedroom", "kitchen"]
W, Hh = 640, 360
sheet = Image.new("RGB", (2 * W, 3 * Hh), "white")
for i, n in enumerate(names):
    path = os.path.join(OUT, f"render_{n}_{look}.png")
    if os.path.exists(path):
        sheet.paste(Image.open(path).convert("RGB").resize((W, Hh)), ((i % 2) * W, (i // 2) * Hh))
sheet.save(os.path.join(OUT, f"sheet_{look}.png"))
