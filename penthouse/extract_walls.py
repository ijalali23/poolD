"""Read the penthouse plan PDF into metres: wall rectangles, columns and window lines.

The PDF is a CAD export. Walls are its grey (0.6) fill, columns the salmon outlines, windows the cyan lines. Scale: the room labels give 11.07 pt per foot
(36.32 pt per metre). Origin is PDF point (90, 170); x runs east, y runs south.

Run: python extract_walls.py   (writes walls.json and walls_dbg.png next to this file)
"""
import json
import os

import cv2
import numpy as np
import pymupdf

HERE = os.path.dirname(os.path.abspath(__file__))
OX, OY, PT_PER_M = 90.0, 170.0, 36.32
Z = 8  # mask pixels per pt
GREY, SALMON, CYAN = (0.6, 0.6, 0.6), (1.0, 0.62, 0.5), (0.43, 0.87, 0.87)


def colour(c):
    return tuple(round(v, 2) for v in (c or ()))


def to_m(x_pt, y_pt):
    return round((x_pt - OX) / PT_PER_M, 3), round((y_pt - OY) / PT_PER_M, 3)


def to_rects(mask):
    """Exact rectangle cover of a binary mask: runs per row, merged down while the same run repeats."""
    out, live = [], {}
    for y in range(mask.shape[0] + 1):
        runs = set()
        if y < mask.shape[0]:
            xs = np.nonzero(mask[y])[0]
            if len(xs):
                br = np.nonzero(np.diff(xs) > 1)[0]
                runs = set(zip(np.r_[xs[0], xs[br + 1]].tolist(), np.r_[xs[br] + 1, xs[-1] + 1].tolist()))
        for r in list(live):
            if r not in runs:
                out.append((r[0], live.pop(r), r[1], y))
        for r in runs:
            live.setdefault(r, y)
    return out


page = pymupdf.open(os.path.join(HERE, "plan.pdf"))[0]
drawings = page.get_drawings()
# Walls: render the page and keep the grey fill (some fills are self-crossing polygons, so the raster is the
# reliable read), then grow by half the 1.08 pt black outline that is drawn centred on each wall edge.
pm = page.get_pixmap(matrix=pymupdf.Matrix(Z, Z))
rgb = np.frombuffer(pm.samples, np.uint8).reshape(pm.h, pm.w, pm.n)[:, :, :3].astype(int)
mask = (np.abs(rgb - 153).max(axis=2) < 10).astype(np.uint8)
mask = cv2.morphologyEx(mask, cv2.MORPH_CLOSE, np.ones((9, 9), np.uint8))  # heal furniture lines drawn across walls
mask = cv2.morphologyEx(mask, cv2.MORPH_OPEN, np.ones((9, 9), np.uint8))  # drop hairlines and anti-aliased text
# Keep the building only: the site boundary leaves grey specks and the sink's drainer is hatched in wall grey.
keep = np.zeros_like(mask)
bx0, by0, bx1, by1 = (int(v * Z) for v in (OX, OY, OX + 14.0 * PT_PER_M, OY + 23.7 * PT_PER_M))
keep[by0:by1, bx0:bx1] = 1
SINK = (12.3, 6.9, 12.85, 7.9)
keep[int((OY + SINK[1] * PT_PER_M) * Z):int((OY + SINK[3] * PT_PER_M) * Z), int((OX + SINK[0] * PT_PER_M) * Z):int((OX + SINK[2] * PT_PER_M) * Z)] = 0
mask &= keep
n, lab, stats, _ = cv2.connectedComponentsWithStats(mask, 8)
for i in range(1, n):
    if stats[i, cv2.CC_STAT_AREA] < 0.02 * (Z * PT_PER_M) ** 2:
        mask[lab == i] = 0
mask = cv2.dilate(mask, np.ones((2 * (Z // 2) + 1, 2 * (Z // 2) + 1), np.uint8))
columns, windows = [], []
for g in drawings:
    if colour(g.get("color")) == SALMON:
        r = g["rect"]
        if r.width > 3 and r.height > 3:
            columns.append([*to_m(r.x0, r.y0), *to_m(r.x1, r.y1)])
            cv2.rectangle(mask, (int(r.x0 * Z), int(r.y0 * Z)), (int(r.x1 * Z), int(r.y1 * Z)), 1, -1)
    elif colour(g.get("color")) == CYAN:
        for it in g["items"]:
            if it[0] == "l":
                a, b = to_m(it[1].x, it[1].y), to_m(it[2].x, it[2].y)
                if abs(a[0] - b[0]) + abs(a[1] - b[1]) > 0.3:
                    windows.append([*a, *b])

walls = []
for x0, y0, x1, y1 in to_rects(mask):
    if x1 - x0 >= Z and y1 - y0 >= Z:  # drop slivers under 1 pt (28 mm)
        walls.append([*to_m(x0 / Z, y0 / Z), *to_m(x1 / Z, y1 / Z)])
columns = sorted({tuple(c) for c in columns})
json.dump({"pt_per_m": PT_PER_M, "origin_pt": [OX, OY], "walls": walls, "columns": columns, "window_lines": windows},
          open(os.path.join(HERE, "walls.json"), "w"), indent=1)

xs = [v for w in walls for v in (w[0], w[2])]
ys = [v for w in walls for v in (w[1], w[3])]
print("wall rects", len(walls), "columns", len(columns), "window lines", len(windows))
print("footprint x", min(xs), max(xs), "y", min(ys), max(ys), "wall area m2", round(mask.sum() / (Z * PT_PER_M) ** 2, 2))

K = 60  # debug px per metre
dbg = np.full((int(25 * K), int(15.5 * K), 3), 255, np.uint8)
P = lambda x, y: (int((x + 0.5) * K), int((y + 1) * K))
for w in walls:
    cv2.rectangle(dbg, P(w[0], w[1]), P(w[2], w[3]), (90, 90, 90), -1)
for c in columns:
    cv2.rectangle(dbg, P(c[0], c[1]), P(c[2], c[3]), (80, 120, 255), 2)
for w in windows:
    cv2.line(dbg, P(w[0], w[1]), P(w[2], w[3]), (220, 180, 0), 2)
for v in range(0, 15):
    cv2.putText(dbg, str(v), (P(v, -0.6)[0], 20), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 0, 200), 1)
for v in range(0, 24):
    cv2.putText(dbg, str(v), (4, P(0, v)[1]), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (200, 0, 0), 1)
cv2.imwrite(os.path.join(HERE, "walls_dbg.png"), dbg)
