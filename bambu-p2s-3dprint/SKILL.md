---
name: bambu-p2s-3dprint
description: >-
  End-to-end 3D printing workflow for Bambu Lab P2S (0.4mm nozzle) + AMS 2 Pro:
  zero-dependency pure-Python procedural STL modeling, optional Tripo 3D API v3
  text/image/multiview-to-3D generation & print-ready conversion, STL scale
  normalization & watertight repair, multi-plate .3mf merging (by-object), and
  headless Bambu Studio CLI slicing with automatic plate preview verification.
  Use when the user asks to generate, design, repair, scale, slice, or prepare
  .stl/.3mf models for Bambu Lab P2S or AMS multi-color printing (包括文生/图生 3D
  手办、拓竹 P2S / AMS 多色建模、修模、合盘与无头 CLI 切片).
---

# Bambu Lab P2S + AMS 2 Pro Headless 3D Printing Workflow (v2.0)

This skill gives an AI agent a complete local + AI-assisted pipeline for Bambu Lab P2S (0.4 mm nozzle) + AMS 2 Pro:

**Procedural STL modeling OR Tripo 3D API v3 (text / image / multiview → STL) → Scale normalization & watertight repair → Headless Bambu Studio CLI slicing → Visual preview check (`Metadata/plate_1.png`) → Ready-to-print `~/Downloads/<model>_P2S.3mf`**

Everything runs with Python's standard library (`urllib`, `math`, `struct`, `json`, `zipfile`) — no `numpy`, `trimesh`, `requests`, or `PIL` required. Tripo 3D API integration is **optional**: without `TRIPO_API_KEY`, all local procedural modeling, repair, and slicing workflows work identically out of the box.

---

## 1. Printer Profile & General Guidelines

- **Target hardware**: Bambu Lab P2S (0.4 mm nozzle, `256 × 256 × 256 mm` build volume) + AMS 2 Pro.
- **Printer binding**: Connect your own printer in Bambu Studio's **Device** tab (via Bambu Cloud or LAN IP / Access Code / SN).
- **Safety & shared-printer etiquette**:
  - Do **not** instruct users to disassemble the nozzle, extruder, or modify low-level printer firmware/hardware settings for routine slicing tasks.
  - When printing on a shared or office printer, aim for **1–2 hour** prints by default; for jobs over 4 hours, remind the user to schedule them during off-peak hours.

---

## 2. Picking the Right Workflow: Code Modeling vs. Tripo AI 3D Generation

Route requests by geometry type instead of forcing every model through the same pipeline:

| Request Type | Recommended Route | Why |
| --- | --- | --- |
| **Chibi / desk figurines & relief coasters** (e.g., penguin, whale, astronaut, star, duck, mascot badges) | **Pure-Python procedural STL + CLI slicing** | Layered relief geometry keeps filament swaps down to 15–35, requires zero supports, and finishes in 1–1.5 hours |
| **Functional parts / display risers / stands / organizers** | **Pure-Python procedural STL + CLI slicing** | Can measure exact bounding boxes from existing `.3mf` files for millimeter-accurate fit, 0 swaps, ~1 hour print time |
| **Organic / realistic figurines, characters, photo-to-3D prints** | **Tripo 3D API v3 (`tripo_client.py`) → `normalize_stl.py` → `repair_stl.py` → `slice_p2s.py`** | Generates detailed organic meshes from text, single photo, or multiview images; flattens base, normalizes height to mm, and slices with slim tree supports |
| **Existing `.stl` / `.3mf` files** (e.g., from MakerWorld, Printables, or external generators) | **Normalize / repair / split / merge + CLI slicing** | Automatically scales to target mm, seals open edges, adapts P2S settings, adds slim tree supports, or merges plates into a single `by object` plate |

> If the user asks for an organic/photo-to-3D model and `TRIPO_API_KEY` is not configured, run `tripo_client.py check` to confirm, explain how to set `TRIPO_API_KEY`, or accept an externally downloaded `.stl`/`.3mf` file and run the local adaptation pipeline.

---

## 3. Bundled Resources & Scripts

> **Important CLI gotcha**: Bambu Studio CLI **does not recursively resolve JSON `inherits` / `include` chains**. Passing stock system preset JSONs directly to `--load-settings` will fail or silently drop parameters. All configs in `resources/` are pre-flattened for P2S — always use them instead of referencing system preset directories.

- **Pre-flattened configs** (relative to this `SKILL.md` directory):
  - `resources/machine_p2s.json` — Bambu Lab P2S 0.4 mm printer profile
  - `resources/filament_pla_base.json` — Bambu PLA Basic @BBL P2S filament template
  - `resources/process_by_layer.json` — 0.20 mm multi-color by-layer profile (no supports, 35 mm prime tower)
  - `resources/process_by_object.json` — 0.20 mm sequential by-object profile (no supports, no prime tower)
