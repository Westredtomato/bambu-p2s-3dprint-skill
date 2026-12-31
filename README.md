# bambu-p2s-3dprint-skill (v2.0)

**English** | [中文](./README_CN.md)

An AI agent skill and lightweight Python toolkit for **Bambu Lab P2S (0.4 mm nozzle) + AMS 2 Pro** — built from practical day-to-day 3D printing workflows, with **zero third-party Python dependencies**.

**New in v2.0**: Built-in **Tripo 3D API v3** integration (`text-to-model`, `image-to-model`, `multiview-to-model`, and print-ready `models/convert` with automatic bottom flattening) plus pure-Python STL scale normalization — turning a text prompt or photo into a sliced, ready-to-print P2S `.3mf` end to end. Tripo integration is completely optional: without `TRIPO_API_KEY`, all local workflows work identically out of the box.

Once installed in an agent tool that supports `SKILL.md` (Claude Code, Cursor, Antigravity, Codex CLI, etc.), you can describe what you want in plain language and let the agent handle the full loop:

- **AI Text / Image / Multiview → P2S `.3mf` (v2.0)**: generate high-detail organic figurines via Tripo 3D API v3, preview the render, export flattened-base STL, normalize height in mm, seal open edges, and slice with `0.16 mm` + slim tree supports + lightning infill.
- **Procedural desk figurines & relief prints**: pure-Python STL generation designed around layered relief so 4-color AMS prints stay at 15–35 swaps, need no supports, and finish in ~1–1.5 hours.
- **Exact-fit functional parts & display risers**: measure real bounding boxes from existing `.3mf` files and generate custom stands/organizers.
- **STL scale normalization & watertight repair**: inspect bbox, scale to exact mm height, lay flat on `Z = 0`, and seal open half-edges locally in pure Python without uploading meshes to web tools.
- **Multi-plate `.3mf` merging & model adaptation**: merge small parts into a single sequential (`by object`) plate, or adapt downloaded `.stl`/`.3mf` files (from MakerWorld, Printables, Tripo, etc.) to P2S.
- **Headless Bambu Studio CLI slicing + visual self-check**: slices silently, verifies `result.json`, extracts `Metadata/plate_1.png` for inspection, and outputs the ready-to-print `.3mf` to `~/Downloads/`.

---

## Why I Packaged This

While wiring up headless Bambu Studio CLI automation for a Bambu Lab P2S + AMS 2 Pro, I ran into a handful of non-obvious CLI quirks that took time to sort out:

1. Bambu Studio CLI **doesn't recursively resolve `inherits` / `include`** in stock JSON presets — you need pre-flattened machine, filament, and process JSONs.
2. `--export-3mf` expects a **basename relative to `--outputdir`**, not an absolute path.
3. Changing filament preview colors requires patching **both** `default_filament_colour` and `filament_colour`.
4. `stderr` prints a harmless `Invalid T command (T65535)` from P2S end G-code, so `result.json` (`return_code == 0`) is the reliable source of truth.
5. AI-generated meshes often export in normalized units (1–2 mm) or with uneven bases — combining Tripo v3's `flatten_bottom` export with local `normalize_stl.py` + `repair_stl.py` makes them reliably printable.

This repo bundles the pre-flattened P2S profiles, helper scripts, and field notes into a portable `SKILL.md` package so any agent can run the workflow out of the box.

---

## Prerequisites

- [Bambu Studio](https://bambulab.com/en/download/studio) installed locally (auto-detected on macOS/Linux/Windows, or set `BAMBU_STUDIO_BIN`)
- Python 3 (standard library only — **no** `numpy`, `trimesh`, `requests`, or `PIL` needed)
- *(Optional, for AI text/image-to-3D)* A [Tripo 3D API](https://developers.tripo3d.ai) key exported as `TRIPO_API_KEY` *(note: Tripo Developer API credits are billed separately from Tripo Studio web subscriptions)*:

```bash
export TRIPO_API_KEY="your_tripo_api_key"
# Optional: override API base (defaults to https://openapi.tripo3d.ai/v3)
# export TRIPO_API_BASE="https://openapi.tripo3d.ai/v3"
```

---

## Installation

Copy the `bambu-p2s-3dprint/` folder into your agent's skills directory.

For example, in **Claude Code** (`~/.claude/skills/`):

```bash
git clone https://github.com/Westredtomato/bambu-p2s-3dprint-skill.git /tmp/bambu-p2s-3dprint-skill \
  && mkdir -p ~/.claude/skills \
  && rm -rf ~/.claude/skills/bambu-p2s-3dprint \
  && cp -R /tmp/bambu-p2s-3dprint-skill/bambu-p2s-3dprint ~/.claude/skills/ \
  && rm -rf /tmp/bambu-p2s-3dprint-skill
```

For **Antigravity** (`~/.gemini/config/skills/`):

```bash
git clone https://github.com/Westredtomato/bambu-p2s-3dprint-skill.git /tmp/bambu-p2s-3dprint-skill \
  && mkdir -p ~/.gemini/config/skills \
  && rm -rf ~/.gemini/config/skills/bambu-p2s-3dprint \
  && cp -R /tmp/bambu-p2s-3dprint-skill/bambu-p2s-3dprint ~/.gemini/config/skills/ \
  && rm -rf /tmp/bambu-p2s-3dprint-skill
```

Start a new conversation after installing and the skill will be picked up automatically.

---

## Example Prompts

- *"Use Tripo to generate an 80 mm tall chibi samurai cat figurine with a flat base, let me check the preview, then slice it for P2S with white PLA and slim tree supports."*
- *"Turn `~/Desktop/my_dog.png` into a 90 mm desk figurine via Tripo and slice a ready-to-print P2S `.3mf`."*
- *"My AMS currently has red, blue, white, and yellow loaded. Design a cute desk figurine that prints in under 1.5 hours with no supports, and slice a P2S `.3mf` for me."*
- *"Repair the open edges in `~/Downloads/model.stl`, scale it to 85 mm tall, add slim tree supports at 0.16 mm layer height, and slice it for my P2S."*
- *"Merge the remaining small parts in `~/Downloads/kit.3mf` onto a single `by object` plate for P2S."*

---

## Directory Structure

```text
bambu-p2s-3dprint/
├── SKILL.md                          # Workflow guide, Tripo + procedural routing, CLI gotchas & delivery checklist
├── resources/                        # Pre-flattened P2S JSON profiles (no inherits/include chains)
│   ├── machine_p2s.json
│   ├── filament_pla_base.json
│   ├── process_by_layer.json
│   └── process_by_object.json
└── scripts/
    ├── tripo_client.py               # Zero-dependency Tripo 3D API v3 client (text/image/multiview -> STL/3MF)
    ├── normalize_stl.py              # Pure-Python STL scale normalizer, rotation, flat-base clamp & Z=0 placement
    ├── repair_stl.py                 # Pure-Python binary STL watertight repair (seals open half-edges)
    └── slice_p2s.py                  # Headless CLI wrapper: color mapping, slicing, preview extraction & stats
```
