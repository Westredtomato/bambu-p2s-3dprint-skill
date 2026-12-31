#!/usr/bin/env python3
"""
Pure-Python binary/ASCII STL normalizer for 3D printing (zero dependencies).
Designed for AI-generated meshes (e.g. Tripo 3D) that often export in normalized
or arbitrary units, off-center, rotated, or slightly uneven at the base.

Capabilities:
  - Inspect bounding box (X x Y x Z mm) and triangle count
  - Uniformly scale to --target-height, --max-dim, or --scale
  - Optional Euler rotation (--rotate-x / --rotate-y / --rotate-z in degrees)
  - Optional gentle flat-base clamp (--flatten-base <mm>) to improve bed adhesion
  - Center XY at (0, 0) and lay flat on Z = 0 by default
  - Warn if final model exceeds Bambu Lab P2S build volume (256 x 256 x 256 mm)
"""

import argparse
import math
import os
import struct
import sys

P2S_BUILD_MM = (256.0, 256.0, 256.0)


def read_stl_triangles(path):
    """Read binary or ASCII STL into a list of ((x0,y0,z0), (x1,y1,z1), (x2,y2,z2))."""
    with open(path, "rb") as f:
        data = f.read()

    if len(data) >= 84:
        n_tris = struct.unpack_from("<I", data, 80)[0]
        if len(data) == 84 + n_tris * 50:
            tris = []
            offset = 84
            for _ in range(n_tris):
                vals = struct.unpack_from("<12fH", data, offset)
                offset += 50
                tris.append((
                    (vals[3], vals[4], vals[5]),
                    (vals[6], vals[7], vals[8]),
                    (vals[9], vals[10], vals[11]),
                ))
            return tris

    # Fallback: ASCII STL parser
    try:
        text = data.decode("utf-8", errors="strict")
    except UnicodeDecodeError:
        sys.exit(f"ERROR: {path} is neither a valid binary STL nor a valid ASCII STL.")

    tris = []
    cur = []
    for line in text.splitlines():
        s = line.strip()
        if s.lower().startswith("vertex "):
            parts = s.split()
            if len(parts) >= 4:
                cur.append((float(parts[1]), float(parts[2]), float(parts[3])))
                if len(cur) == 3:
                    tris.append((cur[0], cur[1], cur[2]))
                    cur = []
    if not tris:
        sys.exit(f"ERROR: No triangles parsed from STL file: {path}")
    return tris


def compute_bbox(tris):
    min_x = min_y = min_z = float("inf")
    max_x = max_y = max_z = float("-inf")
    for v0, v1, v2 in tris:
        for x, y, z in (v0, v1, v2):
            if x < min_x:
                min_x = x
            if x > max_x:
                max_x = x
            if y < min_y:
                min_y = y
            if y > max_y:
                max_y = y
            if z < min_z:
                min_z = z
            if z > max_z:
                max_z = z
    return (min_x, min_y, min_z), (max_x, max_y, max_z)


def make_rotation_matrix(rx_deg, ry_deg, rz_deg):
    rx, ry, rz = math.radians(rx_deg), math.radians(ry_deg), math.radians(rz_deg)
    cx, sx = math.cos(rx), math.sin(rx)
    cy, sy = math.cos(ry), math.sin(ry)
    cz, sz = math.cos(rz), math.sin(rz)

    # R = Rz * Ry * Rx
    r00 = cz * cy
    r01 = cz * sy * sx - sz * cx
    r02 = cz * sy * cx + sz * sx
    r10 = sz * cy
    r11 = sz * sy * sx + cz * cx
    r12 = sz * sy * cx - cz * sx
    r20 = -sy
    r21 = cy * sx
    r22 = cy * cx
    return (
        (r00, r01, r02),
        (r10, r11, r12),
        (r20, r21, r22),
    )


