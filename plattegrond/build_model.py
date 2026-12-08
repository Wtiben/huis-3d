"""Bouwt het 3D-model van de benedenverdieping en exporteert het naar huis.glb (voor three.js) en huis.blend.

Draait blender_import.py (wanden, vloeren, trap uit plattegrond.json) en zet daar de huidige inrichting in:
keukenblok, tegels, afzuigkap, deuren met kozijnen, ramen met glas, radiatoren, cv-ketel, toilet en een plafond.

Gebruik (headless):
  "C:\\Program Files\\Blender Foundation\\Blender 5.3\\blender.exe" -b --factory-startup --python build_model.py
Of in Blender: Scripting > open dit bestand > Run Script.
Maten in cm in plattegrond-coordinaten (x = oost, y = naar de tuin, z = omhoog); 1 Blender-eenheid = 1 m.
"""
import json
import math
import os
import runpy

import bpy

HERE = os.path.dirname(os.path.abspath(__file__)) if "__file__" in dir() else r"C:\Projects\huis-mama\plattegrond"
g = runpy.run_path(os.path.join(HERE, "blender_import.py"))
plan, col, S, material = g["plan"], g["col"], g["S"], g["material"]


def mat(name, rgba, rough=0.6, metal=0.0, alpha=1.0):
    m = material(name, rgba)
    bsdf = m.node_tree.nodes.get("Principled BSDF")
    bsdf.inputs["Roughness"].default_value = rough
    bsdf.inputs["Metallic"].default_value = metal
    if alpha < 1:
        bsdf.inputs["Alpha"].default_value = alpha
        for attr, val in (("surface_render_method", "BLENDED"), ("blend_method", "BLEND")):
            if hasattr(m, attr):
                try:
                    setattr(m, attr, val)
                except Exception:
                    pass
    return m


M = {
    "kast": mat("Keukenkast antraciet", (0.17, 0.18, 0.2, 1), 0.5),
    "front": mat("Keukenfront", (0.22, 0.23, 0.25, 1), 0.45),
    "blad": mat("Aanrechtblad", (0.04, 0.04, 0.045, 1), 0.3),
    "rvs": mat("RVS", (0.75, 0.75, 0.77, 1), 0.25, 1.0),
    "tegel": mat("Tegels wit", (0.97, 0.97, 0.96, 1), 0.15),
    "wit": mat("Wit", (0.95, 0.95, 0.94, 1), 0.5),
    "kozijn": mat("Kozijn creme", (0.9, 0.86, 0.74, 1), 0.4),
    "deur": mat("Binnendeur", (0.93, 0.93, 0.9, 1), 0.4),
    # garden doors, back door and their frames: dark fir green (photos read ~RGB 22-26-31, underexposed)
    "antraciet": mat("Kozijn donkergroen", (0.019, 0.035, 0.026, 1), 0.35),
    "trap": mat("Trap wit gelakt", (0.86, 0.85, 0.8, 1), 0.3),
    "dorpel": mat("Dorpel steen", (0.42, 0.42, 0.4, 1), 0.7),
    "leuning": mat("Leuning creme", (0.8, 0.72, 0.52, 1), 0.3),
    "voordeur": mat("Voordeur bruin", (0.25, 0.11, 0.08, 1), 0.4),
    "glas": mat("Glas", (0.75, 0.85, 0.9, 1), 0.05, 0.0, alpha=0.25),
    "rood": mat("Expansievat rood", (0.6, 0.08, 0.05, 1), 0.4),
    "plafond": mat("Plafond", (0.97, 0.97, 0.97, 1), 0.8),
    "baksteen": mat("Baksteen", (0.55, 0.25, 0.18, 1), 0.9),
    "plint": mat("Plint", (0.93, 0.92, 0.88, 1), 0.4),
    "radiator": mat("Radiator", (0.94, 0.94, 0.92, 1), 0.28),
    "chroom": mat("Chroom", (0.9, 0.9, 0.92, 1), 0.12, 1.0),
    "beslag": mat("Deurbeslag aluminium", (0.78, 0.78, 0.8, 1), 0.3, 1.0),
    "donker": mat("Donker", (0.03, 0.03, 0.03, 1), 0.5),
}

