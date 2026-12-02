#!/usr/bin/env python3
"""Parametric reusable tray for the Purobot Crystal, ready to 3D print.

Every dimension is in millimetres. The defaults are PLACEHOLDERS: measure the
original tray and set them (command-line flags or the DEFAULTS dict).

Shape: rounded-rectangle tray, tapered walls (so it stacks and the crystals
slide when the drum tips), a flat flange around the top rim, and optional
small feet. If the tray is bigger than the print bed, --bed SIZE (e.g. 256 for a Bambu
Lab X1 Carbon) cuts it into a grid of parts that fit; each seam gets a lap
joint (half-thickness floor tongue) to glue. --split_x / --split_y force it.

Usage:
  pip install trimesh manifold3d
  python3 make_tray.py --length 400 --width 300 --height 60 --bed 256
Writes tray.stl (or tray_part1.stl, tray_part2.stl ... when split).
"""
import argparse
import math

import manifold3d as m3d
import numpy as np
import trimesh

DEFAULTS = dict(
    length=685.0,      # outer length at the rim (excluding flange) - measured
    width=375.0,       # outer width at the rim (excluding flange) - measured
    height=60.0,       # total height, floor to rim - ESTIMATE
    taper=5.0,         # how much narrower the bottom is on each side - ESTIMATE
    wall=2.4,          # wall thickness (6 lines with a 0.4 mm nozzle)
    floor=2.0,         # floor thickness
    radius=18.0,       # outer corner radius at the rim
    flange=8.0,        # flange width around the rim (0 = none)
    flange_t=2.4,      # flange thickness
    split_x=1,         # number of parts along the length
    split_y=1,         # number of parts along the width
    bed=0.0,           # printer bed size (square); >0 picks split_x/split_y automatically
    lap=12.0,          # lap joint length at each seam
    segments=48,       # roundness of the corners
    trap_len=130.0,    # waste trap: footprint length from the end wall - ESTIMATE
    trap_h=55.0,       # waste trap: ramp height at the end wall - ESTIMATE
    trap_t=2.4,        # waste trap: frame wall thickness
    trap_gap=1.0,      # waste trap: clearance to the tray walls on each side
    flap_t=3.4,        # moving lid thickness
    knuckle_d=7.0,     # hinge knuckle diameter
    knuckles=5,        # hinge knuckles per half-unit (frame/lid alternate)
    hinge_gap=0.4,     # play between hinge parts
    axle_d=1.9,        # hinge axle hole (1.75 mm filament as the axle)
    washer_d=16.0,     # steel washer glued in the lid (M8 washer: 16 mm) - magnets grab it
    washer_t=1.6,      # steel washer thickness
    washer_pos=0.5,    # washer position along the lid (0 = hinge, 1 = low edge) - ESTIMATE
)


def rounded_rect(length, width, radius, segments):
    """2D rounded rectangle centred on the origin."""
    radius = max(0.01, min(radius, length / 2 - 0.01, width / 2 - 0.01))
    square = m3d.CrossSection.square([length - 2 * radius, width - 2 * radius], center=True)
    return square.offset(radius, m3d.JoinType.Round, circular_segments=segments)


def tapered_block(bottom, top, height):
    """Solid between a bottom and a top cross-section (same topology), by hull."""
    b = m3d.Manifold.extrude(bottom, 0.01)
    t = m3d.Manifold.extrude(top, 0.01).translate([0, 0, height - 0.01])
    return m3d.Manifold.batch_hull([b, t])


