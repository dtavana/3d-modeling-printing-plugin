---
name: bambu-lab-printing
description: Prepares, slices, verifies, prints, monitors, and troubleshoots FDM jobs on Bambu Lab 3D printers using any available Bambu MCP server, Bambu Studio or OrcaSlicer CLI, or guided manual workflow. Handles live printer/AMS/HMS checks, plate/nozzle/filament matching, strict pre-print safety confirmations, camera/progress monitoring, and post-print troubleshooting. Don't use for parametric CAD modeling or modifying source CAD geometry (use the `cad-3d-printing` skill instead), resin/SLA workflows, or non-Bambu printer firmware control.
license: MIT
compatibility: Tool-agnostic Bambu Lab printing skill. Adapts to any user-installed Bambu MCP server, Bambu Studio or OrcaSlicer CLI, or guided manual workflow. Does not hardcode MCP tool names or credentials.
metadata:
  author: dtavana
  version: "1.0.0"
  repository: https://github.com/dtavana/3d-modeling-printing-plugin
---

# Bambu Lab Slicing, Printing & Monitoring

Safely move a verified 3D model (`.3mf`, `.stl`, `.step`) onto a Bambu Lab FDM printer — verifying filament, nozzle, plate, and chamber readiness first, enforcing human confirmation before physical machine actions, and closing the loop back to CAD tolerances when needed.

## Core Safety & Verification Principles

- **Hard physical confirmation gate:** **NEVER** start a print, heat the nozzle or bed, move axes or home, load/unload AMS filament, start filament drying, or send raw G-code without explicit user confirmation summarizing the target printer and exact verified parameters.
- **Read before acting:** Always query live printer telemetry (state, temperatures, HMS diagnostics, active nozzle config, loaded AMS trays + external spool, and chamber camera when available) before slicing, uploading, or proposing a print start.
- **Credential hygiene:** Never echo, print, log, or write printer LAN access codes, serial numbers, IP credentials, or cloud tokens into chat messages or workspace files.
- **Honest telemetry discipline:** Never report a print as started, paused, skipped, or finished unless confirmed directly from live printer state. Never guess printer model, build plate, or loaded filament — surface configured vs. unverified hardware clearly.
- **Tool-agnostic adaptation:** Discover whatever Bambu MCP tools or slicer CLIs (Bambu Studio / OrcaSlicer) are available in the environment, or fall back cleanly to step-by-step Bambu Studio instructions. Never invent unavailable tools.

---

## Quick Routing

| User Goal | Load Reference |
| --- | --- |
| Check printer status, AMS trays, HMS errors, or chamber camera | Stage 0 read-only flow below (plus [`references/printer-control-and-safety.md`](references/printer-control-and-safety.md) if troubleshooting connectivity) |
| Slice, orient, configure supports/brim, or map AMS filament for `.3mf`/`.stl`/`.step` | [`references/slicing-and-ams.md`](references/slicing-and-ams.md) |
| Upload, start, pause, resume, skip object, cancel, dry filament, or run fleet control | [`references/printer-control-and-safety.md`](references/printer-control-and-safety.md) |
| Diagnose print defect, adhesion failure, or post-print fit error | [`references/print-troubleshooting.md`](references/print-troubleshooting.md) (route dimensional CAD fixes back to `cad-3d-printing`) |

---

## Stage 0 — Discover Tools & Read Live Printer State

1. **Detect available interfaces:** Identify connected Bambu MCP tools (status, camera, AMS, FTP/files, print control) and any local slicer CLI (Bambu Studio / OrcaSlicer) or mesh utility.
2. **Identify the target printer unambiguously:** If more than one printer is configured, ask the user which printer to target before any mutating or print-prep decision.
3. **Read current state (safe read-only inspection):**
   - Printer model, current state (`IDLE`, `RUNNING`, `PAUSE`, `FINISH`, `FAILED`), and active job progress if printing
   - Active HMS warnings/faults (explain any active codes plainly)
   - Current nozzle size/type (note when nozzle metadata is user-configured rather than hardware-sensed) and configured build plate
   - Loaded **AMS trays** and **external spool** (material family, color, remaining status, humidity/drying if reported)
   - **Chamber camera snapshot** (if available) to verify whether the build plate is physically clear or inspect an active print

---

## Stage 1 — File & Slicing Preparation

Read [`references/slicing-and-ams.md`](references/slicing-and-ams.md) before configuring slicing or verifying printable files — it includes the **PLA / PETG / TPU slicing playbook** (heat-creep venting, Smooth PEI glue release layers, non-crossing infill, PLA↔PETG support interfaces, and AMS drying checks).

1. **Check input geometry & scale:** Confirm `.3mf` (preferred) or `.stl`/`.step` bounds in `mm` fit the target printer's printable volume and look manifold/intact. Note `.3mf` plate count and target plate index when multiple plates exist.
2. **Verify print intent & material playbook:** Start from the stock system process preset and justify every override from first principles rather than inheriting user-saved presets silently; align orientation, wall loops (`3–6`), non-crossing infill (`Gyroid` / `Cross Hatch`), seam placement, supports, cooling/aux fan, and brim/mouse-ears with the part's loads and filament (**PLA**, **PETG**, or **TPU**; confirm specs explicitly if printing another engineering filament).
3. **Match filament, nozzle & plate:**
   - Map sliced filament requirement to an actual loaded AMS tray or external spool (flag mismatches, low remaining filament, soft TPU in AMS paths, or unverified drying for PETG/TPU; verify multi-spool AMS temp limits before drying).
   - Confirm sliced nozzle diameter/type and physical build plate type (including glue release layer on Smooth PEI for PETG/TPU).