import sys  # noqa: E402

sys.path.insert(0, HERE)
import detail  # noqa: E402


def obox(name, cx, cy, ux, uy, along, across, z0, z1, m):
    """Box centred on plan point (cx, cy), long side along plan direction (ux, uy)."""
    return g["box"](name, cx * S, -cy * S, (z0 + z1) / 2 * S, along * S, across * S, (z1 - z0) * S,
                    rot_z=-math.atan2(uy, ux), mat=m)


def abox(name, x0, y0, x1, y1, z0, z1, m):
    """Axis-aligned box from plan corners."""
    return obox(name, (x0 + x1) / 2, (y0 + y1) / 2, 1, 0, x1 - x0, y1 - y0, z0, z1, m)


def cyl(name, cx, cy, r, z0, z1, m, sx=1.0, sy=1.0):
    bpy.ops.mesh.primitive_cylinder_add(vertices=32, radius=r * S, depth=(z1 - z0) * S,
                                        location=(cx * S, -cy * S, (z0 + z1) / 2 * S))
    ob = bpy.context.active_object
    ob.name = name
    ob.scale = (sx, sy, 1)
    ob.data.materials.append(m)
    for c in ob.users_collection:
        c.objects.unlink(ob)
    col.objects.link(ob)
    return ob


# ---------------------------------------------------------------- apply the wall booleans, drop the cutters
dg = bpy.context.evaluated_depsgraph_get()
cutters = set()
for ob in list(col.objects):
    bools = [m for m in ob.modifiers if m.type == "BOOLEAN"]
    if not bools:
        continue
    cutters.update(m.object for m in bools)
    new = bpy.data.meshes.new_from_object(ob.evaluated_get(dg))
    old = ob.data
    ob.modifiers.clear()
    ob.data = new
    bpy.data.meshes.remove(old)
for c in cutters:
    bpy.data.objects.remove(c, do_unlink=True)

# ---------------------------------------------------------------- doors, windows and frames from the plan
EXTERIOR = {"voorgevel", "achtergevel", "aanbouw-zijgevel"}


def glazed_leaf(name, cx, cy, ux, uy, width, height, m_frame, glass_from, bars, across=5):
    """Door leaf with a glass panel from glass_from up to height-12, horizontal glazing bars. Returns its objects."""
    side = 11
    obs = [obox(name + " onder", cx, cy, ux, uy, width, across, 0, glass_from, m_frame),
           obox(name + " boven", cx, cy, ux, uy, width, across, height - 12, height, m_frame)]
    for sgn in (-1, 1):
        off = sgn * (width / 2 - side / 2)
        obs.append(obox(name + " stijl", cx + ux * off, cy + uy * off, ux, uy, side, across, glass_from,
                        height - 12, m_frame))
    obs.append(obox(name + " glas", cx, cy, ux, uy, width - 2 * side, 1, glass_from, height - 12, M["glas"]))
    for i in range(1, bars + 1):
        z = glass_from + i * (height - 12 - glass_from) / (bars + 1)
        obs.append(obox(name + " roede", cx, cy, ux, uy, width - 2 * side, across - 1, z - 1.5, z + 1.5, m_frame))
    return obs