- **Helper scripts**:
  - `scripts/tripo_client.py` — Zero-dependency Tripo 3D API v3 client (`check`, `upload`, `generate`, `convert`, `status`). Supports text-to-model, image-to-model, multiview-to-model, presigned uploads, metadata caching, and print-ready STL/3MF export with `flatten_bottom`.
  - `scripts/normalize_stl.py` — Pure-Python binary/ASCII STL normalizer: inspects bbox, scales to `--target-height` or `--max-dim`, optionally rotates (`--rotate-x 90`) or gently flattens the base (`--flatten-base`), centers XY, and lays flat on `Z = 0`.
  - `scripts/repair_stl.py` — Pure-Python binary STL watertight repair tool that detects open half-edges and caps boundary loops with outward-facing triangles.
  - `scripts/slice_p2s.py` — Cross-platform wrapper around Bambu Studio CLI. Handles filament color mapping, auto-arrange, headless slicing, `.3mf` export, `Metadata/plate_1.png` extraction, and prints estimated time / weight / filament-change stats.

---

## 4. Tripo 3D API v3 → P2S End-to-End Workflow (Single-Color High-Detail Figurines)

### Configuration

Set your Tripo OpenAPI key in the shell environment (never commit API keys into files):

```bash
export TRIPO_API_KEY="your_tripo_api_key"
# Optional: override API base (default: https://openapi.tripo3d.ai/v3)
# export TRIPO_API_BASE="https://openapi.tripo3d.ai/v3"
# Optional: override default model version (default: v3.5-20261108)
# export TRIPO_MODEL="v3.5-20261108"
```

### Recommended Two-Stage Workflow (Save Credits & Avoid Re-Generating)

Tripo generation consumes API credits and takes ~30–120 seconds. Always cache metadata (`--save-meta`) so scale, support, or layer-height tweaks reuse the existing `task_id` or STL without regenerating:

1. **Generate & preview first** (or pass `--convert-out` directly if the user wants one-shot execution):
   ```bash
   # Text-to-3D (use --no-texture for faster single-color geometry when color preview isn't needed)
   python3 <SKILL_DIR>/scripts/tripo_client.py generate \
     --prompt "chibi astronaut cat sitting upright on a sturdy round base, smooth 3d printable figurine, minimal thin overhangs" \
     --preview-out /tmp/cat_tripo_preview.png \
     --save-meta /tmp/cat_meta.json

   # Image-to-3D (auto-uploads local image via presigned URL)
   python3 <SKILL_DIR>/scripts/tripo_client.py generate \
     --image ~/Desktop/pet.png \
     --preview-out /tmp/pet_tripo_preview.png \
     --save-meta /tmp/pet_meta.json

   # Multiview-to-3D
   python3 <SKILL_DIR>/scripts/tripo_client.py generate \
     --front front.png --back back.png --right right.png \
     --preview-out /tmp/mv_tripo_preview.png \
     --save-meta /tmp/mv_meta.json
   ```
   Inspect `/tmp/*_tripo_preview.png`. If the user wants a different pose/style, regenerate before converting/slicing.

2. **Convert to print-ready STL with flattened bottom & controlled polycount**:
   ```bash
   python3 <SKILL_DIR>/scripts/tripo_client.py convert \
     --input <MODEL_URL_OR_TASK_ID> \
     --out /tmp/cat_raw.stl \
     --face-limit 100000
   ```
   *(Default enables `flatten_bottom=true`, `flatten_threshold=0.01`, and `pivot_to_center_bottom=true`. You can also skip step 2 by passing `--convert-out /tmp/cat_raw.stl` directly to `generate`.)*

3. **Normalize scale (CRITICAL) & repair open edges**:
   AI-generated meshes often export in normalized units (e.g., 1–2 mm tall). Always run `normalize_stl.py` before slicing:
   ```bash
   python3 <SKILL_DIR>/scripts/normalize_stl.py \
     /tmp/cat_raw.stl /tmp/cat_80mm.stl \
     --target-height 80

   python3 <SKILL_DIR>/scripts/repair_stl.py \
     /tmp/cat_80mm.stl /tmp/cat_ready.stl
   ```
   *(If the model imports lying sideways, pass `--rotate-x 90` to `normalize_stl.py`. If the bottom still has tiny uneven feet, add `--flatten-base 0.4`.)*

4. **Slice for P2S with figurine-tuned settings**:
   ```bash
   python3 <SKILL_DIR>/scripts/slice_p2s.py \
     --mode single \
     --colors white \
     --layer-height 0.16 \
     --support tree_slim \
     --infill 12% \
     --infill-pattern lightning \
     --brim outer_only \
     --out ~/Downloads/cat_80mm_P2S.3mf \
     /tmp/cat_ready.stl
   ```

### Prompt Tips for 3D-Printable Tripo Models

- Mention **sturdy base / sitting or standing stably**, **thick limbs**, and **smooth sculpted surfaces**; avoid wispy hair, floating accessories, or paper-thin capes that fail on a 0.4 mm nozzle.
- Default figurine height: **70–100 mm** (balances crisp facial details at `0.16 mm` layer height with ~1.5–3 hour print time).

