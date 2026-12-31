#!/usr/bin/env python3
"""
Portable Bambu Lab P2S CLI slicer wrapper for the bambu-p2s-3dprint skill.
Handles flattened JSON loading, dual-field filament color patching,
Bambu Studio headless slicing, result.json verification, and plate_1.png extraction.
"""

import argparse
import json
import os
import platform
import shutil
import subprocess
import sys
import tempfile
import zipfile

SKILL_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RES_DIR = os.path.join(SKILL_DIR, "resources")


def find_bambu_bin():
    env_bin = os.environ.get("BAMBU_STUDIO_BIN")
    if env_bin and os.path.exists(env_bin):
        return env_bin

    candidates = [
        "/Applications/BambuStudio.app/Contents/MacOS/BambuStudio",
        r"C:\Program Files\Bambu Studio\bambu-studio.exe",
        r"C:\Program Files\Bambu Studio\BambuStudio.exe",
        "/usr/bin/bambu-studio",
        "/usr/local/bin/bambu-studio",
    ]
    for path in candidates:
        if os.path.exists(path):
            return path

    for name in ("bambu-studio", "BambuStudio"):
        found = shutil.which(name)
        if found:
            return found

    return None

COLOR_MAP = {
    "red": "#E52521",
    "红": "#E52521",
    "blue": "#1E88E5",
    "蓝": "#1E88E5",
    "white": "#FFFFFF",
    "白": "#FFFFFF",
    "yellow": "#F7C600",
    "黄": "#F7C600",
    "black": "#1A1A1A",
    "黑": "#1A1A1A",
    "green": "#2E9E47",
    "绿": "#2E9E47",
    "orange": "#F57C00",
    "橙": "#F57C00",
    "gray": "#9E9E9E",
    "grey": "#9E9E9E",
    "灰": "#9E9E9E",
    "pink": "#F06292",
    "粉": "#F06292",
}


def resolve_color(c):
    c = c.strip()
    if c.startswith("#") and len(c) in (7, 9):
        return c
    return COLOR_MAP.get(c.lower(), "#1E88E5")


