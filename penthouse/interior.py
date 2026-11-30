"""The interior scheme for the penthouse: finishes, joinery, furniture, lighting, curtains, art and planting.

build.py makes the shell from the plan and then calls furnish(b), where b carries its helpers (box, cylinder, model,
the material table M, the plan-to-world transform P). Everything is placed in plan metres (x east, y south).

The scheme: warm lime-plaster walls, honed marble in the living areas and oak herringbone in the bedrooms, natural
walnut joinery with fluted fronts, brushed brass, and one earthy accent per room (terracotta, sage, indigo, olive).
"""
import math
import os
import random

import bpy  # isort: skip
import bmesh

FACE = {"N": 0, "E": 90, "S": 180, "W": 270}  # compass bearing a piece faces; pieces are modelled facing south
PALETTE = {  # sRGB, as a designer would spec them
    "ivory": "#EDE6DA", "sand": "#CDBFAA", "clay": "#B86B4B", "clay_wash": "#C99478", "sage": "#7C8B6F", "olive": "#4F5A43",
    "indigo": "#3E4E6B", "ochre": "#C9973F", "brass": "#B08D57", "charcoal": "#2B2B2B", "boucle": "#E8E0D2",
}


def rgb(name):
    """A palette colour as scene-linear RGB."""
    h = PALETTE[name].lstrip("#")
    return tuple(((c / 255 + 0.055) / 1.055) ** 2.4 if c / 255 > 0.04045 else c / 255 / 12.92
                 for c in (int(h[i:i + 2], 16) for i in (0, 2, 4)))