def build(p):
    L, W, H = p.length, p.width, p.height
    outer = tapered_block(
        rounded_rect(L - 2 * p.taper, W - 2 * p.taper, p.radius - p.taper, p.segments),
        rounded_rect(L, W, p.radius, p.segments),
        H,
    )
    inner = tapered_block(
        rounded_rect(L - 2 * p.taper - 2 * p.wall, W - 2 * p.taper - 2 * p.wall,
                     p.radius - p.taper - p.wall, p.segments),
        rounded_rect(L - 2 * p.wall, W - 2 * p.wall, p.radius - p.wall, p.segments),
        H - p.floor + 0.02,
    ).translate([0, 0, p.floor])
    tray = outer - inner
    if p.flange > 0:
        ring = (rounded_rect(L + 2 * p.flange, W + 2 * p.flange, p.radius + p.flange, p.segments)
                - rounded_rect(L - 2 * p.wall, W - 2 * p.wall, p.radius - p.wall, p.segments))
        tray = tray + m3d.Manifold.extrude(ring, p.flange_t).translate([0, 0, H - p.flange_t])
        # 45 degree chamfer under the flange so it prints without supports.
        z1 = H - p.flange_t
        z0 = max(p.floor, z1 - 1.25 * p.flange)  # a bit steeper than 45 degrees, with margin
        k0 = p.taper * (1 - z0 / H)  # how far the tapered wall is inset at z0
        k1 = p.taper * (1 - z1 / H)
        skirt = tapered_block(
            rounded_rect(L - 2 * k0, W - 2 * k0, p.radius - k0, p.segments),
            rounded_rect(L + 2 * (p.flange - k1) + 2 * k1, W + 2 * p.flange, p.radius + p.flange, p.segments),
            z1 - z0 + 0.01,
        ).translate([0, 0, z0])
        tray = tray + (skirt - inner)
    return tray


def trap_dims(p):
    """Each end trap is made of 2 identical half-units side by side (each fits
    the bed). Returns the per-unit width and the hinge geometry."""
    inner_w = p.width - 2 * p.taper - 2 * p.wall - 2 * p.trap_gap
    unit_w = inner_w / 2 - 0.5
    r = p.knuckle_d / 2
    ax = p.trap_len - p.trap_t - r          # hinge axis, x (0 = low edge)
    az = p.trap_h - r                       # hinge axis, z
    # Aim the lid's low edge a lid-thickness above the floor so it never drags.
    slope = math.atan2(az - p.flap_t, ax)
    flap_len = math.hypot(ax, az - p.flap_t) - 1.0
    return unit_w, r, ax, az, slope, flap_len


def _y_bar(x, z, radius, y0, y1, segments=32):
    """Cylinder along Y from y0 to y1, axis at (x, z)."""
    return (m3d.Manifold.cylinder(y1 - y0, radius, circular_segments=segments)
            .rotate([-90, 0, 0]).translate([x, y0, z]))


def _hinge_segments(width, count, gap):
    """Split [-width/2, width/2] into `count` knuckle segments separated by `gap`."""
    seg = (width - (count - 1) * gap) / count
    return [(-width / 2 + i * (seg + gap), -width / 2 + i * (seg + gap) + seg) for i in range(count)]


def build_trap_frame(p):
    """Fixed part of a waste-trap half-unit: two triangular cheeks, a back
    plate against the tray end wall, and the frame's hinge knuckles."""
    unit_w, r, ax, az, slope, flap_len = trap_dims(p)
    L, H, t = p.trap_len, p.trap_h, p.trap_t
    tri = m3d.CrossSection([[(0, 0), (L, 0), (L, H)]])

    def along_y(cs, y0, y1):
        return m3d.Manifold.extrude(cs, y1 - y0).rotate([90, 0, 0]).translate([0, y1, 0])

    frame = along_y(tri, -unit_w / 2, -unit_w / 2 + t) + along_y(tri, unit_w / 2 - t, unit_w / 2)
    frame = frame + m3d.Manifold.cube([t, unit_w, H]).translate([L - t, -unit_w / 2, 0])
    segs = _hinge_segments(unit_w - 2 * t, p.knuckles, p.hinge_gap)
    for i, (y0, y1) in enumerate(segs):
        if i % 2 == 0:  # even segments belong to the frame
            frame = frame + _y_bar(ax, az, r, y0, y1)
            # Web joining the knuckle to the back plate, with a 45 degree underside
            # (a triangle) so the knuckle prints without supports.
            reach = L - t - ax + 0.01
            web2d = m3d.CrossSection([[(ax, az - r), (L - t + 0.01, az - r - reach),
                                       (L - t + 0.01, az + r), (ax, az + r)]])
            frame = frame + (m3d.Manifold.extrude(web2d, y1 - y0).rotate([90, 0, 0])
                             .translate([0, y1, 0]))
    if p.axle_d > 0:
        frame = frame - _y_bar(ax, az, p.axle_d / 2, -unit_w, unit_w)
    return frame