for w in plan["walls"]:
    if w.get("svgOnly"):
        continue
    (ax, ay), (bx, by) = w["from"], w["to"]
    L = math.hypot(bx - ax, by - ay)
    ux, uy = (bx - ax) / L, (by - ay) / L
    nx, ny = -uy, ux
    t = w["thickness"]
    base = ax if abs(ux) > abs(uy) else ay
    for o in w.get("openings", []):
        ext = w["id"] in EXTERIOR and not o.get("interior")
        os_ = o["at"] - base
        wd, h = o["width"], o["height"]
        p0x, p0y = ax + ux * os_, ay + uy * os_
        cx, cy = p0x + ux * wd / 2, p0y + uy * wd / 2
        label = o.get("label", o["type"])
        if o["type"] == "passage":
            continue
        if o["type"] == "window":
            sill = o.get("sill", 0)
            fm = M["wit"]
            fw = 6
            for sgn in (-1, 1):
                off = sgn * (wd / 2 - fw / 2)
                obox(label + " kozijn", cx + ux * off, cy + uy * off, ux, uy, fw, 10, sill, sill + h, fm)
            obox(label + " kozijn", cx, cy, ux, uy, wd, 10, sill, sill + fw, fm)
            obox(label + " kozijn", cx, cy, ux, uy, wd, 10, sill + h - fw, sill + h, fm)
            obox(label + " glas", cx, cy, ux, uy, wd - 2 * fw, 1, sill + fw, sill + h - fw, M["glas"])
            if wd > 120:  # front window: centre post and transom
                obox(label + " tussenstijl", cx, cy, ux, uy, 6, 9, sill, sill + h, fm)
                obox(label + " kalf", cx, cy, ux, uy, wd, 9, sill + h * 0.72, sill + h * 0.72 + 5, fm)
            obox(label + " vensterbank", cx + nx * (t / 2 + 4), cy + ny * (t / 2 + 4), ux, uy, wd + 10, 14,
                 sill - 3, sill, fm) if w["id"] == "voorgevel" else None
            continue
        # door
        if not ext:
            # interior door: profiled frame with stops, leaf standing open 90 degrees into the +n side,
            # three hinges and lever handles on both faces
            # optional per opening: "hinge": "end" (hinges at the far end), "leafAt": "-n" (leaf set into the
            # frame from the -n side, 3 cm back from that face, while it still opens towards +n)
            leaf_face = -t / 2 + 3 + 4 if o.get("leafAt") == "-n" else None
            detail.interior_door(label, (p0x, p0y), (ux, uy), (nx, ny), wd, h, t, col,
                                 M["kozijn"], M["deur"], M["beslag"], M["donker"],
                                 hinge_end=o.get("hinge") == "end", leaf_face=leaf_face)
            continue
        fw = 5
        fm = M["antraciet"] if w["id"] != "voorgevel" else M["kozijn"]
        for sgn in (-1, 1):
            off = sgn * (wd / 2 - fw / 2)
            obox(label + " kozijn", cx + ux * off, cy + uy * off, ux, uy, fw, t + 2, 0, h, fm)
        obox(label + " kozijn", cx, cy, ux, uy, wd, t + 2, h - fw, h, fm)
        leaf_h = min(h - fw, 211)
        inner = wd - 2 * fw
        # Leaves (and transom glass) sit near the inside face of the wall, so a closed door shows no outside
        # floor in the reveal; the outer part of the reveal gets a stone sill.
        sx, sy = (nx, ny) if w["id"] == "voorgevel" else (-nx, -ny)   # towards the inside of the house
        d_in = t / 2 - 3.5
        cx, cy = cx + sx * d_in, cy + sy * d_in
        a_, b_ = d_in - 2.5, -t / 2                                   # sill from the leaf's outer face outwards
        obox(label + " dorpel", cx - sx * d_in + sx * (a_ + b_) / 2, cy - sy * d_in + sy * (a_ + b_) / 2, ux, uy,
             wd, a_ - b_, -2, 1.5, M["dorpel"])
        if h - fw - leaf_h > 12:  # transom window above the door
            obox(label + " bovenlicht kozijn", cx - sx * d_in, cy - sy * d_in, ux, uy, wd, t + 2, leaf_h, leaf_h + 5, fm)
            obox(label + " bovenlicht", cx, cy, ux, uy, inner, 1, leaf_h + 5, h - fw, M["glas"])
            if wd > 120:
                obox(label + " bovenlicht stijl", cx, cy, ux, uy, 5, 6, leaf_h + 5, h - fw, fm)
        # Exterior leaves are closed; every part of a leaf (and its handle) is tagged so the viewer swings it
        # around its hinge. They open towards +n: the front door inwards, garden and back door outwards.
        lever = lambda hx_, hy_: detail.exterior_lever(label + " beslag", hx_, hy_, (ux, uy), (nx, ny), 105, -1, 5,
                                                       col, M["beslag"], M["donker"])
        hinge_lo = (p0x + ux * fw + sx * d_in + nx * 2.5, p0y + uy * fw + sy * d_in + ny * 2.5)
        if w["id"] == "voorgevel":
            obs = [obox(label + " blad", cx, cy, ux, uy, inner, 5, 0, leaf_h, M["voordeur"]),
                   obox(label + " ruitje", cx, cy, ux, uy, 22, 5.4, 135, 175, M["glas"]),
                   lever(cx + ux * (inner / 2 - 7), cy + uy * (inner / 2 - 7))]
            detail.tag(obs, label, hinge_lo, (ux, uy), (nx, ny))
        elif wd > 120:  # double garden doors, handle on the meeting edge of the left leaf
            half = inner / 2
            hinge_hi = (p0x + ux * (wd - fw) + sx * d_in + nx * 2.5, p0y + uy * (wd - fw) + sy * d_in + ny * 2.5)
            for sgn in (-1, 1):
                lx, ly = cx + ux * sgn * half / 2, cy + uy * sgn * half / 2
                side = " links" if sgn < 0 else " rechts"
                obs = glazed_leaf(label + side, lx, ly, ux, uy, half, leaf_h, M["antraciet"], 45, 4)
                if sgn < 0:
                    obs.append(lever(cx - ux * 6, cy - uy * 6))
                    detail.tag(obs, label + side, hinge_lo, (ux, uy), (nx, ny))
                else:
                    detail.tag(obs, label + side, hinge_hi, (-ux, -uy), (nx, ny))
        else:
            obs = glazed_leaf(label, cx, cy, ux, uy, inner, leaf_h, M["antraciet"], 105, 3)
            obs.append(lever(cx + ux * (inner / 2 - 7), cy + uy * (inner / 2 - 7)))
            detail.tag(obs, label, hinge_lo, (ux, uy), (nx, ny))

