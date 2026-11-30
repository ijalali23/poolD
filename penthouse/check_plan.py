"""Draw plan.json over walls.json and compare each room with its label. Run: python check_plan.py (writes plan_check.png)."""
import json
import os
import re

import cv2
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
PLAN = json.load(open(os.path.join(HERE, "plan.json")))
WALLS = json.load(open(os.path.join(HERE, "walls.json")))
K = 70  # px per metre
FT = 0.3048
img = np.full((int(25.2 * K), int(15.5 * K), 3), 255, np.uint8)
P = lambda x, y: (int(round((x + 0.5) * K)), int(round((y + 1.2) * K)))
FLOOR = {"wood": (170, 205, 235), "tile": (235, 225, 200), "marble": (235, 235, 235), "deck": (190, 215, 200),
         "stone": (215, 215, 215), "terrace": (200, 225, 215), "roof": (232, 232, 240)}


def feet(label):
    m = re.findall(r"(\d+)'(\d+)\"", label or "")
    return [int(a) * FT + int(b) * FT / 12 for a, b in m] if len(m) == 2 else None


def area(room):
    if "poly" in room:
        p = room["poly"]
        return abs(sum(p[i][0] * p[(i + 1) % len(p)][1] - p[(i + 1) % len(p)][0] * p[i][1] for i in range(len(p)))) / 2
    return (room["x1"] - room["x0"]) * (room["y1"] - room["y0"])


inside = 0.0
print(f"{'room':20s} {'measured m':>14s} {'label m':>14s} {'area m2':>8s}")
for r in PLAN["rooms"]:
    pts = r.get("poly") or [[r["x0"], r["y0"]], [r["x1"], r["y0"]], [r["x1"], r["y1"]], [r["x0"], r["y1"]]]
    cv2.fillPoly(img, [np.array([P(*p) for p in pts], np.int32)], FLOOR[r["floor"]])
    lab = feet(r.get("label"))
    size = "" if "poly" in r else f"{r['x1'] - r['x0']:.2f} x {r['y1'] - r['y0']:.2f}"
    print(f"{r['name']:20s} {size:>14s} {(f'{lab[0]:.2f} x {lab[1]:.2f}' if lab else ''):>14s} {area(r):8.2f}")
    if not r.get("open") and r["name"] not in ("stair_lobby", "lift"):
        inside += area(r)
    c = np.mean(pts, axis=0)
    cv2.putText(img, r["name"], (P(*c)[0] - 45, P(*c)[1]), cv2.FONT_HERSHEY_SIMPLEX, 0.36, (60, 60, 60), 1)
print("carpet area inside the flat m2", round(inside, 1), "sq ft", round(inside / FT ** 2))
for w in WALLS["walls"]:
    cv2.rectangle(img, P(w[0], w[1]), P(w[2], w[3]), (70, 70, 70), -1)
for c in WALLS["columns"]:
    cv2.rectangle(img, P(c[0], c[1]), P(c[2], c[3]), (60, 100, 255), 2)
for f in PLAN["furniture"]:
    if "at" in f:
        cv2.circle(img, P(*f["at"]), int(0.22 * K), (0, 150, 200), 2)
    else:
        cv2.rectangle(img, P(f["x0"], f["y0"]), P(f["x1"], f["y1"]), (0, 150, 200), 2)
for k in PLAN["kitchen"].values():
    cv2.rectangle(img, P(k["x0"], k["y0"]), P(k["x1"], k["y1"]), (150, 110, 0), 2)
COL = {"window": (230, 160, 0), "glazing": (230, 160, 0), "vent": (230, 200, 120)}
for o in PLAN["openings"]:
    cv2.rectangle(img, P(o["x0"], o["y0"]), P(o["x1"], o["y1"]), COL.get(o["kind"], (0, 140, 255)), -1)
    # an opening must sit in a gap: report any overlap with a wall rectangle
    if o["kind"] in ("vent", "lift_door"):  # set into a wall that the plan draws solid
        continue
    for w in WALLS["walls"]:
        ox = min(o["x1"], w[2]) - max(o["x0"], w[0])
        oy = min(o["y1"], w[3]) - max(o["y0"], w[1])
        if ox > 0.03 and oy > 0.03:
            print("overlap", o["name"], "with wall", w, round(ox, 2), round(oy, 2))
for v in range(0, 15):
    cv2.putText(img, str(v), (P(v, 0)[0] - 4, 16), cv2.FONT_HERSHEY_SIMPLEX, 0.45, (0, 0, 200), 1)
    cv2.line(img, P(v, -1), P(v, 24), (225, 225, 255), 1)
for v in range(0, 24):
    cv2.putText(img, str(v), (4, P(0, v)[1] + 4), cv2.FONT_HERSHEY_SIMPLEX, 0.45, (200, 0, 0), 1)
    cv2.line(img, P(-0.3, v), P(15, v), (255, 230, 225), 1)
cv2.imwrite(os.path.join(HERE, "plan_check.png"), img)
