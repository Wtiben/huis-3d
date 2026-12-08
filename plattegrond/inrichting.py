"""The furnishing of a design (inrichting): kitchen run, tiles and downloaded models, all described as data.

build_model.py builds the house (shared by every design) and calls build() here with the design's inrichting:

{
  "keuken": {                                                          # one run, or a list of runs (L/U kitchen)
    "langs":  { "x": 440, "y": 770, "richting": "+y", "kijkt": "-x" },   # start of the run on the wall face,
                                                                       # direction it runs, direction it faces
    "onderkasten": [ { "breedte": 60, "indeling": "lade+deur" | "deur" | "laden" | "oven" | "hoog" | "hoek" }, ... ],
                                                                       # "hoog": tall column (e.g. built-in fridge)
                                                                       # "hoek": carcass without front (blind corner)
    "bovenkasten": [ { "van": 0, "breedte": 60 }, ... ],               # "van": cm from the start of the run;
                                                                       # "type": "plank" = open shelf ("hoogte": z)
    "kleuren": { "kast": "#73767c", "front": "#828489", "werkblad": "#38383b", "plint": "#303030" },
    "greep": "staaf" | "geen",
    "werkblad": { "dikte": 3, "overstek": 2, "diepte": 62, "van": -2, "tot": 165, "achter": 0 },  # van/tot: cm along
                                                                       # the run; achter: overhang behind (island seating)
    "spoelbak": { "midden": 85, "gat": [38, 36] }                      # cm along the run; hole size (run x depth)
  },
  "tegels": [ { "rect": [x0, y0, x1, y1], "hoogte": [0, 150], "kleur": "#ffffff", "patroon": "vierkant" | "metro" | "staand" } ],
  "assets": [ ... see build_model.place_asset ... ]
}
Sizes in cm, plan coordinates (x east, y towards the garden). Colours are sRGB hex.
"""
import math