def main():
    ap = argparse.ArgumentParser(description="Slice STL/3MF files for Bambu Lab P2S via CLI.")
    ap.add_argument("inputs", nargs="+", help="Input .stl or .3mf files")
    ap.add_argument("--out", required=True, help="Output .3mf file path (e.g. ~/Downloads/model_P2S.3mf)")
    ap.add_argument("--colors", default="white", help="Comma-separated colors (e.g. red,blue,white,yellow or #HEX)")
    ap.add_argument("--mode", choices=["single", "by_layer", "by_object"], default="single",
                    help="Printing mode: single (no tower), by_layer (35mm tower), by_object (no tower, sequential)")
    ap.add_argument("--assemble", action="store_true", help="Merge multiple STLs into a single multi-color assembly")
    ap.add_argument("--layer-height", default=None, help="Override layer height (e.g. 0.16, 0.20, 0.28)")
    ap.add_argument("--infill", default=None, help="Override sparse infill density (e.g. 8%%, 12%%, 15%%)")
    ap.add_argument("--infill-pattern", default=None, help="Override sparse infill pattern (e.g. gyroid, grid, lightning)")
    ap.add_argument("--support", choices=["none", "tree_auto", "tree_slim"], default="none",
                    help="Support mode: none, tree_auto, or tree_slim")
    ap.add_argument("--support-build-plate-only", action="store_true", help="Restrict supports to build plate only")
    ap.add_argument("--brim", choices=["no_brim", "outer_only", "auto_brim"], default=None, help="Override brim type")
    ap.add_argument("--preview-out", default=None, help="Optional path to copy extracted Metadata/plate_1.png")
    ap.add_argument("--open", action="store_true", dest="open_app", help="Open output .3mf in Bambu Studio after slicing")
    args = ap.parse_args()

    bambu_bin = find_bambu_bin()
    if not bambu_bin:
        sys.exit(
            "ERROR: Bambu Studio binary not found. Install Bambu Studio or set BAMBU_STUDIO_BIN."
        )

    out_path = os.path.abspath(os.path.expanduser(args.out))
    os.makedirs(os.path.dirname(out_path), exist_ok=True)
    out_filename = os.path.basename(out_path)

    with tempfile.TemporaryDirectory(prefix="p2s_slice_") as tmp:
        # 1. Build process JSON
        base_proc_file = "process_by_layer.json" if args.mode == "by_layer" else "process_by_object.json"
        proc = json.load(open(os.path.join(RES_DIR, base_proc_file), "r", encoding="utf-8"))

        if args.mode == "single":
            proc["print_sequence"] = "by layer"
            proc["enable_prime_tower"] = "0"
        elif args.mode == "by_object":
            proc["print_sequence"] = "by object"
            proc["enable_prime_tower"] = "0"
        elif args.mode == "by_layer":
            proc["print_sequence"] = "by layer"
            proc["enable_prime_tower"] = "1"

        if args.layer_height:
            proc["layer_height"] = str(args.layer_height)
            if float(args.layer_height) >= 0.24:
                proc["initial_layer_print_height"] = "0.24"
        if args.infill:
            proc["sparse_infill_density"] = args.infill
        if args.infill_pattern:
            proc["sparse_infill_pattern"] = args.infill_pattern
        if args.support == "none":
            proc["enable_support"] = "0"
        else:
            proc["enable_support"] = "1"
            proc["support_type"] = "tree(auto)"
            proc["support_style"] = "tree_slim" if args.support == "tree_slim" else "default"
            proc["support_on_build_plate_only"] = "1" if args.support_build_plate_only else "0"
        if args.brim:
            proc["brim_type"] = args.brim

        proc_path = os.path.join(tmp, "process.json")
        json.dump(proc, open(proc_path, "w", encoding="utf-8"), indent=2)

        # 2. Build filament JSONs (update BOTH default_filament_colour and filament_colour!)
        base_fila = json.load(open(os.path.join(RES_DIR, "filament_pla_base.json"), "r", encoding="utf-8"))
        color_list = [resolve_color(c) for c in args.colors.split(",") if c.strip()]
        if not color_list:
            color_list = ["#FFFFFF"]

        fila_paths = []
        for idx, hexcol in enumerate(color_list, start=1):
            fd = dict(base_fila)
            fd["default_filament_colour"] = [hexcol]
            fd["filament_colour"] = [hexcol]
            fp = os.path.join(tmp, f"fila_{idx}.json")
            json.dump(fd, open(fp, "w", encoding="utf-8"), indent=2)
            fila_paths.append(fp)

        # 3. Invoke Bambu Studio CLI
        machine_path = os.path.join(RES_DIR, "machine_p2s.json")
        cmd = [
            bambu_bin,
            "--load-settings", f"{machine_path};{proc_path}",
            "--load-filaments", ";".join(fila_paths),
        ]
        if len(args.inputs) > 1 or len(fila_paths) > 1:
            ids = [str(min(i + 1, len(fila_paths))) for i in range(len(args.inputs))]
            cmd += ["--load-filament-ids", ",".join(ids)]
        if args.assemble:
            cmd.append("--assemble")

        cmd += [
            "--arrange", "1",
            "--slice", "0",
            "--outputdir", tmp,
            "--export-3mf", out_filename,
        ] + [os.path.abspath(os.path.expanduser(p)) for p in args.inputs]

        res = subprocess.run(cmd, capture_output=True, text=True)
        result_json_path = os.path.join(tmp, "result.json")
        if not os.path.exists(result_json_path):
            print(res.stdout)
            print(res.stderr, file=sys.stderr)
            sys.exit(f"ERROR: Slicing failed (exit={res.returncode}), no result.json produced.")

        rj = json.load(open(result_json_path, "r", encoding="utf-8"))
        rc = rj.get("return_code", -1)
        if rc != 0:
            print(json.dumps(rj, indent=2, ensure_ascii=False))
            sys.exit(f"ERROR: Bambu Studio returned return_code={rc}")

        exported = os.path.join(tmp, out_filename)
        shutil.copy2(exported, out_path)

        # 4. Extract Metadata/plate_1.png
        preview_dst = args.preview_out or (os.path.splitext(out_path)[0] + "_preview.png")
        preview_dst = os.path.abspath(os.path.expanduser(preview_dst))
        with zipfile.ZipFile(out_path, "r") as zf:
            if "Metadata/plate_1.png" in zf.namelist():
                with open(preview_dst, "wb") as pf:
                    pf.write(zf.read("Metadata/plate_1.png"))

        # 5. Print concise summary
        plate = rj["sliced_plates"][0]
        tot_g = sum(f["total_used_g"] for f in plate["filaments"])
        main_g = sum(f["main_used_g"] for f in plate["filaments"])
        print(f"SUCCESS: {out_path}")
        print(f"PREVIEW: {preview_dst}")
        print(f"TIME:    {plate['total_predication'] / 60.0:.1f} min")
        print(f"CHANGES: {plate['filament_change_times']}")
        print(f"WEIGHT:  {tot_g:.2f} g (main: {main_g:.2f} g)")
        if plate.get("warning_message"):
            print(f"WARNING: {plate['warning_message']}")
        for f in plate["filaments"]:
            col = color_list[f["id"] - 1] if f["id"] - 1 < len(color_list) else "?"
            print(f"  Slot {f['id']} ({col}): total={f['total_used_g']:.2f}g, main={f['main_used_g']:.2f}g")

    if args.open_app:
        system = platform.system()
        if system == "Darwin":
            subprocess.run(["open", "-a", "BambuStudio", out_path], check=False)
        elif system == "Windows":
            os.startfile(out_path)  # type: ignore[attr-defined]
        else:
            subprocess.run(["xdg-open", out_path], check=False)


if __name__ == "__main__":
    main()
