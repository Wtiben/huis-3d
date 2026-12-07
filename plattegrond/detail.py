"""Detailed parts for the house model: panel radiators, interior doors with frame, hinges and lever handles.

Everything is built in plan coordinates (cm; x = east, y = towards the garden, z = up) into one mesh per part,
so the export stays light, and gets a small bevel so edges catch the light like real ones.
"""
import math

import bmesh
import bpy

S = 0.01  # cm -> m


def _v(a, b, k=1.0):
    return (a[0] + b[0] * k, a[1] + b[1] * k, a[2] + b[2] * k)


def _norm(a):
    length = math.sqrt(sum(c * c for c in a))
    return tuple(c / length for c in a)


def _cross(a, b):
    return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])


class Part:
    """Collects boxes and cylinders into one mesh with several materials."""

    def __init__(self):
        self.verts, self.faces, self.mat_idx, self.smooth = [], [], [], []

    def box3(self, c, ex, ey, ez, hx, hy, hz, mat=0):
        """Box centred on c (x, y, z) with unit axes ex, ey, ez and half sizes hx, hy, hz."""
        i0 = len(self.verts)
        for sx in (-1, 1):
            for sy in (-1, 1):
                for sz in (-1, 1):
                    p = _v(_v(_v(c, ex, sx * hx), ey, sy * hy), ez, sz * hz)
                    self.verts.append(p)
        # vertex index = i0 + 4*ix + 2*iy + iz
        q = lambda ix, iy, iz: i0 + 4 * ix + 2 * iy + iz
        for f in ((q(0, 0, 0), q(0, 1, 0), q(0, 1, 1), q(0, 0, 1)), (q(1, 0, 0), q(1, 0, 1), q(1, 1, 1), q(1, 1, 0)),
                  (q(0, 0, 0), q(0, 0, 1), q(1, 0, 1), q(1, 0, 0)), (q(0, 1, 0), q(1, 1, 0), q(1, 1, 1), q(0, 1, 1)),
                  (q(0, 0, 0), q(1, 0, 0), q(1, 1, 0), q(0, 1, 0)), (q(0, 0, 1), q(0, 1, 1), q(1, 1, 1), q(1, 0, 1))):
            self.faces.append(f)
            self.mat_idx.append(mat)
            self.smooth.append(False)

    def box(self, cx, cy, ux, uy, along, across, z0, z1, mat=0):
        """Upright box centred on plan point (cx, cy), long side along (ux, uy)."""
        self.box3((cx, cy, (z0 + z1) / 2), (ux, uy, 0), (-uy, ux, 0), (0, 0, 1),
                  along / 2, across / 2, (z1 - z0) / 2, mat)

    def cyl(self, p0, p1, r, mat=0, seg=20):
        """Closed cylinder from point p0 to p1 (x, y, z)."""
        axis = _norm((p1[0] - p0[0], p1[1] - p0[1], p1[2] - p0[2]))
        ref = (0, 0, 1) if abs(axis[2]) < 0.9 else (1, 0, 0)
        a = _norm(_cross(axis, ref))
        b = _cross(axis, a)
        i0 = len(self.verts)
        for p in (p0, p1):
            for k in range(seg):
                t = 2 * math.pi * k / seg
                self.verts.append(_v(_v(p, a, r * math.cos(t)), b, r * math.sin(t)))
        for k in range(seg):
            k2 = (k + 1) % seg
            self.faces.append((i0 + k, i0 + k2, i0 + seg + k2, i0 + seg + k))
            self.mat_idx.append(mat)
            self.smooth.append(True)
        for ring in (0, seg):
            self.faces.append(tuple(i0 + ring + k for k in range(seg)))
            self.mat_idx.append(mat)
            self.smooth.append(False)

    def prism_x(self, pts, xa, xb, mat=0):
        """Convex polygon pts [(y, z), ...] extruded along x from xa to xb."""
        i0 = len(self.verts)
        k = len(pts)
        for x in (xa, xb):
            for y, z in pts:
                self.verts.append((x, y, z))
        self.faces.append(tuple(i0 + i for i in range(k)))
        self.faces.append(tuple(i0 + k + i for i in range(k)))
        for i in range(k):
            j = (i + 1) % k
            self.faces.append((i0 + i, i0 + j, i0 + k + j, i0 + k + i))
        self.mat_idx += [mat] * (k + 2)
        self.smooth += [False] * (k + 2)

    def prism_z(self, pts, z0, z1, mat=0):
        """Convex polygon pts [(x, y), ...] extruded vertically from z0 to z1."""
        i0 = len(self.verts)
        k = len(pts)
        for z in (z0, z1):
            for x, y in pts:
                self.verts.append((x, y, z))
        self.faces.append(tuple(i0 + i for i in range(k)))
        self.faces.append(tuple(i0 + k + i for i in range(k)))
        for i in range(k):
            j = (i + 1) % k
            self.faces.append((i0 + i, i0 + j, i0 + k + j, i0 + k + i))
        self.mat_idx += [mat] * (k + 2)
        self.smooth += [False] * (k + 2)

    def build(self, name, mats, col, bevel=0.0):
        mesh = bpy.data.meshes.new(name)
        mesh.from_pydata([(x * S, -y * S, z * S) for x, y, z in self.verts], [], self.faces)
        for poly, mi, sm in zip(mesh.polygons, self.mat_idx, self.smooth):
            poly.material_index = mi
            poly.use_smooth = sm
        bm = bmesh.new()
        bm.from_mesh(mesh)
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        bm.to_mesh(mesh)
        bm.free()
        for m in mats:
            mesh.materials.append(m)
        ob = bpy.data.objects.new(name, mesh)
        col.objects.link(ob)
        if bevel:
            mod = ob.modifiers.new("afronding", "BEVEL")
            mod.width = bevel * S
            mod.segments = 2
            mod.limit_method = "ANGLE"
            mod.harden_normals = False
        return ob