# ---------------------------------------------------------------- staircase with side panel, cellar door, handrail
for s in plan.get("stairs", []):
    if s.get("detailed"):
        detail.staircase(s, plan.get("wallHeight", 260), col, M["trap"], M["leuning"], M["kozijn"], M["deur"],
                         M["beslag"], M["donker"])

# ---------------------------------------------------------------- boxing above the hood (house, photo 20261205_143237)
KX = 440
abox("koof boven kap", KX - 35, 710, KX, 802, 220, plan.get("wallHeight", 260), M["wit"])

# ---------------------------------------------------------------- radiators from the plan
def wall_side(rect):
    """Which side of a thin fixture rect touches a wall face: '-x', '+x', '-y' or '+y'."""
    x0, y0, x1, y1 = rect
    thin_y = (y1 - y0) < (x1 - x0)
    best = None
    for w in plan["walls"]:
        (ax, ay), (bx, by) = w["from"], w["to"]
        horizontal = abs(by - ay) < 1e-6
        if horizontal != thin_y:
            continue
        pos, half = (ay if horizontal else ax), w["thickness"] / 2
        for face, side_lo, side_hi in ((pos + half, "-y" if thin_y else "-x", None), (pos - half, None, "+y" if thin_y else "+x")):
            edge = y0 if thin_y else x0
            if side_lo and abs(face - edge) < 3:
                best = side_lo
            edge = y1 if thin_y else x1
            if side_hi and abs(face - edge) < 3:
                best = side_hi
    return best or ("-y" if thin_y else "-x")


