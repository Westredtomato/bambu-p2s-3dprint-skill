# bambu-p2s-3dprint-skill

**English** | [中文](./README_CN.md)

An AI agent skill and lightweight Python toolkit for **Bambu Lab P2S (0.4 mm nozzle) + AMS 2 Pro** — built from practical day-to-day 3D printing workflows, with zero third-party Python dependencies.

Once installed in an agent tool that supports `SKILL.md` (Claude Code, Cursor, Antigravity, Codex CLI, etc.), you can describe what you want in plain language and let the agent handle the full local loop:

- **Procedural desk figurines & relief prints**: pure-Python STL generation designed around layered relief so 4-color AMS prints stay at 15–35 swaps, need no supports, and finish in ~1–1.5 hours.
- **Exact-fit functional parts & display risers**: measure real bounding boxes from existing `.3mf` files and generate custom stands/organizers.
- **Binary STL watertight repair**: seal open half-edges locally in pure Python without uploading meshes to web tools.
- **Multi-plate `.3mf` merging & model adaptation**: merge small parts into a single sequential (`by object`) plate, or adapt downloaded `.stl`/`.3mf` files (from MakerWorld, Printables, Tripo, etc.) to P2S with slim tree supports and lightning infill.
- **Headless Bambu Studio CLI slicing + visual self-check**: slices silently, verifies `result.json`, extracts `Metadata/plate_1.png` for inspection, and outputs the ready-to-print `.3mf` to `~/Downloads/`.

---

## Why I Packaged This

While wiring up headless Bambu Studio CLI automation for a Bambu Lab P2S + AMS 2 Pro, I ran into a handful of non-obvious CLI quirks that took time to sort out:

1. Bambu Studio CLI **doesn't recursively resolve `inherits` / `include`** in stock JSON presets — you need pre-flattened machine, filament, and process JSONs.
2. `--export-3mf` expects a **basename relative to `--outputdir`**, not an absolute path.
3. Changing filament preview colors requires patching **both** `default_filament_colour` and `filament_colour`.
4. `stderr` prints a harmless `Invalid T command (T65535)` from P2S end G-code, so `result.json` (`return_code == 0`) is the reliable source of truth.

This repo bundles the pre-flattened P2S profiles, helper scripts, and field notes into a portable `SKILL.md` package so any agent can run the workflow out of the box.

---

## Prerequisites

- [Bambu Studio](https://bambulab.com/en/download/studio) installed locally (auto-detected on macOS/Linux/Windows, or set `BAMBU_STUDIO_BIN`)
- Python 3 (standard library only — **no** `numpy`, `trimesh`, or `PIL` needed)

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

- *"My AMS currently has red, blue, white, and yellow loaded. Design a cute desk figurine that prints in under 1.5 hours with no supports, and slice a P2S `.3mf` for me."*
- *"Repair the open edges in `~/Downloads/model.stl`, add slim tree supports at 0.16 mm layer height, and slice it for my P2S."*
- *"Merge the remaining small parts in `~/Downloads/kit.3mf` onto a single `by object` plate for P2S."*
- *"Measure the figurines in these `.3mf` files and generate a compact 6-slot tiered display stand."*

---

## Directory Structure

```text
bambu-p2s-3dprint/
├── SKILL.md                          # Workflow guide, modeling patterns, CLI gotchas & delivery checklist
├── resources/                        # Pre-flattened P2S JSON profiles (no inherits/include chains)
│   ├── machine_p2s.json
│   ├── filament_pla_base.json
│   ├── process_by_layer.json
│   └── process_by_object.json
└── scripts/
    ├── slice_p2s.py                  # Headless CLI wrapper: color mapping, slicing, preview extraction & stats
    └── repair_stl.py                 # Pure-Python binary STL watertight repair (seals open half-edges)
```