def build_trap_flap(p, assembled=False):
    """Moving part of a half-unit: the sloped lid, hinged on the wall side, with
    a pocket on top for a steel washer (the machine's magnets lift it there,
    like the original metal plates). Built flat for printing; assembled=True
    places it in its closed position on the frame."""
    unit_w, r, ax, az, slope, flap_len = trap_dims(p)
    t, ft = p.trap_t, p.flap_t
    width = unit_w - 2 * t - 2 * p.hinge_gap
    # Flat, print orientation: hinge axis along Y at (0, r), plate towards +x.
    flap = m3d.Manifold.cube([flap_len, width, ft]).translate([0, -width / 2, 0])
    segs = _hinge_segments(unit_w - 2 * t, p.knuckles, p.hinge_gap)
    for i, (y0, y1) in enumerate(segs):
        if i % 2 == 1:  # odd segments belong to the flap
            flap = flap + _y_bar(0, r, r, y0 + p.hinge_gap / 2, y1 - p.hinge_gap / 2)
    # Clear the frame's knuckles (plus play) out of the plate.
    for i, (y0, y1) in enumerate(segs):
        if i % 2 == 0:
            flap = flap - _y_bar(0, r, r + p.hinge_gap, y0 - p.hinge_gap, y1 + p.hinge_gap)
    if p.axle_d > 0:
        flap = flap - _y_bar(0, r, p.axle_d / 2, -unit_w, unit_w)
    pocket = m3d.Manifold.cylinder(p.washer_t + 0.2, p.washer_d / 2 + 0.2, circular_segments=48)
    flap = flap - pocket.translate([flap_len * p.washer_pos, 0, ft - p.washer_t - 0.2 + 0.01])
    if assembled:
        flap = (flap.translate([0, 0, -r]).rotate([0, 0, 180])
                .rotate([0, -math.degrees(slope), 0]).translate([ax, 0, az]))
    return flap


def split_parts(tray, p):
    """Cut into a grid of split_x * split_y parts; each seam gets a lap joint:
    the floor of one side reaches past the seam at half thickness, the
    neighbour is notched to match, so the parts overlap and can be glued."""
    nx, ny = max(1, p.split_x), max(1, p.split_y)
    if nx == 1 and ny == 1:
        return [tray]
    big = 10 * max(p.length, p.width, p.height)
    tx, ty = p.length + 2 * p.flange, p.width + 2 * p.flange
    xs = [-tx / 2 + i * tx / nx for i in range(nx + 1)]
    ys = [-ty / 2 + j * ty / ny for j in range(ny + 1)]
    half = p.floor / 2
    lower = m3d.Manifold.cube([big, big, half]).translate([-big / 2, -big / 2, 0])

    def box(x0, x1, y0, y1, z0=-big / 4, h=big):
        return m3d.Manifold.cube([x1 - x0, y1 - y0, h]).translate([x0, y0, z0])

    parts = []
    for j in range(ny):
        for i in range(nx):
            x0, x1, y0, y1 = xs[i], xs[i + 1], ys[j], ys[j + 1]
            part = tray ^ box(x0, x1, y0, y1)
            if i < nx - 1:  # tongue towards +x
                part = part + (tray ^ box(x1, x1 + p.lap, y0, y1) ^ lower)
            if j < ny - 1:  # tongue towards +y
                part = part + (tray ^ box(x0, x1, y1, y1 + p.lap) ^ lower)
            if i > 0:       # notch for the tongue coming from -x
                part = part - box(x0, x0 + p.lap, y0 - p.lap, y1 + p.lap, 0, half)
            if j > 0:       # notch for the tongue coming from -y
                part = part - box(x0 - p.lap, x1 + p.lap, y0, y0 + p.lap, 0, half)
            parts.append(part)
    return parts