def furnish(b):
    """Fit out every room. b is build.py's namespace."""
    box, cylinder, model, M, P, H, FT = b.box, b.cylinder, b.model, b.M, b.P, b.H, b.FLOOR_TOP
    lights_on = b.LIGHTS_ON
    footprints = b.FOOTPRINTS  # plan rectangles a walker cannot pass through

    # ------------------------------------------------------------ materials
    M.update({
        "walnut": b.textured("walnut", "natural_walnut_veneer", 0.9, value=0.8, sat=0.9, tint=(0.80, 0.56, 0.40), rough=(0.8, 0.1)),
        "clay": b.principled("clay_limewash", rgb("clay_wash"), 0.95),
        "sage": b.principled("sage_limewash", rgb("sage"), 0.95),
        "indigo": b.principled("indigo_limewash", rgb("indigo"), 0.95),
        "boucle": fabric(b, "boucle", rgb("boucle"), nap=0.5),
        "bedlinen": fabric(b, "bedlinen", rgb("ivory"), nap=0.15),
        "velvet_clay": b.textured("velvet_clay", "velour_velvet", 0.6, sat=0.0, value=1.5, tint=rgb("clay")),
        "velvet_olive": b.textured("velvet_olive", "velour_velvet", 0.6, sat=0.0, value=1.5, tint=rgb("olive")),
        "velvet_indigo": b.textured("velvet_indigo", "velour_velvet", 0.6, sat=0.0, value=1.5, tint=rgb("indigo")),
        "waffle": b.textured("waffle_ochre", "waffle_pique_cotton", 0.5, value=0.8, sat=0.6),
        "jersey": b.textured("jersey", "cotton_jersey", 0.6, value=1.15, sat=0.6),
        "leather": b.textured("leather", "brown_leather", 0.6, value=1.1),
        "rug": b.textured("rug_wool", "rough_linen", 1.2, sat=0.0, value=1.25, tint=rgb("sand"), normal=1.0),
        "rug_border": b.textured("rug_border", "rough_linen", 1.2, sat=0.0, value=1.1, tint=(0.42, 0.33, 0.25), normal=1.0),
        "rug_indigo": b.textured("rug_indigo", "rough_linen", 1.2, sat=0.0, value=1.2, tint=rgb("indigo"), normal=1.0),
        "zellige": b.textured("zellige", "long_white_tiles", 0.9, value=1.05, rough=(0.25, 0.03), normal=1.5),
        "zellige_sage": b.textured("zellige_sage", "long_white_tiles", 0.9, sat=0.0, value=1.1, tint=rgb("sage"),
                                   rough=(0.25, 0.03), normal=1.5),
        "olive_lacquer": b.principled("olive_lacquer", rgb("olive"), 0.45),
        "brass": b.principled("brass", rgb("brass"), 0.28, 1.0),
        "mirror": b.principled("mirror", (0.9, 0.9, 0.9), 0.02, 1.0),
        "steel_brushed": b.principled("steel_brushed", (0.62, 0.62, 0.62), 0.38, 1.0),
        "bronze_mirror": b.principled("bronze_mirror", (0.75, 0.62, 0.48), 0.04, 1.0),
        "shade": b.principled("lamp_shade", rgb("ivory"), 0.9, emission=(1.0, 0.80, 0.58), strength=3.0 * lights_on),
        "glow": b.principled("led_strip", (1, 0.9, 0.8), 0.5, emission=(1.0, 0.78, 0.55), strength=14.0 * lights_on),
        "outdoor": fabric(b, "outdoor_fabric", rgb("sand"), nap=0.3),
        "sheer": sheer_material(b),
    })

    def note(x0, x1, y0, y1):
        footprints.append([round(min(x0, x1), 3), round(min(y0, y1), 3), round(max(x0, x1), 3), round(max(y0, y1), 3)])

    def turn(objs, x, y, face):
        """Rotate pieces modelled facing south about the plan point (x, y) to face a compass bearing."""
        a = math.radians(180 - FACE.get(face, face))
        if abs(a) > 1e-6:
            p, cs, sn = P(x, y), math.cos(a), math.sin(a)
            for o in objs:
                dx, dy = o.location.x - p.x, o.location.y - p.y
                o.location.x, o.location.y = p.x + cs * dx - sn * dy, p.y + sn * dx + cs * dy
                o.rotation_euler.z += a
        return objs

    def placed(objs, x, y, face, w, d, anchor="back"):
        """Turn a piece and record its footprint. anchor "back": (x, y) is the middle of its back edge."""
        turn(objs, x, y, face)
        a = math.radians(180 - FACE.get(face, face))
        ys = (0, d) if anchor == "back" else (-d / 2, d / 2)
        pts = [(x + math.cos(a) * u + math.sin(a) * v, y - math.sin(a) * u + math.cos(a) * v)
               for u in (-w / 2, w / 2) for v in ys]
        note(min(p[0] for p in pts), max(p[0] for p in pts), min(p[1] for p in pts), max(p[1] for p in pts))
        return objs

    def solid(name, bm, mat, x, y, z, smooth=True, coll=None):
        me = bpy.data.meshes.new(name)
        bm.to_mesh(me)
        bm.free()
        me.materials.append(mat)
        for p in me.polygons:
            p.use_smooth = smooth
        o = bpy.data.objects.new(name, me)
        p = P(x, y)
        o.location = (p.x, p.y, z)
        return b.link(o, coll)

    def cone(name, x, y, r0, r1, z0, z1, mat, verts=32, coll=None):
        """A cylinder or frustum standing on the plan point."""
        bm = bmesh.new()
        bmesh.ops.create_cone(bm, cap_ends=True, segments=verts, radius1=r0, radius2=r1, depth=z1 - z0)
        return solid(name, bm, mat, x, y, (z0 + z1) / 2, coll=coll)

    def ball(name, x, y, z, r, mat, squash=1.0):
        bm = bmesh.new()
        bmesh.ops.create_uvsphere(bm, u_segments=24, v_segments=12, radius=r)
        for v in bm.verts:
            v.co.z *= squash
        return solid(name, bm, mat, x, y, z)

    def slats(name, x0, x1, y0, y1, z0, z1, mat, pitch=0.045, width=0.028):
        """A fluted panel as one object: battens across the longer plan side."""
        along_x = x1 - x0 > y1 - y0
        length = (x1 - x0) if along_x else (y1 - y0)
        n = max(1, int(length / pitch))
        step = length / n
        bm = bmesh.new()
        for k in range(n):
            c = (k + 0.5) * step - length / 2
            made = bmesh.ops.create_cube(bm, size=1.0)["verts"]
            for v in made:
                if along_x:
                    v.co = (c + v.co.x * width, v.co.y * (y1 - y0), v.co.z * (z1 - z0))
                else:
                    v.co = (v.co.x * (x1 - x0), c + v.co.y * width, v.co.z * (z1 - z0))
        return solid(name, bm, mat, (x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2, smooth=False)

    def curtain(name, x0, x1, y0, y1, z0=0.03, z1=None, mat=None, amp=0.035):
        """A pleated curtain along the longer plan side, as one sheet."""
        z1 = z1 or b.GLAZING_HEAD + 0.25
        along_x = abs(x1 - x0) > abs(y1 - y0)
        length = abs(x1 - x0) if along_x else abs(y1 - y0)
        n = max(8, int(length / 0.02))
        bm = bmesh.new()
        rows = []
        for k in range(n + 1):
            s = k / n * length - length / 2
            off = amp * math.sin(k / n * length / 0.11 * 2 * math.pi)
            co = (s, off) if along_x else (off, s)
            rows.append((bm.verts.new((*co, z0 - (z0 + z1) / 2)), bm.verts.new((*co, z1 - (z0 + z1) / 2))))
        for (a0, a1), (b0, b1) in zip(rows, rows[1:]):
            bm.faces.new((a0, b0, b1, a1))
        return solid(name, bm, mat or M["sheer"], (x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2)

    def lamp_light(name, x, y, z, watts, radius=0.06):
        li = bpy.data.lights.new(name, "POINT")
        li.energy = watts * lights_on
        li.color = (1.0, 0.80, 0.58)
        li.shadow_soft_size = radius
        o = bpy.data.objects.new(name, li)
        p = P(x, y)
        o.location = (p.x, p.y, z)
        b.ROOT.objects.link(o)

    def downlight(name, x, y, z=H):
        cylinder(f"downlight_{name}", x, y, 0.045, z - 0.012, z - 0.002, M["downlight"], verts=16, coll=b.INTERIOR)
        li = bpy.data.lights.new(f"spot_{name}", "SPOT")
        li.energy = 75 if b.LOOK == "day" else 60  # in the evening the downlights dim and the lamps take over
        li.color = (1.0, 0.84, 0.66)
        li.spot_size = math.radians(110)
        li.spot_blend = 0.7
        li.shadow_soft_size = 0.06
        o = bpy.data.objects.new(li.name, li)
        p = P(x, y)
        o.location = (p.x, p.y, z - 0.03)
        b.ROOT.objects.link(o)  # the lamps stay on with the ceiling lifted off for the dollhouse

    def tray(name, x0, x1, y0, y1, spots):
        """A floating ceiling raft with a light cove around its edge and downlights in its face."""
        z = H - 0.16
        box(f"raft_{name}", x0, x1, y0, y1, z, H - 0.08, M["wall"], coll=b.INTERIOR)
        for k, (a0, a1, c0, c1) in enumerate(((x0 + 0.03, x1 - 0.03, y0 + 0.03, y0 + 0.05), (x0 + 0.03, x1 - 0.03, y1 - 0.05, y1 - 0.03),
                                              (x0 + 0.03, x0 + 0.05, y0 + 0.05, y1 - 0.05), (x1 - 0.05, x1 - 0.03, y0 + 0.05, y1 - 0.05))):
            box(f"cove_{name}_{k}", a0, a1, c0, c1, H - 0.08, H - 0.07, M["glow"], coll=b.INTERIOR)
        for k, (x, y) in enumerate(spots):
            downlight(f"{name}_{k}", x, y, z)

    def grid_lights(name, x0, x1, y0, y1, pitch=2.0):
        nx, ny = max(1, round((x1 - x0) / pitch)), max(1, round((y1 - y0) / pitch))
        for a in range(nx):
            for c in range(ny):
                downlight(f"{name}_{a}{c}", x0 + (a + 0.5) * (x1 - x0) / nx, y0 + (c + 0.5) * (y1 - y0) / ny)

    def pendant(name, x, y, drop, kind="dome", watts=40):
        """A ceiling pendant whose shade hangs `drop` below the ceiling."""
        z = H - drop
        cylinder(f"{name}_cord", x, y, 0.004, z, H, M["black"], verts=8)
        cylinder(f"{name}_rose", x, y, 0.04, H - 0.02, H, M["brass"], verts=16)
        if kind == "dome":
            cone(f"{name}_shade", x, y, 0.15, 0.03, z - 0.14, z, M["brass"])
            ball(f"{name}_bulb", x, y, z - 0.12, 0.04, M["shade"])
            lamp_light(f"{name}_light", x, y, z - 0.2, watts)
        elif kind == "globe":
            cone(f"{name}_cap", x, y, 0.035, 0.035, z - 0.05, z, M["brass"], verts=16)
            ball(f"{name}_shade", x, y, z - 0.15, 0.11, M["shade"])
            lamp_light(f"{name}_light", x, y, z - 0.32, watts, radius=0.11)
        else:  # a slim cylinder for bedsides
            cone(f"{name}_shade", x, y, 0.045, 0.045, z - 0.2, z, M["brass"], verts=16)
            cone(f"{name}_bulb", x, y, 0.04, 0.04, z - 0.215, z - 0.2, M["shade"], verts=16)
            lamp_light(f"{name}_light", x, y, z - 0.3, watts, radius=0.04)

    def table_lamp(name, x, y, z, base="ceramic", watts=25):
        cone(f"{name}_base", x, y, 0.07, 0.045, z, z + 0.22, M[base], verts=24)
        cylinder(f"{name}_stem", x, y, 0.008, z + 0.22, z + 0.3, M["brass"], verts=8)
        cone(f"{name}_shade", x, y, 0.12, 0.085, z + 0.28, z + 0.46, M["shade"])
        lamp_light(f"{name}_light", x, y, z + 0.38, watts, radius=0.1)

    def floor_lamp(name, x, y, lean_x=0.0, lean_y=0.0):
        cylinder(f"{name}_foot", x, y, 0.15, FT, FT + 0.02, M["black"])
        cylinder(f"{name}_stem", x, y, 0.012, FT, FT + 1.55, M["brass"], verts=12)
        cone(f"{name}_shade", x + lean_x, y + lean_y, 0.2, 0.14, FT + 1.42, FT + 1.68, M["shade"])
        lamp_light(f"{name}_light", x + lean_x, y + lean_y, FT + 1.5, 45, radius=0.12)
        note(x - 0.15, x + 0.15, y - 0.15, y + 0.15)

    def rug(name, x0, x1, y0, y1, mat="rug", border="rug_border"):
        box(f"{name}_edge", x0, x1, y0, y1, FT, FT + 0.010, M[border])
        box(name, x0 + 0.08, x1 - 0.08, y0 + 0.08, y1 - 0.08, FT, FT + 0.014, M[mat])

    def picture(name, x, y, z, w, h, face, art, frame="walnut"):
        """A framed print hung on the wall point (x, y), centred at height z."""
        objs = [box(f"{name}_frame", x - w / 2 - 0.02, x + w / 2 + 0.02, y, y + 0.025, z - h / 2 - 0.02, z + h / 2 + 0.02, M[frame]),
                box(f"{name}_print", x - w / 2, x + w / 2, y + 0.02, y + 0.028, z - h / 2, z + h / 2, art_material(b, art))]
        return turn(objs, x, y, face)

    def round_mirror(name, x, y, z, r, face, lit=False):
        """A round mirror on the wall point (x, y); lit adds a halo behind it."""
        objs = []
        for part, radius, depth, mat in (("rim", r + 0.012, 0.02, "brass"), ("glass", r, 0.024, "mirror")):
            bm = bmesh.new()
            bmesh.ops.create_cone(bm, cap_ends=True, segments=48, radius1=radius, radius2=radius, depth=depth)
            o = solid(f"{name}_{part}", bm, M[mat], x, y + depth / 2 + 0.015, z)
            o.rotation_euler.x = math.pi / 2
            objs.append(o)
        if lit:
            bm = bmesh.new()
            bmesh.ops.create_cone(bm, cap_ends=True, segments=48, radius1=r - 0.03, radius2=r - 0.03, depth=0.012)
            o = solid(f"{name}_halo", bm, M["glow"], x, y + 0.006, z)
            o.rotation_euler.x = math.pi / 2
            objs.append(o)
        return turn(objs, x, y, face)

    def decor(name, key, x, y, z, height, yaw=0.0):
        return model(name, key, x, y, z=z, yaw=yaw, height=height)

    def plant(name, key, x, y, height, yaw=0.0, z=FT):
        model(name, key, x, y, z=z, yaw=yaw, height=height)
        note(x - 0.2, x + 0.2, y - 0.2, y + 0.2)

    def books(name, x, y, z, n=5, along_x=True):
        """A short stack of books lying flat."""
        rnd = random.Random(name)
        covers = ("velvet_clay", "jersey", "olive_lacquer", "linen", "white")
        for k in range(n):
            w, d, t = rnd.uniform(0.2, 0.26), rnd.uniform(0.15, 0.19), rnd.uniform(0.022, 0.04)
            if not along_x:
                w, d = d, w
            box(f"{name}_{k}", x - w / 2, x + w / 2, y - d / 2, y + d / 2, z, z + t, M[covers[rnd.randrange(len(covers))]], bevel=0.003)
            z += t

    # ------------------------------------------------------------ seating
    def cushion(name, x, y, z, mat, size=0.42, tilt=0.0, lean="y"):
        o = box(name, x - size / 2, x + size / 2, y - 0.07, y + 0.07, z, z + size, M[mat], bevel=0.06)
        if lean == "y":
            o.rotation_euler.x = tilt
        return o

    def sofa(name, x, y, w, d, face, mat="boucle", arms=(True, True), cushions=("velvet_clay", "velvet_olive")):
        """A low modern sofa; (x, y) is the middle of its back edge."""
        x0, x1 = x - w / 2, x + w / 2
        arm = 0.14
        objs = [box(f"{name}_plinth", x0 + 0.06, x1 - 0.06, y + 0.06, y + d - 0.08, FT, FT + 0.10, M["black"]),
                box(f"{name}_base", x0, x1, y, y + d, FT + 0.10, FT + 0.26, M[mat], bevel=0.03),
                box(f"{name}_back", x0, x1, y, y + 0.16, FT + 0.26, FT + 0.70, M[mat], bevel=0.05)]
        s0 = x0 + (arm if arms[0] else 0.0)
        s1 = x1 - (arm if arms[1] else 0.0)
        if arms[0]:
            objs.append(box(f"{name}_arm_a", x0, x0 + arm, y, y + d, FT + 0.26, FT + 0.58, M[mat], bevel=0.05))
        if arms[1]:
            objs.append(box(f"{name}_arm_b", x1 - arm, x1, y, y + d, FT + 0.26, FT + 0.58, M[mat], bevel=0.05))
        seats = max(1, round((s1 - s0) / 0.8))
        sw = (s1 - s0) / seats
        for k in range(seats):
            objs.append(box(f"{name}_seat_{k}", s0 + k * sw + 0.004, s0 + (k + 1) * sw - 0.004, y + 0.16, y + d + 0.02,
                            FT + 0.26, FT + 0.44, M[mat], bevel=0.05))
            objs.append(box(f"{name}_pad_{k}", s0 + k * sw + 0.01, s0 + (k + 1) * sw - 0.01, y + 0.15, y + 0.33,
                            FT + 0.43, FT + 0.82, M[mat], bevel=0.07))
        for k, c in enumerate(cushions):
            cx = s0 + 0.26 + k * (s1 - s0 - 0.52) / max(1, len(cushions) - 1) if len(cushions) > 1 else (s0 + s1) / 2
            objs.append(cushion(f"{name}_cushion_{k}", cx, y + 0.42, FT + 0.44, c, tilt=-0.22))
        return placed(objs, x, y, face, w, d)

    def dining_chair(name, x, y, face, seat="velvet_olive"):
        """A walnut-framed chair with an upholstered seat and a curved-looking back; (x, y) is its centre."""
        objs = [box(f"{name}_seat", x - 0.23, x + 0.23, y - 0.22, y + 0.23, FT + 0.41, FT + 0.48, M[seat], bevel=0.025),
                box(f"{name}_back", x - 0.22, x + 0.22, y - 0.25, y - 0.20, FT + 0.58, FT + 0.84, M[seat], bevel=0.02)]
        for k, (dx, dy, top) in enumerate(((-0.2, -0.22, 0.84), (0.2, -0.22, 0.84), (-0.2, 0.2, 0.41), (0.2, 0.2, 0.41))):
            objs.append(box(f"{name}_leg_{k}", x + dx - 0.015, x + dx + 0.015, y + dy - 0.015, y + dy + 0.015, FT, FT + top, M["walnut"]))
        return placed(objs, x, y, face, 0.5, 0.5, anchor="centre")

    def stool(name, x, y, face, height=0.66):
        objs = [cylinder(f"{name}_seat", x, y, 0.18, FT + height, FT + height + 0.05, M["leather"]),
                box(f"{name}_back", x - 0.16, x + 0.16, y - 0.19, y - 0.16, FT + height + 0.10, FT + height + 0.24, M["leather"], bevel=0.012),
                cylinder(f"{name}_ring", x, y, 0.15, FT + 0.22, FT + 0.235, M["brass"], verts=24)]
        for k, (dx, dy) in enumerate(((-0.12, -0.12), (0.12, -0.12), (-0.12, 0.12), (0.12, 0.12))):
            top = height + (0.24 if dy < 0 else 0.0)
            objs.append(cylinder(f"{name}_leg_{k}", x + dx, y + dy, 0.011, FT, FT + top, M["black"], verts=8))
        return placed(objs, x, y, face, 0.4, 0.4, anchor="centre")

    def pouf(name, x, y, mat="leather"):
        ball(name, x, y, FT + 0.2, 0.27, M[mat], squash=0.75)
        note(x - 0.27, x + 0.27, y - 0.27, y + 0.27)

    def round_table(name, x, y, r, height, top="walnut", base="brass"):
        cylinder(f"{name}_top", x, y, r, FT + height - 0.03, FT + height, M[top], verts=48)
        cone(f"{name}_stem", x, y, r * 0.5, r * 0.28, FT + 0.02, FT + height - 0.03, M[base], verts=32)
        cylinder(f"{name}_foot", x, y, r * 0.55, FT, FT + 0.02, M[base], verts=32)
        note(x - r, x + r, y - r, y + r)

    # ------------------------------------------------------------ beds and storage
    def bed(name, x0, x1, y0, y1, throw="waffle", accent="velvet_clay"):
        """A platform bed with its head to the north (y0); other headings are turned by the caller."""
        cx = (x0 + x1) / 2
        objs = [box(f"{name}_plinth", x0 + 0.12, x1 - 0.12, y0 + 0.05, y1 - 0.15, FT, FT + 0.12, M["black"]),
                box(f"{name}_base", x0 - 0.04, x1 + 0.04, y0, y1 + 0.04, FT + 0.12, FT + 0.30, M["walnut"], bevel=0.008),
                box(f"{name}_mattress", x0 + 0.02, x1 - 0.02, y0 + 0.02, y1 - 0.02, FT + 0.30, FT + 0.52, M["white"], bevel=0.05),
                box(f"{name}_duvet", x0 - 0.03, x1 + 0.03, y0 + 0.62, y1 + 0.01, FT + 0.47, FT + 0.58, M["bedlinen"], bevel=0.04),
                box(f"{name}_fold", x0 - 0.03, x1 + 0.03, y0 + 0.62, y0 + 0.88, FT + 0.56, FT + 0.61, M["white"], bevel=0.02),
                box(f"{name}_throw", x0 - 0.04, x1 + 0.04, y1 - 0.5, y1 - 0.14, FT + 0.575, FT + 0.6, M[throw], bevel=0.01)]
        half = (x1 - x0) / 2
        for k, px in enumerate((x0 + 0.06, cx + 0.03)):
            sleep = box(f"{name}_pillow_{k}", px, px + half - 0.09, y0 + 0.2, y0 + 0.6, FT + 0.52, FT + 0.66, M["white"], bevel=0.06)
            prop = box(f"{name}_sham_{k}", px, px + half - 0.09, y0 + 0.06, y0 + 0.2, FT + 0.52, FT + 0.98, M["jersey"], bevel=0.06)
            prop.rotation_euler.x = 0.25
            objs += [sleep, prop]
        objs.append(cushion(f"{name}_accent", cx, y0 + 0.5, FT + 0.6, accent, size=0.36, tilt=0.35))
        return objs

    def nightstand(name, x, y, w=0.45, lamp=False):
        """A floating walnut drawer against the head wall at y."""
        box(f"{name}_box", x - w / 2, x + w / 2, y, y + 0.40, FT + 0.28, FT + 0.50, M["walnut"], bevel=0.004)
        box(f"{name}_pull", x - 0.06, x + 0.06, y + 0.40, y + 0.412, FT + 0.385, FT + 0.395, M["brass"])
        if lamp:
            table_lamp(f"{name}_lamp", x, y + 0.2, FT + 0.50)
        note(x - w / 2, x + w / 2, y, y + 0.4)

    def wardrobe(name, x, y, w, face, d=0.6, height=2.6, fluted=False):
        """A full-height walnut wardrobe; (x, y) is the middle of its back."""
        x0, x1 = x - w / 2, x + w / 2
        objs = [box(f"{name}_carcass", x0, x1, y, y + d - 0.02, FT, FT + height, M["cabinet"]),
                box(f"{name}_plinth", x0, x1, y + d - 0.06, y + d - 0.03, FT, FT + 0.08, M["black"])]
        doors = max(2, round(w / 0.5))
        dw = w / doors
        for k in range(doors):
            a, c = x0 + k * dw + 0.003, x0 + (k + 1) * dw - 0.003
            if fluted and k % 2 == 0:
                objs.append(box(f"{name}_door_{k}", a, c, y + d - 0.02, y + d - 0.008, FT + 0.08, FT + height - 0.01, M["cabinet"]))
                objs.append(slats(f"{name}_flutes_{k}", a, c, y + d - 0.008, y + d + 0.006, FT + 0.08, FT + height - 0.01, M["walnut"]))
            else:
                objs.append(box(f"{name}_door_{k}", a, c, y + d - 0.02, y + d, FT + 0.08, FT + height - 0.01, M["walnut"]))
            px = c - 0.03 if k % 2 == 0 else a + 0.03
            objs.append(box(f"{name}_pull_{k}", px - 0.006, px + 0.006, y + d, y + d + 0.022, FT + 0.95, FT + 1.25, M["brass"]))
        return placed(objs, x, y, face, w, d)

    def credenza(name, x, y, w, face, d=0.4, height=0.72, top="walnut"):
        """A low cabinet on brass legs with fluted fronts; (x, y) is the middle of its back."""
        x0, x1 = x - w / 2, x + w / 2
        objs = [box(f"{name}_body", x0, x1, y, y + d - 0.012, FT + 0.16, FT + height - 0.02, M["walnut"], bevel=0.004),
                slats(f"{name}_front", x0 + 0.02, x1 - 0.02, y + d - 0.012, y + d, FT + 0.18, FT + height - 0.04, M["walnut"]),
                box(f"{name}_top", x0 - 0.01, x1 + 0.01, y - 0.0, y + d + 0.01, FT + height - 0.02, FT + height, M[top], bevel=0.003)]
        for k, (dx, dy) in enumerate(((0.06, 0.06), (w - 0.06, 0.06), (0.06, d - 0.06), (w - 0.06, d - 0.06))):
            objs.append(cylinder(f"{name}_leg_{k}", x0 + dx, y + dy, 0.012, FT, FT + 0.16, M["brass"], verts=10))
        return placed(objs, x, y, face, w, d)

    def headboard(name, x0, x1, y, face, mat, height=1.2):
        """Channel-tufted upholstery on the wall behind a bed, built on a north wall at y."""
        n = max(2, round((x1 - x0) / 0.3))
        w = (x1 - x0) / n
        objs = [box(f"{name}_rail", x0, x1, y, y + 0.075, FT + height, FT + height + 0.03, M["walnut"])]
        for k in range(n):
            objs.append(box(f"{name}_{k}", x0 + k * w + 0.003, x0 + (k + 1) * w - 0.003, y, y + 0.07, FT + 0.32, FT + height, M[mat], bevel=0.03))
        return turn(objs, (x0 + x1) / 2, y, face)

    def desk(name, x, y, w, face, d=0.52):
        x0, x1 = x - w / 2, x + w / 2
        objs = [box(f"{name}_top", x0, x1, y, y + d, FT + 0.72, FT + 0.75, M["walnut"], bevel=0.004),
                box(f"{name}_drawer", x0 + 0.02, x0 + 0.5, y + 0.02, y + d - 0.02, FT + 0.6, FT + 0.72, M["walnut"]),
                box(f"{name}_pull", x0 + 0.2, x0 + 0.32, y + d - 0.02, y + d - 0.008, FT + 0.655, FT + 0.665, M["brass"])]
        for k, (dx, dy) in enumerate(((0.04, 0.05), (w - 0.04, 0.05), (0.04, d - 0.05), (w - 0.04, d - 0.05))):
            objs.append(cylinder(f"{name}_leg_{k}", x0 + dx, y + dy, 0.013, FT, FT + 0.72, M["black"], verts=10))
        return placed(objs, x, y, face, w, d)

    # ------------------------------------------------------------ bathrooms
    def vanity(name, x, y, face, w=0.8):
        """A floating walnut vanity with a vessel basin, brass tap and a lit round mirror, on the wall point (x, y)."""
        objs = [box(f"{name}_cabinet", x - w / 2, x + w / 2, y, y + 0.44, FT + 0.45, FT + 0.78, M["walnut"], bevel=0.004),
                slats(f"{name}_front", x - w / 2 + 0.02, x + w / 2 - 0.02, y + 0.44, y + 0.452, FT + 0.47, FT + 0.76, M["walnut"]),
                box(f"{name}_top", x - w / 2 - 0.01, x + w / 2 + 0.01, y, y + 0.46, FT + 0.78, FT + 0.81, M["marble"], bevel=0.003),
                cone(f"{name}_basin", x, y + 0.24, 0.11, 0.16, FT + 0.81, FT + 0.92, M["ceramic"]),
                cylinder(f"{name}_tap", x, y + 0.05, 0.012, FT + 0.81, FT + 1.06, M["brass"], verts=12),
                box(f"{name}_spout", x - 0.01, x + 0.01, y + 0.05, y + 0.17, FT + 1.04, FT + 1.06, M["brass"])]
        objs += round_mirror(f"{name}_mirror", x, y, FT + 1.55, 0.3, "S", lit=True)
        lamp_light(f"{name}_light", *rotated(x, y, 0.0, 0.35, face), FT + 1.9, 30)
        return placed(objs, x, y, face, w, 0.46)

    def wc(name, x, y, face):
        """A wall-hung WC with a concealed cistern and brass flush plate, on the wall point (x, y)."""
        objs = [box(f"{name}_cistern", x - 0.28, x + 0.28, y, y + 0.12, FT, FT + 1.1, M["wall"]),
                box(f"{name}_ledge", x - 0.29, x + 0.29, y, y + 0.13, FT + 1.1, FT + 1.12, M["marble"]),
                box(f"{name}_plate", x - 0.11, x + 0.11, y + 0.12, y + 0.128, FT + 0.9, FT + 1.04, M["brass"]),
                box(f"{name}_pan", x - 0.18, x + 0.18, y + 0.12, y + 0.62, FT + 0.12, FT + 0.40, M["ceramic"], bevel=0.07),
                box(f"{name}_seat", x - 0.185, x + 0.185, y + 0.14, y + 0.625, FT + 0.40, FT + 0.425, M["white"], bevel=0.012)]
        return placed(objs, x, y, face, 0.58, 0.62)

    def shower(name, x0, x1, y0, y1, screens, head, tiled):
        """A walk-in shower: tiled walls, glass screens with a brass top rail, a rain head and a floor tray."""
        box(f"{name}_tray", x0, x1, y0, y1, FT, FT + 0.012, M["stone"])
        for k, (a0, a1, c0, c1) in enumerate(tiled):
            box(f"{name}_tiles_{k}", a0, a1, c0, c1, FT, 2.4, M["zellige_sage"])
        for k, (a0, a1, c0, c1) in enumerate(screens):
            along_x = a1 - a0 > c1 - c0
            box(f"{name}_glass_{k}", a0, a1, c0, c1, FT + 0.01, FT + 2.05, M["glass"])
            box(f"{name}_rail_{k}", a0 - (0 if along_x else 0.01), a1 + (0 if along_x else 0.01), c0 - (0.01 if along_x else 0),
                c1 + (0.01 if along_x else 0), FT + 2.05, FT + 2.07, M["brass"])
            note(a0 - 0.01, a1 + 0.01, c0 - 0.01, c1 + 0.01)
        hx, hy = head
        cylinder(f"{name}_arm", hx, hy, 0.009, 2.15, H, M["brass"], verts=10)
        cylinder(f"{name}_head", hx, hy, 0.11, 2.13, 2.15, M["brass"], verts=32)

    # ============================================================ the rooms
    b.STAGE[0] = "furniture"

    # ---- foyer: a console and mirror face the main door; a bench waits round the corner
    credenza("foyer_console", 8.97, 9.1, 0.8, "W", d=0.3, height=0.8, top="marble")
    round_mirror("foyer_mirror", 8.97, 9.1, 1.55, 0.36, "W")
    table_lamp("foyer_lamp", 8.82, 8.86, FT + 0.8, base="brass")
    decor("foyer_bowl", "wooden_bowl_02", 8.82, 9.28, FT + 0.8, 0.09)
    box("entry_bench", 7.24, 7.64, 10.12, 11.0, FT + 0.12, FT + 0.40, M["walnut"], bevel=0.004)
    box("entry_bench_plinth", 7.24, 7.6, 10.16, 10.96, FT, FT + 0.12, M["black"])
    box("entry_bench_pad", 7.25, 7.64, 10.13, 10.99, FT + 0.40, FT + 0.46, M["leather"], bevel=0.02)
    note(7.24, 7.64, 10.12, 11.0)
    picture("entry_art", 7.234, 10.56, 1.55, 0.5, 0.7, "E", 0)
    decor("entry_basket", "wicker_basket_01", 7.5, 9.98, FT, 0.22)
    rug("foyer_runner", 7.5, 8.55, 8.75, 9.75, mat="rug", border="rug_border")

    # ---- living: a fluted walnut media wall, a corner sectional under the windows, one leather lounge chair
    box("media_backing", 7.234, 7.25, 11.25, 14.3, FT, 2.75, M["cabinet"])
    slats("media_flutes", 7.25, 7.272, 11.25, 14.3, FT, 2.75, M["walnut"], pitch=0.05, width=0.032)
    box("media_niche_glow", 7.25, 7.26, 11.3, 14.25, 2.75, 2.76, M["glow"])
    box("tv", 7.272, 7.30, 12.05, 13.5, FT + 1.0, FT + 1.82, M["screen"])
    box("media_console", 7.24, 7.66, 11.45, 14.1, FT + 0.26, FT + 0.56, M["walnut"], bevel=0.004)
    box("media_console_top", 7.24, 7.67, 11.44, 14.11, FT + 0.56, FT + 0.58, M["marble"], bevel=0.003)
    box("media_console_glow", 7.3, 7.6, 11.5, 14.05, FT + 0.245, FT + 0.26, M["glow"])
    note(7.24, 7.67, 11.44, 14.11)
    decor("media_vase", "ceramic_vase_02", 7.46, 11.75, FT + 0.58, 0.34)
    books("media_books", 7.46, 13.75, FT + 0.58, n=4, along_x=False)
    decor("media_elephant", "carved_wooden_elephant", 7.46, 13.75, FT + 0.71, 0.16, yaw=110)
    plant("living_palm", "potted_plant_02", 7.62, 14.22, 1.25)

    sofa("sectional_east", 12.68, 13.2, 2.5, 0.95, "W", arms=(True, False), cushions=("velvet_clay", "waffle", "velvet_olive"))
    sofa("sectional_south", 11.05, 14.48, 1.4, 0.93, "N", arms=(False, True), cushions=("velvet_olive",))
    rug("living_rug", 9.45, 12.0, 11.45, 13.8)
    round_table("coffee_table", 10.85, 12.75, 0.5, 0.36, top="marble", base="walnut")
    round_table("coffee_table_low", 10.3, 12.2, 0.3, 0.44, top="walnut", base="brass")
    books("coffee_books", 10.95, 12.85, FT + 0.36, n=3)
    decor("coffee_bowl", "wooden_bowl_02", 10.7, 12.6, FT + 0.36, 0.1)
    decor("coffee_vase", "ceramic_vase_04", 10.3, 12.2, FT + 0.44, 0.24)
    model("lounge_chair", "mid_century_lounge_chair", 10.35, 11.0, yaw=205, height=0.95)
    note(9.95, 10.75, 10.6, 11.4)
    pouf("living_pouf", 9.75, 13.35)
    floor_lamp("living_floor_lamp", 12.55, 11.82, lean_x=-0.12)
    curtain("curtain_living_south_a", 7.45, 8.12, 14.5, 14.5)
    curtain("curtain_living_south_b", 10.0, 10.33, 14.5, 14.5)
    curtain("curtain_living_east", 12.84, 12.84, 12.55, 14.5)
    picture("living_art_a", 10.75, 14.562, 1.62, 0.7, 0.95, "N", 1)
    picture("living_art_b", 11.6, 14.562, 1.62, 0.7, 0.95, "N", 2)
    picture("living_art_c", 12.927, 9.85, 1.55, 0.6, 0.8, "W", 3)
    plant("balcony_plant", "potted_plant_04", 13.75, 14.2, 0.8)
    decor("balcony_lantern", "wooden_lantern_01", 13.9, 11.2, FT, 0.42)

    # ---- dining: a walnut table with six chairs under bronze mirror and three globe pendants
    for k in range(3):
        box(f"dining_mirror_{k}", 7.234, 7.242, 6.84 + k * 0.52, 7.32 + k * 0.52, FT + 1.1, FT + 2.35, M["bronze_mirror"])
        box(f"dining_mirror_trim_{k}", 7.234, 7.246, 6.83 + k * 0.52, 6.84 + k * 0.52, FT + 1.1, FT + 2.35, M["brass"])
    box("dining_table_top", 7.95, 8.75, 6.85, 8.35, FT + 0.71, FT + 0.75, M["walnut"], bevel=0.012)
    for k, y in enumerate((7.2, 8.0)):
        box(f"dining_table_leg_{k}", 8.15, 8.55, y - 0.06, y + 0.06, FT + 0.03, FT + 0.71, M["walnut"])
        box(f"dining_table_foot_{k}", 8.05, 8.65, y - 0.08, y + 0.08, FT, FT + 0.03, M["brass"])
    note(7.95, 8.75, 6.85, 8.35)
    for k, y in enumerate((7.1, 7.6, 8.1)):
        dining_chair(f"dining_chair_e{k}", 9.0, y, "W")
        dining_chair(f"dining_chair_w{k}", 7.62, y, "E", seat="velvet_clay" if k == 1 else "velvet_olive")
        pendant(f"dining_pendant_{k}", 8.35, y, (1.15, 1.35, 1.22)[k], kind="globe", watts=35)
    decor("dining_vase", "ceramic_vase_01", 8.35, 7.6, FT + 0.75, 0.3)
    decor("dining_bowl", "wooden_bowl_02", 8.35, 7.2, FT + 0.75, 0.08)
    credenza("sideboard", 9.24, 5.85, 1.4, "S", d=0.4, height=0.78, top="marble")
    table_lamp("sideboard_lamp", 8.77, 6.04, FT + 0.78)
    decor("sideboard_vase", "brass_vase_04", 9.67, 6.02, FT + 0.78, 0.3)
    decor("sideboard_pot", "ceramic_vase_03", 9.44, 6.08, FT + 0.78, 0.2)
    picture("dining_art", 9.24, 5.848, 1.6, 1.0, 0.75, "S", 4)

    # ---- kitchen: olive lacquer below, walnut above, marble tops, zellige splashback, brass over the island
    K = b.PLAN["kitchen"]
    cn, ce, isl, hob, sink = K["counter_north"], K["counter_east"], K["island"], K["hob"], K["sink"]
    tall = 0.66  # the fridge and oven tower at the west end of the north run
    box("kitchen_tower", cn["x0"], cn["x0"] + tall, cn["y0"], cn["y1"] + 0.02, FT, FT + 2.35, M["walnut"])
    box("kitchen_tower_plinth", cn["x0"], cn["x0"] + tall, cn["y1"], cn["y1"] + 0.03, FT, FT + 0.1, M["black"])
    # the fridge stands in the tower: two steel doors with long handles, the walnut carrying on over it
    fx0, fx1, fy = cn["x0"] + 0.03, cn["x0"] + tall - 0.03, cn["y1"] + 0.02
    box("fridge", fx0, fx1, fy - 0.04, fy + 0.035, FT + 0.1, FT + 1.88, M["steel_brushed"], bevel=0.006)
    box("fridge_split", fx0, fx1, fy + 0.035, fy + 0.037, FT + 0.74, FT + 0.75, M["black"])
    for k, (z0, z1) in enumerate(((0.3, 0.68), (0.85, 1.55))):
        box(f"fridge_handle_{k}", fx0 + 0.05, fx0 + 0.07, fy + 0.037, fy + 0.07, FT + z0, FT + z1, M["steel"])
    box("fridge_display", fx1 - 0.2, fx1 - 0.08, fy + 0.035, fy + 0.037, FT + 1.45, FT + 1.53, M["screen"])
    for key, c in (("north", dict(cn, x0=cn["x0"] + tall)), ("east", ce)):
        box(f"kitchen_{key}_base", c["x0"] + 0.02, c["x1"] - 0.02, c["y0"] + 0.02, c["y1"] - 0.02, FT + 0.1, FT + 0.86, M["olive_lacquer"])
        box(f"kitchen_{key}_plinth", c["x0"] + 0.05, c["x1"] - 0.05, c["y0"] + 0.05, c["y1"] - 0.06, FT, FT + 0.1, M["black"])
        box(f"kitchen_{key}_top", c["x0"], c["x1"], c["y0"], c["y1"], FT + 0.86, FT + 0.90, M["marble"], bevel=0.004)
    box("kitchen_splash_north", cn["x0"] + tall, cn["x1"], cn["y0"], cn["y0"] + 0.012, FT + 0.90, FT + 1.5, M["zellige"])
    box("kitchen_splash_east", ce["x1"] - 0.012, ce["x1"], ce["y0"], ce["y1"], FT + 0.90, FT + 1.05, M["zellige"])
    box("kitchen_uppers", hob["x1"] + 0.02, cn["x1"] - 0.62, cn["y0"], cn["y0"] + 0.35, FT + 1.5, FT + 2.35, M["walnut"])
    box("kitchen_hood", hob["x0"], hob["x1"], cn["y0"], cn["y0"] + 0.42, FT + 1.62, FT + 2.35, M["black"])
    box("kitchen_under_glow", cn["x0"] + tall + 0.05, cn["x1"] - 0.67, cn["y0"] + 0.05, cn["y0"] + 0.07, FT + 1.49, FT + 1.5, M["glow"])
    # appliances: oven under the hob, microwave in the wall units, dishwasher beside the corner, purifier by the sink
    front = cn["y1"] - 0.02
    box("oven", hob["x0"] + 0.08, hob["x1"] - 0.08, front, front + 0.012, FT + 0.2, FT + 0.8, M["screen"])
    box("oven_panel", hob["x0"] + 0.08, hob["x1"] - 0.08, front + 0.012, front + 0.016, FT + 0.7, FT + 0.8, M["steel_brushed"])
    box("oven_handle", hob["x0"] + 0.13, hob["x1"] - 0.13, front + 0.016, front + 0.045, FT + 0.655, FT + 0.67, M["steel"])
    for k in range(2):
        cylinder(f"oven_knob_{k}", hob["x0"] + 0.2 + k * 0.37, front + 0.02, 0.016, FT + 0.74, FT + 0.772, M["steel"], verts=16).rotation_euler.x = math.pi / 2
    mx0, mx1 = hob["x1"] + 0.06, hob["x1"] + 0.6
    box("microwave", mx0, mx1, cn["y0"] + 0.02, cn["y0"] + 0.362, FT + 1.52, FT + 1.86, M["steel_brushed"])
    box("microwave_door", mx0 + 0.02, mx1 - 0.13, cn["y0"] + 0.362, cn["y0"] + 0.366, FT + 1.54, FT + 1.84, M["screen"])
    box("microwave_handle", mx1 - 0.115, mx1 - 0.1, cn["y0"] + 0.362, cn["y0"] + 0.39, FT + 1.56, FT + 1.82, M["steel"])
    dx0, dx1 = hob["x1"] + 0.05, hob["x1"] + 0.65
    box("dishwasher", dx0, dx1, front, front + 0.014, FT + 0.12, FT + 0.85, M["steel_brushed"])
    box("dishwasher_handle", dx0 + 0.06, dx1 - 0.06, front + 0.014, front + 0.045, FT + 0.76, FT + 0.775, M["steel"])
    box("dishwasher_display", dx0 + 0.2, dx1 - 0.2, front + 0.014, front + 0.016, FT + 0.80, FT + 0.83, M["screen"])
    box("water_purifier", ce["x1"] - 0.14, ce["x1"], 7.45, 7.75, FT + 1.3, FT + 1.75, M["white"], bevel=0.02)
    box("water_purifier_tank", ce["x1"] - 0.145, ce["x1"] - 0.14, 7.5, 7.7, FT + 1.36, FT + 1.55, M["screen"])
    cylinder("water_purifier_tap", ce["x1"] - 0.16, 7.6, 0.008, FT + 1.24, FT + 1.3, M["steel"], verts=8)
    # on the counters: kettle, toaster, coffee machine, mixer
    cone("kettle", 12.55, 6.2, 0.075, 0.06, FT + 0.90, FT + 1.1, M["steel"])
    box("kettle_handle", 12.62, 12.66, 6.19, 6.21, FT + 0.95, FT + 1.08, M["black"])
    box("toaster", 12.5, 12.78, 6.52, 6.68, FT + 0.90, FT + 1.08, M["steel_brushed"], bevel=0.02)
    box("coffee_machine", 12.0, 12.24, 5.9, 6.2, FT + 0.90, FT + 1.24, M["black"], bevel=0.015)
    box("coffee_machine_tray", 12.03, 12.21, 6.2, 6.32, FT + 0.90, FT + 0.93, M["steel"])
    cone("coffee_cup", 12.12, 6.26, 0.03, 0.036, FT + 0.93, FT + 1.0, M["ceramic"], verts=16)
    cone("mixer_base", 11.85, 6.05, 0.09, 0.075, FT + 0.90, FT + 1.02, M["white"])
    cone("mixer_jar", 11.85, 6.05, 0.06, 0.075, FT + 1.02, FT + 1.24, M["glass"])
    # the washing machine lives on the utility balcony
    box("washing_machine", 13.2, 13.8, 5.9, 6.5, FT, FT + 0.85, M["white"], bevel=0.015)
    wm = cylinder("washing_machine_door", 13.5, 6.5, 0.2, FT + 0.3, FT + 0.33, M["screen"], verts=32)
    wm.rotation_euler.x = math.pi / 2
    wm.location.z = FT + 0.45
    box("washing_machine_panel", 13.22, 13.78, 6.5, 6.504, FT + 0.72, FT + 0.83, M["steel_brushed"])
    note(13.2, 13.8, 5.9, 6.5)
    box("kitchen_shelf", cn["x1"] - 0.6, cn["x1"] - 0.02, cn["y0"], cn["y0"] + 0.25, FT + 1.55, FT + 1.58, M["walnut"])
    decor("kitchen_shelf_vase", "ceramic_vase_03", cn["x1"] - 0.3, cn["y0"] + 0.13, FT + 1.58, 0.2)
    box("hob", hob["x0"], hob["x1"], hob["y0"], hob["y1"], FT + 0.90, FT + 0.91, M["screen"])
    for k, (dx, dy) in enumerate(((0.2, 0.14), (0.57, 0.14), (0.2, 0.38), (0.57, 0.38))):
        cylinder(f"hob_ring_{k}", hob["x0"] + dx, hob["y0"] + dy, 0.08, FT + 0.91, FT + 0.915, M["black"])
    box("sink", sink["x0"], sink["x1"], sink["y0"], sink["y1"], FT + 0.895, FT + 0.905, M["steel"])
    cylinder("tap", sink["x1"] - 0.02, (sink["y0"] + sink["y1"]) / 2, 0.012, FT + 0.90, FT + 1.22, M["brass"])
    box("tap_spout", sink["x1"] - 0.2, sink["x1"] - 0.02, (sink["y0"] + sink["y1"]) / 2 - 0.01, (sink["y0"] + sink["y1"]) / 2 + 0.01, FT + 1.2, FT + 1.22, M["brass"])
    decor("kitchen_pot", "brass_pot_01", 11.45, 6.15, FT + 0.91, 0.14)
    decor("kitchen_bowl", "wooden_bowl_02", 12.6, 6.7, FT + 0.90, 0.1)
    for k, w in enumerate((0.24, 0.3)):  # chopping boards leaning on the splashback
        o = box(f"kitchen_board_{k}", 11.8 + k * 0.05, 11.8 + k * 0.05 + w, 5.875 + k * 0.02, 5.895 + k * 0.02, FT + 0.90, FT + 1.26 + k * 0.06, M["oak"], bevel=0.004)
        o.rotation_euler.x = -0.08
    for name, c in (("kitchen_tower", (cn["x0"], cn["x0"] + tall, cn["y0"], cn["y1"])), ("kitchen_north", (cn["x0"], cn["x1"], cn["y0"], cn["y1"])),
                    ("kitchen_east", (ce["x0"], ce["x1"], ce["y0"], ce["y1"]))):
        note(*c)
    # the island: a marble waterfall over a fluted walnut front, with a breakfast overhang towards the living room
    box("island_base", isl["x0"] + 0.06, isl["x1"], isl["y0"] + 0.03, isl["y1"] - 0.14, FT + 0.1, FT + 0.86, M["olive_lacquer"])
    box("island_plinth", isl["x0"] + 0.1, isl["x1"], isl["y0"] + 0.07, isl["y1"] - 0.18, FT, FT + 0.1, M["black"])
    slats("island_flutes", isl["x0"] + 0.06, isl["x1"], isl["y1"] - 0.14, isl["y1"] - 0.12, FT + 0.1, FT + 0.86, M["walnut"])
    box("island_top", isl["x0"], isl["x1"], isl["y0"], isl["y1"] + 0.18, FT + 0.86, FT + 0.90, M["marble"], bevel=0.004)
    box("island_waterfall", isl["x0"], isl["x0"] + 0.04, isl["y0"], isl["y1"] + 0.18, FT, FT + 0.86, M["marble"])
    note(isl["x0"], isl["x1"], isl["y0"], isl["y1"] + 0.18)
    for k in range(3):
        x = isl["x0"] + 0.55 + k * 0.8
        stool(f"stool_{k}", x, isl["y1"] + 0.32, "N")
        pendant(f"island_pendant_{k}", x, (isl["y0"] + isl["y1"]) / 2 + 0.08, 1.15, kind="dome", watts=35)
    decor("island_vase", "ceramic_vase_02", isl["x1"] - 0.35, isl["y0"] + 0.3, FT + 0.90, 0.3)

    # the kitchen closes when wanted: two glazed sliders to the dining room stack on the wall beside the sideboard,
    # and a folding glazed screen on the island stacks against the east wall
    closed = b.KITCHEN == "closed"
    head = b.GLAZING_HEAD

    def glazed(name, x0, x1, y0, y1, z0, z1):
        """A black-framed glass leaf; the thin plan side is its thickness."""
        along_x = x1 - x0 > y1 - y0
        f = 0.035
        box(f"{name}_glass", *((x0, x1, (y0 + y1) / 2 - 0.004, (y0 + y1) / 2 + 0.004) if along_x else
                              ((x0 + x1) / 2 - 0.004, (x0 + x1) / 2 + 0.004, y0, y1)), z0 + f, z1 - f, M["glass"])
        box(f"{name}_bottom", x0, x1, y0, y1, z0, z0 + f, M["frame"])
        box(f"{name}_top", x0, x1, y0, y1, z1 - f, z1, M["frame"])
        box(f"{name}_mid", x0, x1, y0, y1, (z0 + z1) / 2 - 0.012, (z0 + z1) / 2 + 0.012, M["frame"])
        for k, (a0, a1, c0, c1) in enumerate((((x0, x0 + f, y0, y1), (x1 - f, x1, y0, y1)) if along_x else
                                              ((x0, x1, y0, y0 + f), (x0, x1, y1 - f, y1)))):
            box(f"{name}_stile_{k}", a0, a1, c0, c1, z0, z1, M["frame"])

    line_y0, line_y1 = 6.8, isl["y0"] + 0.01  # the opening to the dining room, along x 10.19
    box("kitchen_bulkhead_west", 10.0, 10.19, line_y0, line_y1 + 0.05, head, H, M["wall"])
    box("kitchen_bulkhead_south", 10.19, isl["x1"] + 0.02, line_y1 - 0.01, line_y1 + 0.05, head, H, M["wall"])
    box("kitchen_post", 10.02, 10.09, line_y1, line_y1 + 0.05, FT, head, M["frame"])
    glazed("kitchen_sidelight", 10.09, isl["x0"], line_y1 + 0.01, line_y1 + 0.04, FT + 0.01, head)
    box("kitchen_track", 10.02, 10.09, 5.85, line_y1, head - 0.03, head, M["frame"])
    leaf = (line_y1 - line_y0) / 2
    for k, x in enumerate((10.058, 10.022)):
        y = line_y0 + k * leaf if closed else 5.85 + k * 0.02
        glazed(f"kitchen_slider_{k}", x, x + 0.03, y, y + leaf, FT + 0.01, head - 0.03)
    if closed:
        note(10.02, 10.09, line_y0, line_y1)
    folds = 4
    fold = (isl["x1"] - isl["x0"]) / folds
    for k in range(folds):
        if closed:
            glazed(f"kitchen_fold_{k}", isl["x0"] + k * fold, isl["x0"] + (k + 1) * fold, line_y1, line_y1 + 0.03, FT + 0.90, head)
        else:
            x = isl["x1"] - 0.035 * (k + 1)
            glazed(f"kitchen_fold_{k}", x, x + 0.03, line_y1, line_y1 + fold, FT + 0.90, head)

    # ---- passage and bedroom lobby: a gallery wall and a slim console
    picture("passage_art_a", 8.78, 4.264, 1.55, 0.42, 0.56, "N", 5, frame="black")
    picture("passage_art_b", 9.3, 4.264, 1.55, 0.42, 0.56, "N", 6, frame="black")
    credenza("lobby_console", 6.45, 2.8, 0.9, "S", d=0.28, height=0.8)
    picture("lobby_art", 6.45, 2.797, 1.55, 0.6, 0.6, "S", 7)
    decor("lobby_vase", "ceramic_vase_01", 6.2, 2.94, FT + 0.8, 0.32)
    books("lobby_books", 6.68, 2.94, FT + 0.8, n=3)
    rug("passage_runner", 7.3, 9.2, 3.55, 4.1, mat="rug", border="rug_border")

    # ---- master bedroom 1: the bed faces the balcony; clay plaster and boucle behind it, wardrobes in the north-east
    # the south wall steps back 14 cm east of x 2.4: a joinery lining brings the head wall flush
    box("mb1_head_wall", 2.406, 4.4, 3.585, 3.724, FT, H, M["wall"])
    box("mb1_accent_wall", 0.85, 4.4, 3.571, 3.585, FT, H, M["clay"])
    headboard("mb1_headboard", 1.1, 4.2, 3.571, "N", "boucle")
    turn(bed("mb1_bed", 1.75, 3.55, 1.47, 3.50), 2.65, 2.485, "N")
    note(1.71, 3.59, 1.43, 3.50)
    for k, x in enumerate((1.42, 3.88)):
        box(f"mb1_night_{k}", x - 0.24, x + 0.24, 3.10, 3.50, FT + 0.28, FT + 0.50, M["walnut"], bevel=0.004)
        note(x - 0.24, x + 0.24, 3.10, 3.50)
        pendant(f"mb1_pendant_{k}", x, 3.3, 1.75, kind="tube", watts=22)
    books("mb1_books", 1.42, 3.3, FT + 0.50, n=2)
    decor("mb1_vase", "ceramic_vase_04", 3.88, 3.32, FT + 0.50, 0.2)
    # the north window is a seat: a walnut box under the sill, a deep cushion running into the reveal, bolsters
    box("mb1_window_seat", 2.4, 3.93, 0.458, 0.86, FT, FT + 0.40, M["walnut"])
    slats("mb1_window_seat_front", 2.42, 3.91, 0.86, 0.872, FT + 0.06, FT + 0.38, M["walnut"])
    box("mb1_window_seat_pad", 2.41, 3.92, 0.40, 0.87, FT + 0.40, FT + 0.50, M["velvet_clay"], bevel=0.03)
    for k, x in enumerate((2.52, 3.81)):
        o = cushion(f"mb1_window_seat_bolster_{k}", x, 0.62, FT + 0.5, ("boucle", "velvet_olive")[k], size=0.4)
        o.rotation_euler.z = math.pi / 2
    note(2.4, 3.93, 0.458, 0.872)
    rug("mb1_rug", 1.15, 4.15, 1.05, 3.05)
    wardrobe("mb1_wardrobe_north", 4.85, 0.46, 1.46, "S", fluted=True)
    wardrobe("mb1_wardrobe_east", 5.58, 1.47, 0.82, "W")
    model("mb1_chair", "mid_century_lounge_chair", 1.45, 1.2, yaw=135, height=0.95)
    note(1.05, 1.85, 0.8, 1.6)
    floor_lamp("mb1_floor_lamp", 1.05, 0.68, lean_x=0.1, lean_y=0.1)
    plant("mb1_plant", "potted_plant_01", 4.7, 3.45, 1.2)
    curtain("curtain_mb1_north_a", 1.9, 2.38, 0.53, 0.53)
    curtain("curtain_mb1_north_b", 3.95, 4.1, 0.53, 0.53)
    curtain("curtain_mb1_west", 0.9, 0.9, 1.95, 3.1)
    picture("mb1_art", 2.65, 3.571, 1.95, 1.3, 0.5, "N", 8)

    # ---- bedroom 2: indigo and ochre, an oak-battened head wall, a desk by the wardrobe
    box("b2_accent_wall", 1.2, 5.49, 3.813, 3.834, FT, H, M["indigo"])
    slats("b2_wainscot", 1.5, 4.3, 3.834, 3.856, FT, FT + 1.15, M["oak"], pitch=0.06, width=0.04)
    box("b2_wainscot_cap", 1.5, 4.3, 3.834, 3.9, FT + 1.15, FT + 1.17, M["oak"])
    bed("b2_bed", 2.15, 3.65, 3.86, 5.85, throw="waffle", accent="velvet_indigo")
    note(2.11, 3.69, 3.86, 5.89)
    for k, x in enumerate((1.86, 3.94)):
        nightstand(f"b2_night_{k}", x, 3.86, w=0.44)
        pendant(f"b2_pendant_{k}", x, 4.05, 1.75, kind="tube", watts=22)
    decor("b2_vase", "ceramic_vase_03", 1.86, 4.05, FT + 0.50, 0.18)
    wardrobe("b2_wardrobe", 5.49, 5.68, 1.76, "W")
    desk("b2_desk", 4.25, 6.57, 1.1, "N")
    dining_chair("b2_desk_chair", 4.3, 5.72, "S", seat="velvet_indigo")
    table_lamp("b2_desk_lamp", 4.62, 6.36, FT + 0.75, base="brass", watts=18)
    books("b2_desk_books", 3.95, 6.34, FT + 0.75, n=3)
    picture("b2_art", 4.25, 6.572, 1.5, 0.5, 0.65, "N", 9, frame="oak")
    rug("b2_rug", 1.7, 4.1, 4.75, 6.3, mat="rug_indigo", border="rug")
    curtain("curtain_b2_west_a", 1.27, 1.27, 4.0, 4.5)
    curtain("curtain_b2_west_b", 1.27, 1.27, 5.9, 6.4)
    plant("b2_plant", "potted_plant_04", 1.55, 6.25, 0.9)

    # ---- master bedroom 2: sage plaster over oak battens, a lounge chair by the sitout, a dresser facing the bed
    box("mb2_accent_wall", 9.47, 13.64, 0.823, 0.837, FT, H, M["sage"])
    slats("mb2_wainscot", 10.3, 13.6, 0.837, 0.859, FT, FT + 1.2, M["oak"], pitch=0.06, width=0.04)
    box("mb2_wainscot_cap", 10.3, 13.6, 0.837, 0.9, FT + 1.2, FT + 1.22, M["oak"])
    bed("mb2_bed", 11.05, 12.85, 0.86, 2.9, throw="jersey", accent="velvet_olive")
    note(11.01, 12.89, 0.86, 2.94)
    for k, x in enumerate((10.72, 13.18)):
        nightstand(f"mb2_night_{k}", x, 0.86, w=0.46)
        pendant(f"mb2_pendant_{k}", x, 1.05, 1.75, kind="tube", watts=22)
    books("mb2_books", 10.72, 1.06, FT + 0.50, n=2)
    decor("mb2_vase", "ceramic_vase_04", 13.18, 1.06, FT + 0.50, 0.2)
    credenza("mb2_dresser", 12.0, 4.26, 1.6, "N", d=0.42, height=0.74)
    round_mirror("mb2_mirror", 12.0, 4.262, 1.5, 0.4, "N")
    decor("mb2_dresser_vase", "ceramic_vase_02", 12.55, 4.05, FT + 0.74, 0.3)
    books("mb2_dresser_books", 11.5, 4.05, FT + 0.74, n=3)
    model("mb2_chair", "modern_arm_chair_01", 10.1, 1.25, yaw=140)
    note(9.75, 10.45, 0.9, 1.6)
    rug("mb2_rug", 10.5, 13.4, 1.95, 3.6)
    curtain("curtain_mb2_west", 9.55, 9.55, 2.0, 2.35)
    curtain("curtain_mb2_east", 13.58, 13.58, 2.95, 4.2)
    picture("mb2_art", 11.95, 0.837, 1.9, 1.2, 0.45, "S", 10)

    # ---- walk-in wardrobe: a full run on the south wall, open lit shelving on the west
    wardrobe("wic_wardrobe", 9.635, 5.75, 2.13, "N", d=0.6, fluted=True)
    box("wic_shelves_back", 8.57, 8.59, 4.36, 5.14, FT, FT + 2.6, M["walnut"])
    for k, z in enumerate((0.1, 0.5, 0.9, 1.3, 1.7, 2.1, 2.58)):
        box(f"wic_shelf_{k}", 8.59, 8.95, 4.37, 5.13, FT + z, FT + z + 0.025, M["walnut"])
        if 0 < k < 6:
            box(f"wic_shelf_glow_{k}", 8.60, 8.615, 4.4, 5.1, FT + z - 0.01, FT + z, M["glow"])
    note(8.57, 8.95, 4.36, 5.14)
    decor("wic_basket", "wicker_basket_01", 8.77, 4.75, FT + 0.125, 0.18)
    books("wic_folded", 8.77, 4.6, FT + 0.925, n=4)
    books("wic_folded_b", 8.77, 4.95, FT + 1.325, n=5)
    decor("wic_vase", "ceramic_vase_03", 8.77, 4.7, FT + 1.725, 0.2)
    box("wic_mirror", 10.69, 10.7, 5.16, 5.58, FT + 0.1, FT + 2.1, M["mirror"])

    # ---- bathrooms: terrazzo floors, sage zellige in the showers, floating walnut vanities, brass fittings
    vanity("t1_vanity", 7.05, 2.38, "W", w=0.6)
    wc("t1_wc", 7.05, 1.78, "W")
    shower("t1_shower", 5.68, 7.05, 0.71, 1.42, screens=[(5.68, 6.45, 1.42, 1.43)], head=(6.36, 1.02),
           tiled=[(5.68, 7.05, 0.71, 0.722), (5.68, 5.692, 0.722, 1.42), (7.038, 7.05, 0.722, 1.42)])
    vanity("t2_vanity", 5.61, 5.2, "E", w=0.6)
    wc("t2_wc", 6.83, 6.57, "N")
    shower("t2_shower", 5.61, 6.4, 5.62, 6.57, screens=[(5.61, 6.4, 5.62, 5.63)], head=(6.0, 6.1),
           tiled=[(5.61, 6.4, 6.558, 6.57), (5.61, 5.622, 5.63, 6.558)])
    vanity("t3_vanity", 11.4, 5.75, "N", w=0.9)
    wc("t3_wc", 12.16, 5.75, "N")
    shower("t3_shower", 12.48, 13.21, 4.36, 5.75, screens=[(12.48, 12.49, 4.86, 5.75)], head=(12.85, 5.05),
           tiled=[(13.198, 13.21, 4.36, 5.75), (12.49, 13.198, 4.36, 4.372), (12.49, 13.198, 5.738, 5.75)])
    vanity("tt_vanity", 7.03, 17.3, "E", w=0.6)
    wc("tt_wc", 7.64, 18.85, "N")

    # ---- sitout: two easy chairs, a lantern and pots on the deck
    model("sitout_chair_a", "modern_arm_chair_01", 7.75, 1.75, yaw=160)
    model("sitout_chair_b", "modern_arm_chair_01", 8.75, 1.75, yaw=200)
    note(7.4, 8.1, 1.4, 2.1)
    note(8.4, 9.1, 1.4, 2.1)
    round_table("sitout_table", 8.25, 1.35, 0.22, 0.45, top="oak", base="black")
    decor("sitout_lantern", "wooden_lantern_01", 8.25, 1.35, FT + 0.45, 0.3)
    decor("sitout_pot", "planter_pot_clay", 7.42, 0.9, FT, 0.4)
    plant("sitout_plant", "potted_plant_01", 7.42, 0.9, 1.1, z=FT + 0.2)
    plant("sitout_plant_b", "potted_plant_04", 9.05, 0.9, 0.9)
    rug("sitout_rug", 7.35, 9.15, 1.15, 2.6, mat="outdoor", border="rug")

    # ------------------------------------------------------------ the terrace
    b.STAGE[0] = "terrace"
    PG = b.PLAN["pergola"]
    for k, x in enumerate((PG["x0"] + 0.06, PG["x1"] - 0.06)):
        box(f"pergola_post_{k}", x - 0.06, x + 0.06, PG["y1"] - 0.12, PG["y1"], FT, 2.55, M["black"])
    box("pergola_beam", PG["x0"], PG["x1"], PG["y1"] - 0.12, PG["y1"], 2.55, 2.70, M["black"])
    n_slats = int((PG["x1"] - PG["x0"]) / 0.3)
    for k in range(n_slats + 1):
        x = PG["x0"] + k * (PG["x1"] - PG["x0"]) / n_slats
        box(f"pergola_slat_{k:02d}", x - 0.02, x + 0.02, PG["y0"], PG["y1"] + 0.15, 2.70, 2.82, M["walnut"])
    planters = [(13.05, 18.5, 13.45, 21.9), (10.3, 22.75, 13.0, 23.2), (7.15, 19.3, 7.55, 22.4)]
    species = ["potted_plant_02", "potted_plant_01", "potted_plant_04"]
    count = 0
    for n, (x0, y0, x1, y1) in enumerate(planters):
        box(f"planter_{n}", x0, x1, y0, y1, FT, FT + 0.5, M["planter"], bevel=0.01)
        box(f"planter_soil_{n}", x0 + 0.04, x1 - 0.04, y0 + 0.04, y1 - 0.04, FT + 0.44, FT + 0.47, M["soil"])
        note(x0, x1, y0, y1)
        long_x = x1 - x0 > y1 - y0
        span = (x1 - x0) if long_x else (y1 - y0)
        for k in range(int(span / 0.75)):
            d = 0.4 + k * 0.75
            px, py = (x0 + d, (y0 + y1) / 2) if long_x else ((x0 + x1) / 2, y0 + d)
            model(f"plant_{n}_{k}", species[count % 3], px, py, z=FT + 0.2, yaw=count * 67, height=0.7 + 0.2 * (count % 3))
            count += 1
    # the lounge: a deep outdoor sofa against the east parapet, two easy chairs and a fire bowl
    sofa("terrace_sofa", 13.4, 16.75, 2.4, 0.9, "W", mat="outdoor", cushions=("velvet_olive", "rug_border", "velvet_olive"))
    model("terrace_chair_a", "modern_arm_chair_01", 10.9, 16.25, yaw=95)
    model("terrace_chair_b", "modern_arm_chair_01", 10.9, 17.25, yaw=85)
    note(10.55, 11.25, 15.9, 16.6)
    note(10.55, 11.25, 16.9, 17.6)
    box("terrace_rug", 10.6, 12.6, 15.75, 17.75, FT, FT + 0.012, M["rug"])
    cylinder("fire_table", 11.8, 16.75, 0.45, FT, FT + 0.34, M["planter"], verts=48)
    decor("fire_pit", "stone_fire_pit", 11.8, 16.75, FT + 0.3, 0.12)
    ball("fire_glow", 11.8, 16.75, FT + 0.37, 0.16, M["glow"], squash=0.3)
    lamp_light("fire_light", 11.8, 16.75, FT + 0.6, 60, radius=0.15)
    note(11.35, 12.25, 16.3, 17.2)
    model("terrace_table_set", "outdoor_table_chair_set_01", 10.2, 20.6, yaw=20)
    note(9.3, 11.1, 19.7, 21.5)
    # a bar counter on the toilet block, lanterns and a line of festoon lights off the pergola
    box("bar_base", 8.36, 8.8, 17.6, 18.85, FT, FT + 1.0, M["walnut"])
    slats("bar_flutes", 8.8, 8.815, 17.6, 18.85, FT, FT + 1.0, M["walnut"])
    box("bar_top", 8.36, 8.95, 17.56, 18.89, FT + 1.0, FT + 1.04, M["marble"], bevel=0.004)
    note(8.36, 8.95, 17.56, 18.89)
    for k, y in enumerate((17.9, 18.55)):
        stool(f"bar_stool_{k}", 9.15, y, "W", height=0.74)
    for k, (x, y) in enumerate(((8.6, 15.2), (12.7, 15.2), (13.2, 18.35))):
        decor(f"terrace_lantern_{k}", "wooden_lantern_01", x, y, FT, 0.45)
        lamp_light(f"terrace_lantern_light_{k}", x, y, FT + 0.25, 12, radius=0.05)
    pole = (13.3, 21.95)
    cylinder("festoon_pole", *pole, 0.025, FT, 2.75, M["black"], verts=12)
    for a, c in (((PG["x0"] + 0.1, PG["y1"]), pole), ((PG["x1"] - 0.1, PG["y1"]), (9.9, 22.4))):
        if c != pole:
            cylinder("festoon_pole_b", *c, 0.025, FT, 2.75, M["black"], verts=12)
        n = 14
        for k in range(n + 1):
            t = k / n
            x, y = a[0] + (c[0] - a[0]) * t, a[1] + (c[1] - a[1]) * t
            z = 2.7 - 0.5 * math.sin(math.pi * t)
            ball(f"festoon_{a[0]:.0f}_{k}", x, y, z, 0.035, M["glow"])
            if k % 3 == 1:
                lamp_light(f"festoon_light_{a[0]:.0f}_{k}", x, y, z - 0.06, 14, radius=0.035)

    # ------------------------------------------------------------ ceilings and room lights (interior shots only)
    b.STAGE[0] = "ceiling"
    box("ceiling", b.FX0, b.FX1, b.FY0, 14.79, H, H + 0.15, M["wall"], coll=b.INTERIOR)
    tray("living", 8.2, 12.2, 10.3, 13.9, [(x, y) for x in (9.0, 10.2, 11.4) for y in (11.0, 12.1, 13.2)])
    tray("mb1", 1.5, 4.9, 1.1, 3.1, [(2.1, 1.6), (3.2, 1.6), (4.3, 1.6), (2.1, 2.6), (3.2, 2.6), (4.3, 2.6)])
    tray("mb2", 10.2, 13.0, 1.5, 3.6, [(10.9, 2.0), (12.3, 2.0), (10.9, 3.1), (12.3, 3.1)])
    tray("b2", 1.9, 4.8, 4.4, 6.0, [(2.6, 4.8), (4.1, 4.8), (2.6, 5.6), (4.1, 5.6)])
    lit = {"living", "m_bedroom_1", "m_bedroom_2", "bedroom_2", "terrace", "west_block"}
    for r in b.PLAN["rooms"]:
        if r.get("open") or r["name"] in lit or (r["x1"] - r["x0"]) * (r["y1"] - r["y0"]) < 1.2:
            continue
        grid_lights(r["name"], r["x0"], r["x1"], r["y0"], r["y1"], pitch=1.7 if r["floor"] == "tile" else 2.0)
    for k, (x, y) in enumerate(((3.9, 9.2), (5.6, 9.2), (8.1, 9.3), (9.6, 9.6), (12.4, 10.0), (12.4, 14.2))):
        downlight(f"extra_{k}", x, y)  # the way to the main door, the foyer and the edges of the living room


def rotated(x, y, u, v, face):
    """The plan point u to the right and v in front of (x, y) for a piece facing a compass bearing."""
    a = math.radians(180 - FACE.get(face, face))
    return x + math.cos(a) * u + math.sin(a) * v, y - math.sin(a) * u + math.cos(a) * v


def fabric(b, name, colour, nap=0.3):
    """A plain woven or looped cloth: matt, with a fine noise bump for the pile."""
    m = b.principled(name, colour, 1.0)
    N, L = m.node_tree.nodes, m.node_tree.links
    geo = N.new("ShaderNodeNewGeometry")
    noise = N.new("ShaderNodeTexNoise")
    noise.inputs["Scale"].default_value = 260.0
    bump = N.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = nap
    bump.inputs["Distance"].default_value = 0.004
    L.new(geo.outputs["Position"], noise.inputs["Vector"])
    L.new(noise.outputs["Fac"], bump.inputs["Height"])
    L.new(bump.outputs["Normal"], N["Principled BSDF"].inputs["Normal"])
    return m


def sheer_material(b):
    """Sheer linen: mostly diffuse, letting some light and view through."""
    m = b.node_material("sheer_linen")
    N, L = m.node_tree.nodes, m.node_tree.links
    N.remove(N["Principled BSDF"])
    diffuse = N.new("ShaderNodeBsdfDiffuse")
    diffuse.inputs["Color"].default_value = (*rgb("ivory"), 1)
    through = N.new("ShaderNodeBsdfTranslucent")
    through.inputs["Color"].default_value = (*rgb("ivory"), 1)
    clear = N.new("ShaderNodeBsdfTransparent")
    cloth = N.new("ShaderNodeMixShader")
    cloth.inputs[0].default_value = 0.5
    L.new(diffuse.outputs[0], cloth.inputs[1])
    L.new(through.outputs[0], cloth.inputs[2])
    mix = N.new("ShaderNodeMixShader")
    mix.inputs[0].default_value = 0.22
    L.new(cloth.outputs[0], mix.inputs[1])
    L.new(clear.outputs[0], mix.inputs[2])
    L.new(mix.outputs[0], N["Material Output"].inputs["Surface"])
    return m


# ---------------------------------------------------------------- art
ART_INKS = ["clay", "sage", "olive", "indigo", "ochre", "charcoal", "sand"]


def art_file(b, n):
    """Paint print n (abstract arches, blocks and suns in the scheme's colours) into the asset folder once."""
    path = os.path.join(b.ASSET_DIR, "art", f"print_{n:02d}.png")
    if os.path.exists(path):
        return path
    from PIL import Image, ImageDraw

    os.makedirs(os.path.dirname(path), exist_ok=True)
    rnd = random.Random(n * 7919 + 3)
    size = 900
    im = Image.new("RGB", (size, size), PALETTE["ivory"])
    d = ImageDraw.Draw(im)
    inks = rnd.sample(ART_INKS, 4)
    style = n % 3
    if style == 0:  # nested arches under a sun
        cx = size * rnd.uniform(0.4, 0.6)
        for k, r in enumerate((0.42, 0.33, 0.24, 0.15)):
            R = size * r
            d.pieslice([cx - R, size * 0.9 - R, cx + R, size * 0.9 + R], 180, 360, fill=PALETTE[inks[k % 4]])
        s = size * 0.08
        sx, sy = size * rnd.uniform(0.15, 0.85), size * 0.2
        d.ellipse([sx - s, sy - s, sx + s, sy + s], fill=PALETTE[inks[3]])
    elif style == 1:  # stacked blocks
        y = size * 0.12
        for k in range(4):
            h = size * rnd.uniform(0.13, 0.24)
            x0 = size * rnd.uniform(0.1, 0.3)
            d.rounded_rectangle([x0, y, x0 + size * rnd.uniform(0.45, 0.6), y + h], radius=size * 0.03, fill=PALETTE[inks[k]])
            y += h * 0.82
    else:  # a horizon of bands with a low sun
        y = size * 0.45
        s = size * 0.16
        d.ellipse([size * 0.5 - s, y - s * 1.2, size * 0.5 + s, y + s * 0.8], fill=PALETTE[inks[0]])
        for k in range(4):
            d.rectangle([0, y, size, size], fill=PALETTE[inks[(k + 1) % 4]])
            y += size * rnd.uniform(0.09, 0.17)
    m = int(size * 0.08)  # a mount around the print
    framed = Image.new("RGB", (size + 2 * m, size + 2 * m), "#F6F2EA")
    framed.paste(im, (m, m))
    framed.save(path)
    return path


def art_material(b, n):
    name = f"print_{n:02d}"
    if name in bpy.data.materials:
        return bpy.data.materials[name]
    m = b.node_material(name)
    N, L = m.node_tree.nodes, m.node_tree.links
    coords = N.new("ShaderNodeTexCoord")
    split = N.new("ShaderNodeSeparateXYZ")
    join = N.new("ShaderNodeCombineXYZ")
    L.new(coords.outputs["Generated"], split.inputs[0])
    L.new(split.outputs["X"], join.inputs["X"])
    L.new(split.outputs["Z"], join.inputs["Y"])
    tex = N.new("ShaderNodeTexImage")
    tex.image = bpy.data.images.load(art_file(b, n), check_existing=True)
    tex.extension = "EXTEND"
    L.new(join.outputs[0], tex.inputs["Vector"])
    L.new(tex.outputs["Color"], N["Principled BSDF"].inputs["Base Color"])
    N["Principled BSDF"].inputs["Roughness"].default_value = 0.6
    return m