4. **Verify sliced output:**
   - When slicing via CLI or inspecting a `.gcode.3mf`, check sliced metadata (`printer_model`, `nozzle_diameter`, nozzle material/flow type, `filament_type`, nozzle/bed temps, estimated print time, filament weight) and audit actual sliced G-code `; FEATURE:` blocks and `F` extrusion feedrates (e.g., verifying brim absence and actual speed overrides) to rule out profile mismatches or silent drops.
   - For CLI-generated `.3mf` deliverables meant to open in Bambu Studio / OrcaSlicer GUI, keep raw CAD `.3mf`, clean Prepare-ready project `.3mf`, and pre-sliced `.gcode.3mf` deliverables separate; verify `print_settings_id` (real base system preset) and `different_settings_to_system` in `Metadata/project_settings.config`; and confirm overrides survive a **zero-override round-trip slice** via [`scripts/verify_3mf.py`](scripts/verify_3mf.py) when a slicer CLI is available (see [`references/slicing-and-ams.md`](references/slicing-and-ams.md)). For multi-part or multi-material projects, prefer delivering a single multi-plate Prepare-ready project `.3mf` (grouping parts onto separate named plates by material/print stage) rather than separate per-plate `.3mf` files, splitting into separate `.3mf` files only when plates require different nozzle diameters, incompatible global layer heights, or the user explicitly asks for separate files.
   - If no slicer CLI is available, guide the user cleanly through the exact checks inside Bambu Studio / OrcaSlicer.

---

## Stage 2 — Pre-Print Safety Gate (Mandatory)

Before launching **any** print (even on an idle printer with a ready file):

1. **Inspect chamber camera** (if available) for leftover prints, purge lines, calibration strips, or debris on the plate.
2. **Check active HMS status** — stop and resolve critical warnings before proceeding.
3. **Present a concise Pre-Print Confirmation Summary and wait for explicit user approval:**
   - **Target printer:** Name & model
   - **Job & plate:** Filename + plate index (for multi-plate `.3mf`)
   - **Filament mapping:** Material, color, and exact AMS slot (or external spool)
   - **Hardware config:** Nozzle diameter/type + expected build plate type (noting what telemetry confirms vs. what the user must verify physically)
   - **Estimates:** Print time & filament mass/length
   - **Plate clearance check:** What the camera shows (or `Not available — confirm plate is clear`) + reminder to stay nearby or inspect the first layer

**Stop and wait** for the user's explicit confirmation (`Yes, start print` / clear approval) before calling any upload-and-start or print-launch action.

---

## Stage 3 — Upload, Start & Monitor

Read [`references/printer-control-and-safety.md`](references/printer-control-and-safety.md) before mutating printer state.

1. **Upload & start:** Execute only after Stage 2 approval. Immediately query live telemetry to confirm the job actually entered preparing/printing status before reporting success.
2. **Progress & camera monitoring:** Report current stage, percent complete, current/total layer, ETA, nozzle/bed/chamber temps, HMS alerts, and chamber camera observations honestly.
3. **Mid-print interventions:**
   - **Pause / Resume / Skip Loose Object:** Confirm exact target printer (and exact object ID/name when skipping an object on a multi-part plate).
   - **Stop / Cancel / Emergency Halt:** Require confirmation for destructive cancellations unless the user explicitly issued an immediate stop command ("stop the print now").
   - **Drying / Heating / Axis Moves:** Always require explicit confirmation with exact target temperatures/durations before sending (never dry PETG with PLA or TPU left inside the same AMS chamber).

---

## Stage 4 — Post-Print Review & Closed-Loop CAD Tuning

Read [`references/print-troubleshooting.md`](references/print-troubleshooting.md) when evaluating print quality or fit results.

1. **Triage printer/slicer vs. CAD issues:**
   - Fix bed adhesion, plate release, heat-creep venting, moisture/stringing, non-crossing infill, brim, support removal, or flow/X-Y compensation in **slicer/printer prep**.
   - Fix undersized bores, tight/loose mating clearances, stress-riser corners, weak Z-oriented clips, unprintable overhangs, or thin missing walls in **CAD**.
2. **Bridge caliper results back to `cad-3d-printing`:** Measure finished dimensions with calipers (distinguishing first-layer elephant's foot from uniform XY fit delta or shrinkage), then hand off exact measured deltas to the **`cad-3d-printing`** skill so only Tier 2 clearance/compensation parameters are adjusted while nominal measured inputs stay intact.

---

## Reference Index

| File | Load when |
| --- | --- |
| [`references/slicing-and-ams.md`](references/slicing-and-ams.md) | Checking `.3mf`/`.stl` bounds, multi-plate files, AMS slot mapping, nozzle/plate matching, CLI `.3mf` GUI persistence, structural slicer levers, or the **PLA / PETG / TPU slicing playbook** |
| [`scripts/verify_3mf.py`](scripts/verify_3mf.py) | Running the zero-override round-trip CLI `.3mf` verifier (archive hygiene, preset/diff slots, Aux fan, G-code temps/material, modal `F` feedrates) |
| [`references/printer-control-and-safety.md`](references/printer-control-and-safety.md) | Using any Bambu MCP server, multi-printer selection, LAN/Developer Mode issues, camera/HMS checks, AMS drying safety, or raw G-code guards |
| [`references/print-troubleshooting.md`](references/print-troubleshooting.md) | Triaging failed/warped/stringy prints or converting post-print caliper deltas into `cad-3d-printing` parameter updates |