for i, f in enumerate(f for f in plan["fixtures"] if f["name"] == "radiator"):
    low = f["rect"][1] < 20  # under the front window
    detail.radiator(f"radiator {i + 1}", f["rect"], 12 if low else 15, 47 if low else 70, wall_side(f["rect"]), col,
                    M["radiator"], M["chroom"], M["wit"])

# ---------------------------------------------------------------- utility area: boiler, WC
# The old rear facade (kitchen/extension wall) is bare brick on the extension side (photo 20261205_144724).
# Boiler hangs right next to the kitchen door, expansion vessel between boiler and the party wall.
WH = plan.get("wallHeight", 260)
kdoor = next(o for o in next(w for w in plan["walls"] if w["id"] == "achtergevel")["openings"]
             if o["label"] == "deur naar bijkeuken")
BY = 965  # extension side of the old rear facade
abox("baksteen oude achtergevel", 212, BY, kdoor["at"], BY + 1, 0, WH, M["baksteen"])
abox("baksteen oude achtergevel", kdoor["at"] + kdoor["width"], BY, KX, BY + 1, 0, WH, M["baksteen"])
abox("baksteen boven keukendeur", kdoor["at"], BY, kdoor["at"] + kdoor["width"], BY + 1, kdoor["height"], WH,
     M["baksteen"])
KE = kdoor["at"] + kdoor["width"]  # east edge of the kitchen door opening; the boiler hangs just past it
abox("cv-ketel", KE + 9, BY + 1, KE + 54, BY + 34, 140, 215, M["wit"])
abox("cv-ketel display", KE + 24, BY + 34, KE + 39, BY + 34.5, 160, 168, M["donker"])
cyl("expansievat", KE + 73, BY + 16, 13, 120, 158, M["rood"])
abox("cv rookgasafvoer", KE + 27, BY + 12, KE + 36, BY + 22, 215, WH, M["wit"])

# toilet against the east wall of the WC (x 310..440, y 1113..1215)
abox("toilet reservoir", KX - 18, 1146, KX, 1184, 40, 82, M["wit"])
cyl("toilet pot", KX - 40, 1165, 18, 0, 40, M["wit"], sx=1.3, sy=1.0)
abox("toilet bril", KX - 62, 1149, KX - 18, 1181, 40, 42, M["wit"])

# ---------------------------------------------------------------- skirting boards along walls (not in openings)
def wall_cover(horizontal, line, lo, hi):
    """Intervals of [lo, hi] along a room edge that are backed by a wall, minus its openings."""
    out = []
    for w in plan["walls"]:
        (ax, ay), (bx, by) = w["from"], w["to"]
        if horizontal != (abs(by - ay) < 1e-6) or (not horizontal and abs(bx - ax) > 1e-6):
            continue
        pos = ay if horizontal else ax
        if abs(pos - line) > w["thickness"] / 2 + 1:
            continue
        a, b = sorted((ax, bx) if horizontal else (ay, by))
        segs = [(max(a, lo), min(b, hi))]
        for o in w.get("openings", []):
            if o.get("sill", 0) > 0:
                continue
            o0, o1 = o["at"], o["at"] + o["width"]
            segs = [s for (s0, s1) in segs for s in ((s0, min(s1, o0)), (max(s0, o1), s1))]
        out += [s for s in segs if s[1] - s[0] > 2]
    return out


for r in plan["rooms"]:
    if r.get("floor") != "laminaat" or r.get("name") == "Keuken" or r.get("threshold"):  # no skirting in the tiled kitchen or under doorways
        continue
    x0, y0, x1, y1 = r["rect"]
    for y, inward in ((y0, 1), (y1, -1)):
        for s0, s1 in wall_cover(True, y, x0, x1):
            abox("plint", s0, y + (0 if inward > 0 else -1.5), s1, y + (1.5 if inward > 0 else 0), 0, 7, M["plint"])
    for x, inward in ((x0, 1), (x1, -1)):
        for s0, s1 in wall_cover(False, x, y0, y1):
            abox("plint", x + (0 if inward > 0 else -1.5), s0, x + (1.5 if inward > 0 else 0), s1, 0, 7, M["plint"])