---

## 5. Common Local CLI Examples

**1. Multi-color assembly (by-layer, e.g., 4-color procedural desk figurine):**
```bash
python3 <SKILL_DIR>/scripts/slice_p2s.py \
  --mode by_layer \
  --assemble \
  --colors red,blue,white,yellow \
  --out ~/Downloads/figurine_4color_P2S.3mf \
  red.stl blue.stl white.stl yellow.stl
```

**2. Single-color functional part / display riser (fast, support-free):**
```bash
python3 <SKILL_DIR>/scripts/slice_p2s.py \
  --mode single \
  --colors blue \
  --layer-height 0.28 \
  --infill 8% \
  --infill-pattern grid \
  --out ~/Downloads/display_riser_P2S.3mf \
  stand.stl
```

**3. Inspect & normalize an external STL before slicing:**
```bash
python3 <SKILL_DIR>/scripts/normalize_stl.py input.stl --inspect-only
python3 <SKILL_DIR>/scripts/normalize_stl.py input.stl scaled.stl --target-height 85
python3 <SKILL_DIR>/scripts/repair_stl.py scaled.stl watertight.stl
```

*(Note: If Bambu Studio is installed in a non-default location, set `BAMBU_STUDIO_BIN=/path/to/BambuStudio` before running `slice_p2s.py`.)*

---

## 6. Procedural Modeling & Multi-Color Design Patterns (Pure Python)

Assume the host `python3` only has the standard library. Write geometry scripts using `math` + `struct` to emit clean binary STL files:

1. **Low-swap layered relief architecture (4-color prints in 1–1.5 hours)**:
   - **Base shell (`Z = 0.0 → 8.6 mm`)**: 100% single-color body (43 layers, **0 filament swaps**), flat back on the build plate, **support-free**.
   - **Mid-layer color blocks (`Z = 8.6 → 10.2 mm`)**: secondary color (e.g., face, belly, limbs) spanning only 1–7 layers.
   - **Top accents (`Z = 10.0 → 12.2 mm`)**: eyes, bow tie, crown, or small trim limited to the top 8–10 layers.
   - Typical result: **19–35 total filament swaps**, **65–95 min** print time, **23–35 g** total filament.
2. **Preventing floating-cantilever warnings**:
   - Keep the XY footprint of every upper accent (scarf, collar, buttons, etc.) strictly inside the layer below it, or extend it downward by `0.2 mm` into the supporting body so it merges cleanly without triggering `floating cantilever` warnings.
3. **Color palettes without black filament**:
   - If the AMS is loaded with only **Red / Blue / White / Yellow**, pick designs that read cleanly without black (e.g., blue whale, red-scarf penguin, astronaut holding a yellow star) and use **blue** as the dark anchor for eyes, outlines, or bases.

---

## 7. Bambu Studio CLI Gotchas (Field Notes)

1. **Trust `result.json`, not `stderr`**: Check `return_code == 0` in `result.json`. The common `stderr` line `Invalid T command (T65535)` comes from P2S's stock end G-code and is harmless — do not treat it as a failure.
2. **`--export-3mf` must be a filename only**: Pass only the basename (relative to `--outputdir`). Passing an absolute path causes Bambu Studio to concatenate `--outputdir` + full path and fail export.
3. **Update both filament color fields**: When patching filament JSONs, set **both** `default_filament_colour` and `filament_colour`. Updating only `default_filament_colour` leaves the preview stuck on the original default color.
4. **How to get plate previews**: Do **not** combine `--export-png` with `--slice`. Instead, slice to `.3mf` and extract `Metadata/plate_1.png` from the `.3mf` archive, then inspect it visually.
5. **Migrating `.3mf` from larger printers**: When converting a `.3mf` from a larger build volume to P2S (`256 × 256 mm`), reset `wipe_tower_x` / `wipe_tower_y` (e.g., `180, 180`) and pass `--arrange 1`.
6. **Merging multiple plates (`by object`)**: Set `print_sequence` to `"by object"`, `enable_prime_tower` to `"0"`, and pass `--arrange 1` so Bambu Studio automatically computes gantry clearance and shortest-to-tallest print order.

---

## 8. Delivery Checklist

Before handing a sliced `.3mf` back to the user:

1. **Verify slicing output**: Confirm `return_code == 0` in `result.json` and review `warning_message` (fix actionable warnings like open edges or floating cantilevers before delivery).
2. **Visual inspection**: Extract and actually view `Metadata/plate_1.png` (and Tripo's rendered preview if AI-generated) to verify geometry, orientation, colors, placement, and proportions.
3. **Deliver clearly**:
   - Save the final `.3mf` to `~/Downloads/<model>_P2S.3mf` (pass `--open` if the user wants it opened in Bambu Studio right away).
   - Report the output path, final `X × Y × Z` dimensions (mm), **estimated print time**, **total weight (and model-only weight)**, **filament swap count**, and the **AMS slot → color mapping**.
