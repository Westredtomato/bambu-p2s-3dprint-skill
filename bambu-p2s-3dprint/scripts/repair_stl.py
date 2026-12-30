#!/usr/bin/env python3
"""
Pure-Python binary STL watertight repair tool.
Detects open half-edges (missing triangles / small holes) and caps each boundary loop
with outward-facing triangles so Bambu Studio imports with 0 open edges.
"""

import math
import struct
import sys
from collections import defaultdict


def repair_stl(src_path, dst_path):
    with open(src_path, "rb") as f:
        header = f.read(80)
        n_tris = struct.unpack("<I", f.read(4))[0]
        raw = f.read()

    if len(raw) < n_tris * 50:
        sys.exit("ERROR: Input file does not look like a valid binary STL.")

    def vkey(v):
        return (round(v[0], 5), round(v[1], 5), round(v[2], 5))

    edge_count = defaultdict(int)
    key_to_v = {}
    offset = 0
    for _ in range(n_tris):
        vals = struct.unpack_from("<12fH", raw, offset)
        offset += 50
        v0 = (vals[3], vals[4], vals[5])
        v1 = (vals[6], vals[7], vals[8])
        v2 = (vals[9], vals[10], vals[11])
        k0, k1, k2 = vkey(v0), vkey(v1), vkey(v2)
        key_to_v[k0] = v0
        key_to_v[k1] = v1
        key_to_v[k2] = v2
        edge_count[(k0, k1)] += 1
        edge_count[(k1, k2)] += 1
        edge_count[(k2, k0)] += 1

    open_edges = []
    for (a, b), cnt in edge_count.items():
        rev = edge_count.get((b, a), 0)
        if cnt > rev:
            for _ in range(cnt - rev):
                open_edges.append((a, b))

    print(f"Input triangles: {n_tris}, open half-edges: {len(open_edges)}")
    if not open_edges:
        with open(dst_path, "wb") as f:
            f.write(header)
            f.write(struct.pack("<I", n_tris))
            f.write(raw)
        print("Mesh is already watertight. Copied unchanged.")
        return

    cap_next = defaultdict(list)
    for a, b in open_edges:
        cap_next[b].append(a)

    loops = []
    used = set()
    for a, b in open_edges:
        if (b, a) in used:
            continue
        loop = [b, a]
        used.add((b, a))
        cur = a
        while True:
            nxt_list = [n for n in cap_next.get(cur, []) if (cur, n) not in used]
            if not nxt_list:
                break
            nxt = nxt_list[0]
            used.add((cur, nxt))
            if nxt == loop[0]:
                break
            loop.append(nxt)
            cur = nxt
        loops.append(loop)

    new_tris = []
    for loop in loops:
        if len(loop) >= 3:
            v0 = key_to_v[loop[0]]
            for i in range(1, len(loop) - 1):
                v1 = key_to_v[loop[i]]
                v2 = key_to_v[loop[i + 1]]
                ux, uy, uz = v1[0] - v0[0], v1[1] - v0[1], v1[2] - v0[2]
                vx, vy, vz = v2[0] - v0[0], v2[1] - v0[1], v2[2] - v0[2]
                nx = uy * vz - uz * vy
                ny = uz * vx - ux * vz
                nz = ux * vy - uy * vx
                l = math.sqrt(nx * nx + ny * ny + nz * nz)
                if l > 1e-12:
                    nx, ny, nz = nx / l, ny / l, nz / l
                else:
                    nx, ny, nz = 0.0, 0.0, 1.0
                new_tris.append(
                    struct.pack(
                        "<12fH",
                        nx, ny, nz,
                        v0[0], v0[1], v0[2],
                        v1[0], v1[1], v1[2],
                        v2[0], v2[1], v2[2],
                        0,
                    )
                )

    with open(dst_path, "wb") as f:
        f.write(header)
        f.write(struct.pack("<I", n_tris + len(new_tris)))
        f.write(raw)
        for t in new_tris:
            f.write(t)

    print(f"Capped {len(loops)} boundary loop(s) with {len(new_tris)} triangle(s) -> {dst_path}")


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit("Usage: repair_stl.py <input.stl> <output_watertight.stl>")
    repair_stl(sys.argv[1], sys.argv[2])