# skirting along walls that ask for it (e.g. the diagonal corner), on their room side (-n)
for w in plan["walls"]:
    if not w.get("skirting"):
        continue
    (ax, ay), (bx, by) = w["from"], w["to"]
    L = math.hypot(bx - ax, by - ay)
    ux, uy = (bx - ax) / L, (by - ay) / L
    nx, ny = -uy, ux
    off = w["thickness"] / 2 + 0.75
    obox("plint", (ax + bx) / 2 - nx * off, (ay + by) / 2 - ny * off, ux, uy, L - 3, 1.5, 0, 7, M["plint"])

# ---------------------------------------------------------------- downloaded models (assets/models/<id>.glb)
# plan["assets"]: [{ "asset": "<id>", "at": [x, y, z], "facing": "-x", "size": {"h": 30}, "anchor": "bottom",
#                    "rotate": 0, "hide": ["<object name>", ...] }]
#   at       plan cm; z is the height of the anchor point
#   facing   direction the model's front looks to in the plan ("+x", "-x", "+y", "-y" or degrees); glTF models
#            usually face their +Z, which is taken as their front
#   size     target size in cm: w (across the front), d (depth), h (height); with several the smallest fit wins,
#            unless "stretch": true, which scales each given axis to its own size
#   anchor   "bottom" (bottom centre at `at`), "top" (top centre: a sink hanging in the counter), "back" (centre of
#            the back face) or "back-bottom" (bottom of the back face: wall mounted things hung at a height)
#   rotate   extra degrees around the vertical, for models whose front is not their +Z
#   hide     names of objects built here that this model replaces (e.g. the simple tap)
ASSET_DIR = os.path.join(os.path.dirname(HERE), "assets", "models")


def place_asset(spec):
    path = os.path.join(ASSET_DIR, spec["asset"] + ".glb")
    if not os.path.exists(path):
        print(f"ASSET ONTBREEKT: {path}")
        return
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=path)
    new = [o for o in bpy.data.objects if o not in before]
    for o in new:  # move into the model collection, out of whatever the importer chose
        for c in list(o.users_collection):
            c.objects.unlink(o)
        col.objects.link(o)
    roots = [o for o in new if o.parent not in new]
    pivot = bpy.data.objects.new("asset " + spec["asset"], None)
    col.objects.link(pivot)
    for o in roots:
        o.parent = pivot
    bpy.context.view_layer.update()
    meshes = [o for o in new if o.type == "MESH"]
    import mathutils
    pts = [o.matrix_world @ mathutils.Vector(c) for o in meshes for c in o.bound_box]
    lo = mathutils.Vector((min(p.x for p in pts), min(p.y for p in pts), min(p.z for p in pts)))
    hi = mathutils.Vector((max(p.x for p in pts), max(p.y for p in pts), max(p.z for p in pts)))
    dims = hi - lo  # Blender axes of the model as imported: x = width, -y = front (glTF +Z), z = height
    want = spec.get("size", {})
    ratios = [want[k] * S / v for k, v in (("w", dims.x), ("d", dims.y), ("h", dims.z)) if k in want and v > 0]
    k = min(ratios) if ratios else 1.0
    # anchor point in the model's own frame, then move it to the origin before scaling and turning
    anchor = spec.get("anchor", "bottom")
    ax = (lo.x + hi.x) / 2
    ay = hi.y if anchor.startswith("back") else (lo.y + hi.y) / 2   # back = +y (the front looks to -y)
    az = (lo.z + hi.z) / 2 if anchor == "back" else hi.z if anchor == "top" else lo.z  # "back-bottom": back face, bottom edge
    for o in roots:
        o.location -= mathutils.Vector((ax, ay, az))
    if spec.get("stretch"):  # scale each axis to its own size (only for models where that still looks right)
        pivot.scale = tuple(want[key] * S / v if key in want and v > 0 else k
                            for key, v in (("w", dims.x), ("d", dims.y), ("h", dims.z)))
    else:
        pivot.scale = (k, k, k)
    f = spec.get("facing", "+y")
    fdir = {"+x": (1, 0), "-x": (-1, 0), "+y": (0, 1), "-y": (0, -1)}.get(f) if isinstance(f, str) else None
    if fdir is None:
        fdir = (math.cos(math.radians(float(f))), math.sin(math.radians(float(f))))
    # plan (x, y) -> Blender (x, -y); the model's front looks to Blender -y (angle -90 deg)
    target = math.atan2(-fdir[1], fdir[0])
    pivot.rotation_euler = (0, 0, target - math.atan2(-1, 0) + math.radians(spec.get("rotate", 0)))
    x, y, z = spec["at"]
    pivot.location = (x * S, -y * S, z * S)
    for name in spec.get("hide", []):
        ob = col.objects.get(name)
        if ob:
            bpy.data.objects.remove(ob, do_unlink=True)
    print(f"asset {spec['asset']}: schaal {k:.3f}, {len(meshes)} meshes")