def to_trimesh(manifold):
    mesh = manifold.to_mesh()
    return trimesh.Trimesh(vertices=np.asarray(mesh.vert_properties)[:, :3],
                           faces=np.asarray(mesh.tri_verts), process=False)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    for key, value in DEFAULTS.items():
        ap.add_argument("--" + key, type=type(value), default=value)
    ap.add_argument("--out", default="tray")
    ap.add_argument("--proto", type=float, default=0.0,
                    help="scale (e.g. 0.35): print ONE small assembled model to check the shape")
    p = ap.parse_args()
    if p.proto > 0:
        k = p.proto
        for key in ("length", "width", "height", "taper", "radius", "flange", "trap_len", "trap_h",
                    "knuckle_d", "washer_d"):
            setattr(p, key, getattr(p, key) * k)
        # Keep walls printable at small scale.
        p.wall, p.floor, p.trap_t, p.flange_t, p.flap_t, p.washer_t = 1.2, 1.2, 1.2, 1.2, 1.4, 0.6
        p.knuckles, p.hinge_gap, p.axle_d = 3, 0.3, 0.0
        p.trap_gap = max(0.4, p.trap_gap * k)
        tray = build(p)
        unit_w = trap_dims(p)[0]
        # Shape check only: solid wedges (no hinge, no pocket) so it prints without supports.
        tri = m3d.CrossSection([[(0, 0), (p.trap_len, 0), (p.trap_len, p.trap_h)]])
        unit = (m3d.Manifold.extrude(tri, unit_w).rotate([90, 0, 0])
                .translate([0, unit_w / 2, 0]))
        end_x = p.length / 2 - p.taper - p.wall - p.trap_gap
        for yc in (-(unit_w / 2 + 0.25), unit_w / 2 + 0.25):
            u = unit.translate([0, yc, 0])
            tray = tray + u.translate([end_x - p.trap_len, 0, p.floor])
            tray = tray + u.rotate([0, 0, 180]).translate([-(end_x - p.trap_len), 0, p.floor])
        mesh = to_trimesh(tray)
        name = f"{p.out}_proto.stl"
        mesh.export(name)
        x, y, z = mesh.extents
        print(f"{name} (scale {k}): {x:.0f} x {y:.0f} x {z:.0f} mm, watertight={mesh.is_watertight}")
        return
    if p.bed > 0:
        # Each part (plus a lap tongue) must fit the bed with a 5 mm margin.
        usable = p.bed - 5 - p.lap
        p.split_x = max(1, math.ceil((p.length + 2 * p.flange) / usable))
        p.split_y = max(1, math.ceil((p.width + 2 * p.flange) / usable))
        print(f"bed {p.bed:.0f} mm -> {p.split_x} x {p.split_y} parts")

    for label, part in (("waste_trap_frame", build_trap_frame(p)), ("waste_trap_lid", build_trap_flap(p))):
        mesh = to_trimesh(part)
        mesh.export(f"{p.out}_{label}.stl")
        x, y, z = mesh.extents
        print(f"{p.out}_{label}.stl (print 4): {x:.0f} x {y:.0f} x {z:.0f} mm, watertight={mesh.is_watertight}")
    parts = split_parts(build(p), p)
    for i, part in enumerate(parts, 1):
        name = f"{p.out}.stl" if len(parts) == 1 else f"{p.out}_part{i}.stl"
        mesh = to_trimesh(part)
        mesh.export(name)
        x, y, z = mesh.extents
        print(f"{name}: {x:.0f} x {y:.0f} x {z:.0f} mm, watertight={mesh.is_watertight}")


if __name__ == "__main__":
    main()
