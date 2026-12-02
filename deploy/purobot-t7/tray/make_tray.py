#!/usr/bin/env python3
"""Parametric reusable tray for the Purobot Crystal, ready to 3D print.

Every dimension is in millimetres. The defaults are PLACEHOLDERS: measure the
original tray and set them (command-line flags or the DEFAULTS dict).

Shape: rounded-rectangle tray, tapered walls (so it stacks and the crystals
slide when the drum tips), a flat flange around the top rim, and optional
small feet. If the tray is bigger than the print bed, --split N cuts it into N
parts along its length; each seam gets a lap joint (half-thickness tongue)
to glue.

Usage:
  pip install trimesh manifold3d
  python3 make_tray.py --length 400 --width 300 --height 60 --split 2
Writes tray.stl (or tray_part1.stl, tray_part2.stl ... when split).
"""
import argparse

import manifold3d as m3d
import numpy as np
import trimesh

DEFAULTS = dict(
    length=380.0,      # outer length at the rim (excluding flange)
    width=280.0,       # outer width at the rim (excluding flange)
    height=55.0,       # total height, floor to rim
    taper=3.0,         # how much narrower the bottom is on each side
    wall=2.4,          # wall thickness (6 lines with a 0.4 mm nozzle)
    floor=2.0,         # floor thickness
    radius=18.0,       # outer corner radius at the rim
    flange=8.0,        # flange width around the rim (0 = none)
    flange_t=2.4,      # flange thickness
    split=1,           # number of parts along the length
    lap=12.0,          # lap joint length at each seam
    segments=48,       # roundness of the corners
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


def split_parts(tray, p):
    """Cut along X into p.split parts; each seam gets a half-thickness lap joint."""
    if p.split <= 1:
        return [tray]
    big = 10 * max(p.length, p.width, p.height)
    total = p.length + 2 * p.flange
    edges = [-total / 2 + i * total / p.split for i in range(p.split + 1)]
    parts = []
    for i in range(p.split):
        x0, x1 = edges[i], edges[i + 1]
        box = m3d.Manifold.cube([x1 - x0, big, big]).translate([x0, -big / 2, -big / 4])
        part = tray ^ box
        # Lap joint: the left part keeps a lower tongue past the seam, the right one
        # loses that same volume, so they overlap and can be glued.
        if i < p.split - 1:
            tongue = m3d.Manifold.cube([p.lap, big, big]).translate([x1, -big / 2, -big / 4])
            lower = m3d.Manifold.cube([big, big, p.floor / 2]).translate([-big / 2, -big / 2, 0])
            part = part + (tray ^ tongue ^ lower)
        if i > 0:
            notch = m3d.Manifold.cube([p.lap, big, p.floor / 2]).translate([x0, -big / 2, 0])
            part = part - notch
        parts.append(part)
    return parts


def to_trimesh(manifold):
    mesh = manifold.to_mesh()
    return trimesh.Trimesh(vertices=np.asarray(mesh.vert_properties)[:, :3],
                           faces=np.asarray(mesh.tri_verts), process=True)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    for key, value in DEFAULTS.items():
        ap.add_argument("--" + key, type=type(value), default=value)
    ap.add_argument("--out", default="tray")
    p = ap.parse_args()

    parts = split_parts(build(p), p)
    for i, part in enumerate(parts, 1):
        name = f"{p.out}.stl" if len(parts) == 1 else f"{p.out}_part{i}.stl"
        mesh = to_trimesh(part)
        mesh.export(name)
        x, y, z = mesh.extents
        print(f"{name}: {x:.0f} x {y:.0f} x {z:.0f} mm, watertight={mesh.is_watertight}")


if __name__ == "__main__":
    main()
