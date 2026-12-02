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
    trap_t=2.4,        # waste trap: panel thickness
    trap_gap=1.0,      # waste trap: clearance to the tray walls on each side
    plate_w=30.0,      # metal plate pocket (2 per ramp): width - ESTIMATE
    plate_l=15.0,      # metal plate pocket: length along the ramp - ESTIMATE
    plate_d=1.2,       # metal plate pocket: depth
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
    return tray


def build_trap(p):
    """One end 'waste trap': a ramp panel rising from the litter bed to the end
    wall, with triangular side cheeks, open underneath (the waste pocket), and
    two shallow pockets on top to glue the original metal plates back in.
    Printed on its side (cheek on the bed) it needs no supports."""
    inner_w = p.width - 2 * p.taper - 2 * p.wall - 2 * p.trap_gap
    L, H, t = p.trap_len, p.trap_h, p.trap_t
    # Side profile in the XZ plane: x = 0 at the low edge, x = L at the end wall.
    tri = m3d.CrossSection([[(0, 0), (L, 0), (L, H)]])
    slope = math.atan2(H, L)
    # Ramp panel = the triangle minus the same triangle shifted down by the panel thickness.
    shift = t / math.cos(slope)
    panel2d = tri - tri.translate([0, -shift])
    # Flat foot at the low edge instead of a knife edge (stronger, prints cleanly).
    panel2d = panel2d + m3d.CrossSection.square([3 * t, t])
    def along_y(cs, depth, y0):
        # Extrude a XZ profile along Y (from y0 to y0 + depth).
        return m3d.Manifold.extrude(cs, depth).rotate([90, 0, 0]).translate([0, y0 + depth, 0])
    trap = along_y(panel2d, inner_w, -inner_w / 2)
    cheek = along_y(tri, t, -inner_w / 2) + along_y(tri, t, inner_w / 2 - t)
    trap = trap + cheek
    # Two plate pockets, centred on the ramp, at a quarter from each side.
    for yc in (-inner_w / 4, inner_w / 4):
        pocket = m3d.Manifold.cube([p.plate_l, p.plate_w, 2 * p.plate_d], center=True)
        xm = L * 0.6
        pocket = pocket.rotate([0, -math.degrees(slope), 0]).translate([xm, yc, xm * H / L])
        trap = trap - pocket
    return trap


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
                    "plate_w", "plate_l"):
            setattr(p, key, getattr(p, key) * k)
        # Keep walls printable at small scale.
        p.wall, p.floor, p.trap_t, p.flange_t, p.plate_d = 1.2, 1.2, 1.2, 1.2, 0.6
        p.trap_gap = max(0.4, p.trap_gap * k)
        tray = build(p)
        trap = build_trap(p)
        end_x = p.length / 2 - p.taper - p.wall - p.trap_gap
        tray = tray + trap.translate([end_x - p.trap_len, 0, p.floor])
        tray = tray + trap.rotate([0, 0, 180]).translate([-(end_x - p.trap_len), 0, p.floor])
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

    trap = to_trimesh(build_trap(p))
    trap.export(f"{p.out}_waste_trap.stl")
    x, y, z = trap.extents
    print(f"{p.out}_waste_trap.stl (print 2): {x:.0f} x {y:.0f} x {z:.0f} mm, watertight={trap.is_watertight}")
    if max(x, y) > p.bed > 0:
        print("  note: the trap is wider than the bed - print it in 2 halves or rotate it diagonally")
    parts = split_parts(build(p), p)
    for i, part in enumerate(parts, 1):
        name = f"{p.out}.stl" if len(parts) == 1 else f"{p.out}_part{i}.stl"
        mesh = to_trimesh(part)
        mesh.export(name)
        x, y, z = mesh.extents
        print(f"{name}: {x:.0f} x {y:.0f} x {z:.0f} mm, watertight={mesh.is_watertight}")


if __name__ == "__main__":
    main()