# ---------------------------------------------------------------- inrichting: kitchen, tiles, models (per design)
# HUIS_INRICHTING: a json file with the design's inrichting (set by build-site.mjs); otherwise the basis design's.
import inrichting  # noqa: E402

inr_path = os.environ.get("HUIS_INRICHTING")
if inr_path:
    inr = json.load(open(inr_path, encoding="utf-8"))
else:
    inr = json.load(open(os.path.join(os.path.dirname(HERE), "ontwerpen", "basis.json"), encoding="utf-8"))["inrichting"]
house_objects = set(col.objects)
inrichting.build(inr, {"obox": obox, "abox": abox, "mat": mat, "Part": detail.Part, "col": col, "M": M,
                       "place_asset": place_asset})
inrichting_objects = set(col.objects) - house_objects

# ---------------------------------------------------------------- ceiling (toggled in the viewer)
H = plan.get("wallHeight", 260)
abox("Plafond hoofdgebouw", -20, -30, 460, 965, H, H + 10, M["plafond"])
abox("Plafond aanbouw", 192, 965, 460, 1235, H, H + 10, M["plafond"])

# ---------------------------------------------------------------- export
# HUIS_PART: "huis" (walls, doors, stairs, ... shared by all designs), "inrichting" (this design's furnishing)
# or "all" (both, for the single-file huis.html)
part = os.environ.get("HUIS_PART", "all")
bpy.ops.object.select_all(action="DESELECT")
for ob in col.objects:  # export only the model, not whatever else is in the scene
    ob.hide_set(False)
    is_inr = ob in inrichting_objects
    ob.select_set(part == "all" or (part == "inrichting") == is_inr)
# HUIS_OUT: where build-site.mjs wants this design's model; otherwise huis.glb (+ huis.blend) next to this script.
# Draco-compressed geometry: a fraction of the size, the viewer decodes it with three.js' DRACOLoader.
out = os.environ.get("HUIS_OUT")
glb = out or os.path.join(HERE, "huis.glb")
# downloaded models often carry 2k-4k textures: cap them at 1024 px (plenty at room scale), exported as WebP
for img in bpy.data.images:
    w, h = img.size[:]
    if max(w, h) > 1024:
        f = 1024 / max(w, h)
        img.scale(max(1, int(w * f)), max(1, int(h * f)))
bpy.ops.export_scene.gltf(filepath=glb, export_format="GLB", export_apply=True, export_yup=True,
                          use_selection=True, export_extras=True,
                          export_draco_mesh_compression_enable=True, export_draco_mesh_compression_level=7,
                          export_image_format="WEBP", export_image_quality=85)
if not out:
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(HERE, "huis.blend"))
print(f"MODEL OK: {glb} ({os.path.getsize(glb) // 1024} kB)")