def apply_rotation(tris, rx_deg, ry_deg, rz_deg):
    if rx_deg == 0.0 and ry_deg == 0.0 and rz_deg == 0.0:
        return tris
    m = make_rotation_matrix(rx_deg, ry_deg, rz_deg)
    r0, r1, r2 = m

    def rot(v):
        x, y, z = v
        return (
            r0[0] * x + r0[1] * y + r0[2] * z,
            r1[0] * x + r1[1] * y + r1[2] * z,
            r2[0] * x + r2[1] * y + r2[2] * z,
        )

    return [(rot(v0), rot(v1), rot(v2)) for v0, v1, v2 in tris]


def write_binary_stl(path, tris, header_text="Normalized by bambu-p2s-3dprint"):
    path = os.path.abspath(os.path.expanduser(path))
    parent = os.path.dirname(path)
    if parent:
        os.makedirs(parent, exist_ok=True)
    header = header_text.encode("ascii", errors="ignore")[:80].ljust(80, b"\x00")
    out_chunks = [header, struct.pack("<I", len(tris))]
    for v0, v1, v2 in tris:
        ux, uy, uz = v1[0] - v0[0], v1[1] - v0[1], v1[2] - v0[2]
        vx, vy, vz = v2[0] - v0[0], v2[1] - v0[1], v2[2] - v0[2]
        nx = uy * vz - uz * vy
        ny = uz * vx - ux * vz
        nz = ux * vy - uy * vx
        length = math.sqrt(nx * nx + ny * ny + nz * nz)
        if length > 1e-12:
            nx, ny, nz = nx / length, ny / length, nz / length
        else:
            nx, ny, nz = 0.0, 0.0, 1.0
        out_chunks.append(
            struct.pack(
                "<12fH",
                nx, ny, nz,
                v0[0], v0[1], v0[2],
                v1[0], v1[1], v1[2],
                v2[0], v2[1], v2[2],
                0,
            )
        )
    with open(path, "wb") as f:
        f.write(b"".join(out_chunks))
    return path