def srgb_to_linear(hex_color):
    h = hex_color.lstrip("#")
    c = [int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    lin = [x / 12.92 if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4 for x in c]
    return (*lin, 1.0)


DIRS = {"+x": (1, 0), "-x": (-1, 0), "+y": (0, 1), "-y": (0, -1)}


def build(inr, ctx):
    """ctx: obox, abox, mat, Part, col, M (shared materials), place_asset."""
    obox, mat, Part, col, M = ctx["obox"], ctx["mat"], ctx["Part"], ctx["col"], ctx["M"]

    def colour_mat(prefix, hex_color, rough):
        return mat(f"{prefix} {hex_color.lower()}", srgb_to_linear(hex_color), rough)

    # ---------------------------------------------------------------- tiles
    for i, t in enumerate(inr.get("tegels", [])):
        x0, y0, x1, y1 = t["rect"]
        z0, z1 = t.get("hoogte", [0, 150])
        # the viewer puts the tile texture on "Tegels [patroon] …": patroon "vierkant" (15 x 15), "metro" (30 x 7.5,
        # halfsteens) or "staand" (7.5 x 30, gestapeld)
        patroon = t.get("patroon", "vierkant")
        m = colour_mat("Tegels" if patroon == "vierkant" else f"Tegels {patroon}", t.get("kleur", "#ffffff"), 0.15)
        ctx["abox"](f"tegels {i + 1}", x0, y0, x1, y1, z0, z1, m)

    k = inr.get("keuken")
    runs = k if isinstance(k, list) else [k] if k else []
    for i, run in enumerate(runs):
        # names of the first run stay plain ("spoelbak", "bovenkast 1", ...), so "hide" lists keep working
        build_kitchen(run, obox, colour_mat, Part, col, M, prefix="" if i == 0 else f"blok {i + 1} ")

    for spec in inr.get("assets", []):
        ctx["place_asset"](spec)


def ctx_glass(M):
    """Dark, glossy glass for appliance fronts (made once, shared)."""
    if "ovenglas" not in M:
        m = M["donker"].copy()
        m.name = "Ovenglas zwart"
        bsdf = m.node_tree.nodes.get("Principled BSDF")
        bsdf.inputs["Base Color"].default_value = (0.012, 0.012, 0.014, 1)
        bsdf.inputs["Roughness"].default_value = 0.08
        m.diffuse_color = (0.012, 0.012, 0.014, 1)
        M["ovenglas"] = m
    return M["ovenglas"]


def build_kitchen(k, obox, colour_mat, Part, col, M, prefix=""):
    L = k["langs"]
    ox, oy = L["x"], L["y"]
    ux, uy = DIRS[L.get("richting", "+y")]
    nx, ny = DIRS[L.get("kijkt", "-x")]
    kl = k.get("kleuren", {})
    m_kast = colour_mat("Keukenkast", kl.get("kast", "#73767c"), 0.5)
    m_front = colour_mat("Keukenfront", kl.get("front", "#828489"), 0.45)
    m_blad = colour_mat("Aanrechtblad", kl.get("werkblad", "#38383b"), 0.3)
    m_plint = colour_mat("Keukenplint", kl.get("plint", "#303030"), 0.5)

    def P(s, t):
        """Plan point at s along the run and t out from the wall."""
        return ox + ux * s + nx * t, oy + uy * s + ny * t

    def rbox(name, s0, s1, t0, t1, z0, z1, m):
        cx, cy = P((s0 + s1) / 2, (t0 + t1) / 2)
        return obox(prefix + name, cx, cy, ux, uy, s1 - s0, t1 - t0, z0, z1, m)

    def with_hole(name, s0, s1, t0, t1, z0, z1, m, hole):
        if not hole:
            rbox(name, s0, s1, t0, t1, z0, z1, m)
            return
        hs0, hs1, ht0, ht1 = hole
        rbox(name, s0, hs0, t0, t1, z0, z1, m)
        rbox(name, hs1, s1, t0, t1, z0, z1, m)
        rbox(name, hs0, hs1, t0, ht0, z0, z1, m)
        rbox(name, hs0, hs1, ht1, t1, z0, z1, m)

    def handle(name, s, t_face, z, length=16.0):
        """Bar handle along the run on a front whose face is t_face out from the wall."""
        h = Part()
        tb = t_face + 2.6
        h.cyl((*P(s - length / 2, tb), z), (*P(s + length / 2, tb), z), 0.6, 0, seg=16)
        for leg in (-6.4, 6.4):
            h.cyl((*P(s + leg, t_face), z), (*P(s + leg, tb), z), 0.45, 0, seg=12)
        h.build(prefix + name, [M["rvs"]], col)

    greep = k.get("greep", "staaf")
    m_gap = colour_mat("Greeplijst", kl.get("greeplijst", "#1a1a1a"), 0.6)
    units = k.get("onderkasten", [])
    run = sum(u["breedte"] for u in units)
    depth, top = 60.0, 87.0
    wb = k.get("werkblad", {})
    wb_t, wb_over, wb_depth = wb.get("dikte", 3), wb.get("overstek", 2), wb.get("diepte", 62)

    sp = k.get("spoelbak")
    hole = None
    if sp:
        gs, gt = sp.get("gat", [38, 36])
        hs = sp["midden"]
        ht = wb_depth / 2 + 1
        hole = (hs - gs / 2, hs + gs / 2, ht - gt / 2, ht + gt / 2)

    if units:
        rbox("keuken plint", 0, run, 0, depth - 5, 0, 10, m_plint)
        rbox("onderkasten", 0, run, 0, depth, 10, 60, m_kast)
        with_hole("onderkasten", 0, run, 0, depth, 60, top, m_kast, hole)
        s = 0.0
        tf0, tf1 = depth, depth + 1.5
        for i, u in enumerate(units, 1):
            s0, s1 = s + 0.5, s + u["breedte"] - 0.5
            mid = s + u["breedte"] / 2
            if u.get("indeling") == "hoog":
                z_top = u.get("hoogte", 215)
                rbox(f"hoge kast {i}", s, s + u["breedte"], 0, depth, top, z_top, m_kast)
                split = u.get("deling", 120)
                rbox(f"deur hoge kast {i} onder", s0, s1, tf0, tf1, 11, split, m_front)
                rbox(f"deur hoge kast {i} boven", s0, s1, tf0, tf1, split + 0.5, z_top - 0.5, m_front)
                if greep == "staaf":
                    handle(f"deur hoge kast {i} greep", mid, tf1, split - 8)
            elif u.get("indeling") == "hoek":
                pass  # blind corner: the neighbouring run's carcass closes it off
            elif u.get("indeling", "deur") == "lade+deur":
                rbox(f"lade {i}", s0, s1, tf0, tf1, 72, top - 0.5, m_front)
                rbox(f"deur onderkast {i}", s0, s1, tf0, tf1, 11, 71, m_front)
                if greep == "staaf":
                    handle(f"lade {i} greep", mid, tf1, 79.5)
                    handle(f"deur onderkast {i} greep", mid, tf1, 64.5)
            elif u.get("indeling") == "oven":
                # built-in oven (60 cm) with a drawer below: black glass door, stainless control strip and bar handle
                rbox(f"lade {i}", s0, s1, tf0, tf1, 11, 25.5, m_front)
                if greep == "staaf":
                    handle(f"lade {i} greep", mid, tf1, 21)
                o0, o1 = s + 1, s + u["breedte"] - 1
                rbox(f"oven {i} kast", o0, o1, tf0 - 1, tf0 + 0.5, 26, top - 1, M["donker"])
                rbox(f"oven {i} bedieningsstrip", o0, o1, tf0 + 0.5, tf0 + 1.8, top - 12, top - 1.5, M["rvs"])
                rbox(f"oven {i} display", mid - 6, mid + 6, tf0 + 1.8, tf0 + 2.0, top - 8.5, top - 5, M["donker"])
                kn = Part()
                for off in (-20, -13, 13, 20):  # rotary knobs on the control strip
                    kn.cyl((*P(mid + off, tf0 + 1.8), top - 6.75), (*P(mid + off, tf0 + 3.8), top - 6.75), 1.6, 0, seg=20)
                kn.build(prefix + f"oven {i} knoppen", [M["rvs"]], col)
                rbox(f"oven {i} deur", o0, o1, tf0 + 0.5, tf0 + 2.4, 27, top - 12.5, ctx_glass(M))
                rbox(f"oven {i} venster", mid - 18, mid + 18, tf0 + 2.4, tf0 + 2.5, 33, top - 24, M["donker"])
                handle(f"oven {i} greep", mid, tf0 + 2.4, top - 15.5, length=44.0)
            elif u.get("indeling") == "laden":
                for j, (z0, z1) in enumerate(((11, 36), (36.5, 61.5), (62, top - 0.5)), 1):
                    rbox(f"lade {i}.{j}", s0, s1, tf0, tf1, z0, z1, m_front)
                    if greep == "staaf":
                        handle(f"lade {i}.{j} greep", mid, tf1, z1 - 7)
            else:
                rbox(f"deur onderkast {i}", s0, s1, tf0, tf1, 11, top - 0.5, m_front)
                if greep == "staaf":
                    handle(f"deur onderkast {i} greep", mid, tf1, 79.5)
            if greep == "geen" and u.get("indeling") not in ("hoek",):
                # recessed grip rail under the counter (and above doors of drawer+door units)
                rbox(f"greeplijst {i}", s, s + u["breedte"], depth - 1, depth + 0.2, top - 4, top - 0.5, m_gap)
            s += u["breedte"]
        # "achter": overhang at the back (a peninsula/island with stools on the other side), its back closed by a panel
        achter = wb.get("achter", 0)
        with_hole("aanrechtblad", wb.get("van", -wb_over), wb.get("tot", run), -achter, wb_depth, top, top + wb_t, m_blad, hole)
        if sp:  # simple sink and tap; a sink/tap model in "assets" removes them with "hide"
            hs0, hs1, ht0, ht1 = hole
            rbox("spoelbak", hs0 - 2, hs1 + 2, ht0 - 2, ht1 + 2, top + wb_t - 0.4, top + wb_t + 0.4, M["rvs"])
            rbox("kraan voet", sp["midden"] - 3, sp["midden"] + 3, 4, 8, top + wb_t, top + wb_t + 22, M["rvs"])
            rbox("kraan uitloop", sp["midden"] - 1.5, sp["midden"] + 1.5, 4, 26, top + wb_t + 19, top + wb_t + 22, M["rvs"])

    m_plank = colour_mat("Wandplank", kl.get("plank", kl.get("werkblad", "#38383b")), 0.45)
    for i, b in enumerate(k.get("bovenkasten", []), 1):
        s0, s1 = b["van"], b["van"] + b["breedte"]
        if b.get("type") == "plank":  # open floating shelf
            z = b.get("hoogte", 155)
            rbox(f"wandplank {i}", s0, s1, 0, b.get("diepte", 25), z, z + b.get("dikte", 3), m_plank)
            continue
        z0, z1 = b.get("hoogte", [150, 215])
        d = b.get("diepte", 35)
        name = f"bovenkast {i}"
        rbox(name, s0, s1, 0, d, z0, z1, m_kast)
        rbox(name + " front", s0 + 0.5, s1 - 0.5, d, d + 1.5, z0 + 0.5, z1 - 0.5, m_front)
        if greep == "staaf":
            handle(name + " greep", (s0 + s1) / 2, d + 1.5, z0 + 7)