# ------------------------------------------------------------------ radiator
def radiator(name, rect, z0, z1, wall_side, col, m_body, m_chrome, m_pipe):
    """Type-22 panel radiator: two profiled panels, convector grille on top, side covers,
    wall brackets, a thermostatic valve on one end and pipes down to the floor.

    rect is the footprint from the plan; wall_side ('-x', '+x', '-y', '+y') is where the wall is.
    """
    x0, y0, x1, y1 = rect
    along_x = wall_side in ("-y", "+y")
    if along_x:
        ux, uy = 1, 0
        a0, a1 = x0, x1
        wall = y0 if wall_side == "-y" else y1
        dx, dy = 0, (1 if wall_side == "-y" else -1)   # from the wall into the room
    else:
        ux, uy = 0, 1
        a0, a1 = y0, y1
        wall = x0 if wall_side == "-x" else x1
        dx, dy = (1 if wall_side == "-x" else -1), 0
    L = a1 - a0
    mid = (a0 + a1) / 2

    def at(along, out):
        """Plan point at position `along` the wall and `out` cm from the wall face."""
        if along_x:
            return along, wall + dy * out
        return wall + dx * out, along

    p = Part()
    H = z1 - z0
    # back panel (4..6 cm from wall) and front panel (8..10 cm)
    for out0 in (4.0, 8.0):
        cx, cy = at(mid, out0 + 1.0)
        p.box(cx, cy, ux, uy, L, 2.0, z0, z1, 0)
    # vertical profile on the front panel: a rib every 3.3 cm
    n = int(L // 3.3)
    pitch = L / n
    for i in range(n):
        cx, cy = at(a0 + pitch * (i + 0.5), 10.4)
        p.box(cx, cy, ux, uy, pitch * 0.55, 0.8, z0 + 1.5, z1 - 1.5, 0)
    # convector grille on top: thin cross bars between the panels
    nb = int(L // 1.6)
    for i in range(nb):
        cx, cy = at(a0 + (i + 0.5) * L / nb, 7.0)
        p.box(cx, cy, ux, uy, 0.7, 5.6, z1 - 0.4, z1, 0)
    # side covers
    for e in (a0 + 0.4, a1 - 0.4):
        cx, cy = at(e, 7.0)
        p.box(cx, cy, ux, uy, 0.8, 6.0, z0 + 0.5, z1 - 0.2, 0)
    # wall brackets
    for f in (0.18, 0.82):
        cx, cy = at(a0 + L * f, 2.0)
        p.box(cx, cy, ux, uy, 4.0, 4.0, z1 - 12, z1 - 4, 0)

    # thermostatic valve on the a1 end, top: stub, valve body, white thermostat head
    vz = z1 - 6
    s0 = (*at(a1, 6.0), vz)
    s1 = (*at(a1 + 4.5, 6.0), vz)
    p.cyl(s0, s1, 0.9, 1)
    body0 = (*at(a1 + 4.5, 6.0), vz + 1.5)
    body1 = (*at(a1 + 4.5, 6.0), vz - 4.5)
    p.cyl(body0, body1, 1.5, 1)
    head0 = (*at(a1 + 4.5, 6.0), vz + 1.5)
    head1 = (*at(a1 + 4.5, 6.0), vz + 10.0)
    p.cyl(head0, head1, 2.8, 0, seg=28)
    for k in range(6):  # grip ridges on the thermostat head
        p.cyl((*at(a1 + 4.5, 6.0), vz + 3.5 + k * 1.1), (*at(a1 + 4.5, 6.0), vz + 3.9 + k * 1.1), 3.0, 0, seg=28)
    # supply pipe from the valve down to the floor
    p.cyl((*at(a1 + 4.5, 4.0), vz - 4.5), (*at(a1 + 4.5, 4.0), 0), 0.8, 2)
    # lockshield + return pipe on the a0 end, bottom
    p.cyl((*at(a0, 6.0), z0 + 4), (*at(a0 - 3.5, 6.0), z0 + 4), 0.9, 1)
    p.cyl((*at(a0 - 3.5, 6.0), z0 + 6), (*at(a0 - 3.5, 6.0), z0 + 1), 1.3, 1)
    p.cyl((*at(a0 - 3.5, 4.0), z0 + 1), (*at(a0 - 3.5, 4.0), 0), 0.8, 2)
    return p.build(name, [m_body, m_chrome, m_pipe], col, bevel=0.25)


# ------------------------------------------------------------------ interior door
def _lever(p, plate_c, out, along_leaf, hand_dir, m_metal, m_dark):
    """Backplate with lever on one face of a door leaf.

    plate_c: centre of the plate on the leaf face (x, y, z); out: unit vector out of the face;
    along_leaf: horizontal unit vector in the leaf plane; hand_dir: unit vector the lever points to (+/- along_leaf).
    """
    up = (0, 0, 1)
    p.box3(_v(plate_c, out, 0.4), along_leaf, out, up, 2.2, 0.4, 12.0, m_metal)       # backplate 4.4 x 24 cm
    # keyhole (profile cylinder hole) below the lever
    p.box3(_v(_v(plate_c, out, 0.85), up, -7.5), along_leaf, out, up, 0.45, 0.1, 1.1, m_dark)
    # rosette + neck, then the lever arm pointing to the hinge side
    neck0 = _v(_v(plate_c, out, 0.8), up, 3.0)
    neck1 = _v(neck0, out, 5.0)
    p.cyl(neck0, neck1, 0.9, m_metal)
    arm_end = _v(neck1, hand_dir, 12.0)
    p.cyl(_v(neck1, hand_dir, -0.6), arm_end, 0.85, m_metal)
    p.box3(_v(arm_end, out, -0.6), hand_dir, out, up, 0.6, 1.0, 0.85, m_metal)         # rounded-off tip


def interior_door(name, p0, u, n, width, height, wall_t, col, m_frame, m_leaf, m_metal, m_dark,
                  hinge_end=False, leaf_face=None):
    """Frame (jambs, head, door stops) plus a closed flat leaf with three hinges and lever handles on both faces.

    p0: plan point where the opening starts on the wall centre line; u: along the wall; n: side the door opens to.
    hinge_end: hinges at the far end of the opening (p0 + u * width) instead of at p0.
    leaf_face: where the leaf's n-side face sits, measured from the wall centre along n (default: flush with
    the n face of the wall). The leaf is tagged for the viewer to swing it open towards n.
    """
    fw = 6.0        # jamb width along the wall
    depth = wall_t + 2.0
    leaf_t = 4.0
    inner = width - 2 * fw
    leaf_h = min(height - fw, 211)
    f = wall_t / 2 if leaf_face is None else leaf_face

    fr = Part()
    c = (p0[0] + u[0] * width / 2, p0[1] + u[1] * width / 2)
    for sgn in (-1, 1):
        off = sgn * (width / 2 - fw / 2)
        fr.box(c[0] + u[0] * off, c[1] + u[1] * off, u[0], u[1], fw, depth, 0, height, 0)
    fr.box(c[0], c[1], u[0], u[1], width, depth, height - fw, height, 0)
    # door stops (aanslag) behind the leaf, on the side away from where it opens
    so = f - leaf_t - 0.8
    for sgn in (-1, 1):
        off = sgn * (inner / 2 + 0.6)
        fr.box(c[0] + u[0] * off + n[0] * so, c[1] + u[1] * off + n[1] * so, u[0], u[1], 1.6, 1.6, 0, height - fw, 0)
    fr.box(c[0] + n[0] * so, c[1] + n[1] * so, u[0], u[1], inner + 2.4, 1.6, height - fw - 1.6, height - fw, 0)
    frame = fr.build(name + " kozijn", [m_frame], col, bevel=0.4)

    # closed leaf: from the hinge jamb along d to the latch side; it turns around its n-side edge
    d = (-u[0], -u[1]) if hinge_end else (u[0], u[1])
    along = width - fw if hinge_end else fw
    base = (p0[0] + u[0] * along, p0[1] + u[1] * along)
    mid_n = f - leaf_t / 2                           # leaf centre plane, along n
    hinge = (base[0] + n[0] * f, base[1] + n[1] * f)
    lf = Part()
    lf.box(base[0] + d[0] * inner / 2 + n[0] * mid_n, base[1] + d[1] * inner / 2 + n[1] * mid_n, d[0], d[1],
           inner - 0.4, leaf_t, 1.0, leaf_h, 0)
    # lever handles on both faces, 6.5 cm in from the latch edge; they move with the leaf
    ex = base[0] + d[0] * (inner - 6.5) + n[0] * mid_n
    ey = base[1] + d[1] * (inner - 6.5) + n[1] * mid_n
    for sgn in (-1, 1):
        out = (n[0] * sgn, n[1] * sgn, 0)
        face_c = (ex + out[0] * leaf_t / 2, ey + out[1] * leaf_t / 2, 105.0)
        _lever(lf, face_c, out, (d[0], d[1], 0), (-d[0], -d[1], 0), 1, 2)
    leaf = lf.build(name + " blad", [m_leaf, m_metal, m_dark], col, bevel=0.3)
    tag([leaf], name, hinge, d, n)

    hw = Part()
    # three hinges: knuckles on the hinge edge (they stay put, the leaf turns around them)
    for z in (22.0, 105.0, 190.0):
        hx, hy = base[0] + n[0] * mid_n, base[1] + n[1] * mid_n
        hw.cyl((hx, hy, z - 5.5), (hx, hy, z + 5.5), 0.75, 0)
    hardware = hw.build(name + " scharnieren", [m_metal], col)
    return frame, leaf, hardware


def tag(objs, door_id, hinge, leaf_dir, open_dir):
    """Mark door leaf objects for the viewer (exported as glTF extras): which door, hinge point (plan cm),
    direction from hinge to the free edge when closed, and the side it swings open to."""
    for ob in objs:
        if ob is None:
            continue
        ob["door"] = door_id
        ob["hinge"] = [float(hinge[0]), float(hinge[1])]
        ob["leafDir"] = [float(leaf_dir[0]), float(leaf_dir[1])]
        ob["openDir"] = [float(open_dir[0]), float(open_dir[1])]


def exterior_lever(name, cx, cy, u, n, z, hand_sign, leaf_t, col, m_metal, m_dark):
    """Lever handles on both faces of a closed leaf lying along u; lever points along hand_sign*u."""
    hw = Part()
    for sgn in (-1, 1):
        out = (n[0] * sgn, n[1] * sgn, 0)
        face_c = (cx + out[0] * leaf_t / 2, cy + out[1] * leaf_t / 2, z)
        _lever(hw, face_c, out, (u[0], u[1], 0), (u[0] * hand_sign, u[1] * hand_sign, 0), 0, 1)
    return hw.build(name, [m_metal, m_dark], col)


# ------------------------------------------------------------------ staircase (photos 20261205_1527xx)
def staircase(s, H, col, m_paint, m_rail, m_frame, m_leaf, m_metal, m_dark):
    """Straight closed staircase rising towards +y along the east party wall.

    - painted treads with a rounded nosing, closed risers;
    - the bottom two steps stick out past the side panel (the photo shows them wider, with a post);
    - the bottom steps fan out slightly ("winders": how far each step's nosing is pulled forward, in cm, from
      the bottom step up; at the wall side with "windTo": "wall", else at the hall side), so the stair turns a
      little at the start;
    - on the hall side a panel follows the slope up to the ceiling, finished with a glossy rounded cap;
      the cellar door sits in that panel near the top end;
    - a round handrail on brackets along the party wall.
    """
    x0, y0, x1, y1 = s["rect"]
    n = s["steps"]
    rise = H / (n + 1)
    tread = (y1 - y0) / n
    widen = s.get("bottomWiden", 0)
    nb = s.get("bottomSteps", 0)
    px, pt = s["panel"]["x"], s["panel"]["thickness"]

    winders = s.get("winders", [])

    def front(i):
        """Nosing line of step i as (y at the hall side, y at the wall side); i == n is the top edge."""
        y = y0 + min(i, n) * tread
        w = winders[i] if i < len(winders) else 0.0
        return (y, y - w) if s.get("windTo") == "wall" else (y - w, y)

    st = Part()
    for i in range(n):
        xa = x0 - widen if i < nb else px + pt / 2
        (fw_, fe), (bw, be) = front(i), front(i + 1)
        top = (i + 1) * rise
        # body + riser, then the tread with a 3 cm overhang at the front, then the rounded nosing
        st.prism_z([(xa, fw_), (x1, fe), (x1, be), (xa, bw)], 0, top - 2.5, 0)
        st.prism_z([(xa, fw_ - 3), (x1, fe - 3), (x1, be), (xa, bw)], top - 2.5, top, 0)
        st.cyl((xa, fw_ - 3.0, top - 1.25), (x1, fe - 3.0, top - 1.25), 1.25, 0)
        if i < nb:  # rounded outer corner of the wide bottom steps
            st.cyl((xa + 4, fw_ + 1, top - 2.5), (xa + 4, fw_ + 1, top), 4.0, 0, seg=24)
    stairs = st.build(s["name"], [m_paint], col, bevel=0.3)

    def line(y):  # height of the nosing line at y
        return rise * (1 + (y - y0) / tread)

    ys = front(nb)[0]                          # side panel starts behind the wide bottom steps
    cap = 20.0                                 # panel top above the nosing line
    top = lambda y: min(line(y) + cap, H)
    yc = y0 + tread * ((H - cap) / rise - 1)   # where the panel top reaches the ceiling
    d = s["cellarDoor"]
    d0, d1, dh = d["at"], d["at"] + d["width"], d["height"]
    xa, xb = px - pt / 2, px + pt / 2

    pn = Part()
    pn.prism_x([(ys, 0), (d0, 0), (d0, top(d0)), (ys, top(ys))], xa, xb, 0)
    pn.prism_x([(d0, dh), (d1, dh), (d1, top(d1)), (d0, top(d0))], xa, xb, 0)
    pts = [(d1, 0), (y1, 0), (y1, H)]
    if d1 < yc < y1:
        pts.append((yc, H))
    if top(d1) < H or yc >= y1:
        pts.append((d1, top(d1)))
    else:
        pts.append((d1, H))
    # drop consecutive duplicates (when the panel top already reaches the ceiling at the door)
    pts = [p for i, p in enumerate(pts) if p != pts[i - 1]]
    pn.prism_x(pts, xa, xb, 0)
    # newel post at the start of the panel, glossy cap rail along the slope
    pn.box3((px, ys + 3, (top(ys) + 6) / 2), (1, 0, 0), (0, 1, 0), (0, 0, 1), 4.5, 4.5, (top(ys) + 6) / 2, 1)
    pn.box3((px, ys + 3, top(ys) + 7), (1, 0, 0), (0, 1, 0), (0, 0, 1), 5.5, 5.5, 1.2, 1)
    pn.cyl((px, ys + 3, top(ys)), (px, min(yc, y1), H - 1), 3.2, 1)
    panel = pn.build(s["name"] + " zijwang", [m_paint, m_rail], col, bevel=0.3)

    # cellar door: frame and closed leaf in the panel, hinges towards the front, handle and key at the back
    dr = Part()
    for yy in (d0 + 2, d1 - 2):
        dr.box3((px, yy, dh / 2), (1, 0, 0), (0, 1, 0), (0, 0, 1), pt / 2 + 1, 2, dh / 2, 0)
    dr.box3((px, (d0 + d1) / 2, dh - 2), (1, 0, 0), (0, 1, 0), (0, 0, 1), pt / 2 + 1, (d1 - d0) / 2, 2, 0)
    for z in (25.0, dh - 30):  # hinges
        dr.cyl((px - 1.6, d0 + 4, z - 5), (px - 1.6, d0 + 4, z + 5), 0.7, 1)
    door = dr.build(s["name"] + " kelderdeur kozijn", [m_frame, m_metal], col, bevel=0.3)
    # the leaf with its handles and key, as one object that the viewer can swing open into the hall
    lf = Part()
    lf.box3((px, (d0 + d1) / 2, (dh - 4) / 2 + 0.5), (1, 0, 0), (0, 1, 0), (0, 0, 1), 1.6, (d1 - d0) / 2 - 4.3,
            (dh - 4) / 2 - 0.5, 0)
    for sgn in (-1, 1):
        face = (px + sgn * 1.6, d1 - 10.5, 100.0)
        _lever(lf, face, (sgn, 0, 0), (0, 1, 0), (0, -1, 0), 1, 2)
    lf.box3((px - 3.0, d1 - 10.5, 93.0), (1, 0, 0), (0, 1, 0), (0, 0, 1), 1.2, 0.25, 1.0, 1)   # key in the lock
    leaf = lf.build(s["name"] + " kelderdeur", [m_leaf, m_metal, m_dark], col, bevel=0.3)
    tag([leaf], "kelderdeur", (px - 1.6, d0 + 4.3), (0, 1), (-1, 0))

    # handrail on the party wall: 90 cm above the nosing line, brackets every ~90 cm
    hr = Part()
    rx = x1 - 6.5
    ra, rb = y0 + 0.5 * tread, min(y1 - 0.5 * tread, y0 + tread * ((H - 100) / rise - 1))
    hr.cyl((rx, ra, line(ra) + 90), (rx, rb, line(rb) + 90), 2.2, 0)
    for k in range(4):
        yy = ra + (rb - ra) * (k + 0.5) / 4
        zz = line(yy) + 90
        hr.cyl((rx, yy, zz - 2), (rx, yy, zz - 6), 0.6, 1)
        hr.cyl((rx, yy, zz - 6), (x1, yy, zz - 6), 0.6, 1)
        hr.cyl((x1 - 0.4, yy, zz - 6), (x1, yy, zz - 6), 2.6, 1)
    hr.build(s["name"] + " leuning", [m_rail, m_metal], col)
    return stairs, panel, door