def main():
    ap = argparse.ArgumentParser(
        description="Normalize STL scale, orientation, and bed placement for Bambu Lab P2S."
    )
    ap.add_argument("input", help="Input .stl file (binary or ASCII)")
    ap.add_argument("output", nargs="?", default=None, help="Output binary .stl path (omit with --inspect-only)")
    ap.add_argument("--inspect-only", action="store_true", help="Print bounding box and triangle count only")

    scale_grp = ap.add_mutually_exclusive_group()
    scale_grp.add_argument("--target-height", type=float, default=None,
                           help="Uniformly scale model so Z height equals this value in mm (e.g. 80)")
    scale_grp.add_argument("--max-dim", type=float, default=None,
                           help="Uniformly scale model so max(X, Y, Z) equals this value in mm (e.g. 100)")
    scale_grp.add_argument("--scale", type=float, default=None,
                           help="Explicit uniform scale multiplier")

    ap.add_argument("--rotate-x", type=float, default=0.0, help="Rotate around X axis in degrees (e.g. 90)")
    ap.add_argument("--rotate-y", type=float, default=0.0, help="Rotate around Y axis in degrees")
    ap.add_argument("--rotate-z", type=float, default=0.0, help="Rotate around Z axis in degrees")
    ap.add_argument("--flatten-base", type=float, default=0.0,
                    help="Clamp vertices within this height (mm) from the bottom onto Z=0 for better bed adhesion")
    ap.add_argument("--no-center", action="store_true", help="Do not center XY at (0, 0)")
    ap.add_argument("--no-lay-flat", action="store_true", help="Do not shift min_z to 0.0")
    args = ap.parse_args()

    src = os.path.abspath(os.path.expanduser(args.input))
    if not os.path.isfile(src):
        sys.exit(f"ERROR: Input STL not found: {src}")

    tris = read_stl_triangles(src)
    bmin, bmax = compute_bbox(tris)
    sx, sy, sz = bmax[0] - bmin[0], bmax[1] - bmin[1], bmax[2] - bmin[2]
    print(f"INPUT:     {src}")
    print(f"TRIANGLES: {len(tris)}")
    print(f"BEFORE:    {sx:.2f} x {sy:.2f} x {sz:.2f} mm (Z: {bmin[2]:.2f} .. {bmax[2]:.2f})")

    if args.inspect_only:
        return

    if not args.output:
        sys.exit("ERROR: Output STL path is required unless --inspect-only is set.")

    # 1. Rotation first (so --target-height applies to the upright Z axis)
    tris = apply_rotation(tris, args.rotate_x, args.rotate_y, args.rotate_z)
    bmin, bmax = compute_bbox(tris)
    sx, sy, sz = bmax[0] - bmin[0], bmax[1] - bmin[1], bmax[2] - bmin[2]

    # 2. Uniform scaling
    factor = 1.0
    if args.target_height is not None:
        if sz <= 1e-9:
            sys.exit("ERROR: Model has zero Z height; cannot scale by --target-height.")
        factor = args.target_height / sz
    elif args.max_dim is not None:
        md = max(sx, sy, sz)
        if md <= 1e-9:
            sys.exit("ERROR: Model has zero extent; cannot scale by --max-dim.")
        factor = args.max_dim / md
    elif args.scale is not None:
        factor = args.scale
    elif max(sx, sy, sz) < 5.0:
        print(
            "WARNING: Model max dimension is < 5 mm (likely normalized AI units). "
            "Pass --target-height (e.g. 80) or --max-dim to scale for 3D printing.",
            file=sys.stderr,
        )

    if factor != 1.0:
        tris = [
            (
                (v0[0] * factor, v0[1] * factor, v0[2] * factor),
                (v1[0] * factor, v1[1] * factor, v1[2] * factor),
                (v2[0] * factor, v2[1] * factor, v2[2] * factor),
            )
            for v0, v1, v2 in tris
        ]
        bmin, bmax = compute_bbox(tris)

    # 3. Center XY and lay flat on Z=0
    dx = -(bmin[0] + bmax[0]) / 2.0 if not args.no_center else 0.0
    dy = -(bmin[1] + bmax[1]) / 2.0 if not args.no_center else 0.0
    dz = -bmin[2] if not args.no_lay_flat else 0.0
    if dx != 0.0 or dy != 0.0 or dz != 0.0:
        tris = [
            (
                (v0[0] + dx, v0[1] + dy, v0[2] + dz),
                (v1[0] + dx, v1[1] + dy, v1[2] + dz),
                (v2[0] + dx, v2[1] + dy, v2[2] + dz),
            )
            for v0, v1, v2 in tris
        ]

    # 4. Optional flat-base clamp (keeps manifold topology intact)
    if args.flatten_base > 0.0:
        cut = args.flatten_base

        def clamp_v(v):
            return (v[0], v[1], 0.0) if v[2] <= cut else (v[0], v[1], v[2] - cut)

        tris = [(clamp_v(v0), clamp_v(v1), clamp_v(v2)) for v0, v1, v2 in tris]

    bmin2, bmax2 = compute_bbox(tris)
    fx, fy, fz = bmax2[0] - bmin2[0], bmax2[1] - bmin2[1], bmax2[2] - bmin2[2]
    saved = write_binary_stl(args.output, tris)
    print(f"SCALE:     {factor:.4f}x")
    print(f"AFTER:     {fx:.2f} x {fy:.2f} x {fz:.2f} mm (Z: {bmin2[2]:.2f} .. {bmax2[2]:.2f})")
    print(f"OUTPUT:    {saved}")

    if fx > P2S_BUILD_MM[0] or fy > P2S_BUILD_MM[1] or fz > P2S_BUILD_MM[2]:
        print(
            f"WARNING: Final model ({fx:.1f} x {fy:.1f} x {fz:.1f} mm) exceeds "
            f"Bambu Lab P2S build volume ({P2S_BUILD_MM[0]:.0f} x {P2S_BUILD_MM[1]:.0f} x {P2S_BUILD_MM[2]:.0f} mm)!",
            file=sys.stderr,
        )


if __name__ == "__main__":
    main()
