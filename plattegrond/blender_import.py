"""Bouwt de plattegrond uit plattegrond.json op in Blender (wanden met uitgesneden deuren/ramen + vloeren).

Gebruik: Blender > Scripting > open dit bestand > Run Script.
Of vanaf de command line: blender --python blender_import.py
Maten in de JSON zijn cm; in Blender komt 1 eenheid = 1 meter.
Alles komt in de collectie "Plattegrond"; opnieuw draaien vervangt die collectie.
"""
import json
import math
import os

import bpy
import bmesh

HERE = os.path.dirname(bpy.data.filepath) if bpy.data.filepath else ""
CANDIDATES = [
    os.path.join(os.path.dirname(os.path.abspath(__file__)), "plattegrond.json") if "__file__" in dir() else "",
    os.path.join(HERE, "plattegrond.json"),
    r"C:\Projects\huis-mama\plattegrond\plattegrond.json",
]
# HUIS_PLAN: a design's merged plan (set by build-site.mjs); otherwise the base plan next to this script
JSON_PATH = os.environ.get("HUIS_PLAN") or next(p for p in CANDIDATES if p and os.path.exists(p))
S = 0.01  # cm -> m

with open(JSON_PATH, encoding="utf-8") as f:
    plan = json.load(f)

# Fresh collection
name = "Plattegrond"
if name in bpy.data.collections:
    old = bpy.data.collections[name]
    for ob in list(old.objects):
        bpy.data.objects.remove(ob, do_unlink=True)
    bpy.data.collections.remove(old)
col = bpy.data.collections.new(name)
bpy.context.scene.collection.children.link(col)


def material(mat_name, rgba):
    m = bpy.data.materials.get(mat_name) or bpy.data.materials.new(mat_name)
    m.diffuse_color = rgba
    m.use_nodes = True
    bsdf = m.node_tree.nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs["Base Color"].default_value = rgba
    return m


MAT_WALL = material("Wand", (0.92, 0.91, 0.88, 1))
MAT_FLOOR = {
    "beton": material("Vloer beton", (0.6, 0.6, 0.58, 1)),
    "zwarte tegels": material("Vloer tegels", (0.08, 0.09, 0.1, 1)),
}
MAT_FLOOR_DEFAULT = material("Vloer laminaat", (0.55, 0.53, 0.5, 1))


def box(obj_name, cx, cy, cz, sx, sy, sz, rot_z=0.0, mat=None):
    mesh = bpy.data.meshes.new(obj_name)
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    bm.to_mesh(mesh)
    bm.free()
    ob = bpy.data.objects.new(obj_name, mesh)
    ob.location = (cx, cy, cz)
    ob.scale = (sx, sy, sz)
    ob.rotation_euler = (0, 0, rot_z)
    if mat:
        ob.data.materials.append(mat)
    col.objects.link(ob)
    return ob


H = plan.get("wallHeight", 260) * S

for w in plan["walls"]:
    if w.get("svgOnly"):  # drawn in the plan only; built in detail (e.g. the stair side panel)
        continue
    (ax, ay), (bx, by) = w["from"], w["to"]
    length = math.hypot(bx - ax, by - ay)
    ux, uy = (bx - ax) / length, (by - ay) / length
    ang = math.atan2(uy, ux)
    t = w["thickness"]
    wh = w.get("height", plan.get("wallHeight", 260)) * S
    # Plan y points to the back; Blender y points "up" in top view, so flip y to keep the plan readable.
    wall = box(w["id"], (ax + bx) / 2 * S, -(ay + by) / 2 * S, wh / 2,
               length * S, t * S, wh, rot_z=-ang, mat=MAT_WALL)
    base = ax if abs(ux) > abs(uy) else ay
    for i, o in enumerate(w.get("openings", [])):
        d = o["at"] - base + o["width"] / 2  # centre of opening along the wall
        ox, oy = ax + ux * d, ay + uy * d
        sill = o.get("sill", 0)
        cutter = box(f"{w['id']}_gat{i}", ox * S, -oy * S, (sill + o["height"] / 2) * S,
                     o["width"] * S, (t + 10) * S, o["height"] * S, rot_z=-ang)
        cutter.display_type = "WIRE"
        cutter.hide_render = True
        mod = wall.modifiers.new(o.get("label", "opening"), "BOOLEAN")
        mod.operation = "DIFFERENCE"
        mod.object = cutter
        cutter.hide_set(True)

for r in plan["rooms"]:
    x1, y1, x2, y2 = r["rect"]
    box("vloer " + r["name"], (x1 + x2) / 2 * S, -(y1 + y2) / 2 * S, -0.01,
        (x2 - x1) * S, (y2 - y1) * S, 0.02, mat=MAT_FLOOR.get(r.get("floor"), MAT_FLOOR_DEFAULT))

MAT_STAIR = material("Trap", (0.84, 0.82, 0.76, 1))
for s in plan.get("stairs", []):
    if s.get("detailed"):  # build_model.py builds this one with detail.staircase
        continue
    x1, y1, x2, y2 = s["rect"]
    n = s["steps"]
    along_y = s["up"].endswith("y")
    rising = s["up"][0] == "+"
    run = (y2 - y1) if along_y else (x2 - x1)
    tread, riser = run / n, H / (n + 1)
    for i in range(n):
        k = i if rising else n - 1 - i  # k = position from the low end of the rect
        h = (i + 1) * riser
        if along_y:
            cx, cy, sx, sy = (x1 + x2) / 2, y1 + (k + 0.5) * tread, x2 - x1, tread
        else:
            cx, cy, sx, sy = x1 + (k + 0.5) * tread, (y1 + y2) / 2, tread, y2 - y1
        box(f"{s['name']} trede {i + 1}", cx * S, -cy * S, h * S / 2, sx * S, sy * S, h * S, mat=MAT_STAIR)

print(f"Plattegrond opgebouwd uit {JSON_PATH}")
