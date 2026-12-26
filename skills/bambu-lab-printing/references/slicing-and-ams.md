# Bambu Slicing & AMS Matching Reference

Read this reference when preparing `.3mf`, `.stl`, or `.step` files for slicing or verifying AMS filament, nozzle, and build plate compatibility before printing.

---

## 1. Input File Formats & Multi-Plate `.3mf` Handling

- **Prefer `.3mf` over `.stl`:** `.3mf` reliably carries explicit `mm` units, multi-body part separation, plate layouts, and Bambu Studio / OrcaSlicer project or sliced G-code metadata (`.gcode.3mf`).
- **Verify scale & bounds on `.stl`:** Confirm exported bounds match intended `mm` dimensions and fit the target printer's usable build volume (keep small margin for purge lines / calibration strips / brims).
- **Check `.step` imports:** Bambu Studio / OrcaSlicer can import `.step` cleanly (useful for smoother curved resolution), but verify body count and orientation on the build plate before slicing.
- **Multi-plate `.3mf` files:** For multi-part or multi-material projects, package all parts into **one multi-plate project `.3mf`** with descriptive `plater_name` labels (e.g., `Plate 1 - Fit Coupon (PLA)`, `Plate 2 - Main Body (PETG)`, `Plate 3 - Accents (PLA)`, `Plate 4 - Mats (TPU)`) rather than separate per-plate `.3mf` files (split only when plates require different nozzle diameters, incompatible global layer heights, or separate files are explicitly requested). Always inspect how many plates exist and confirm the exact **plate number** (e.g., `plate 1` vs. `plate 2`) before slicing or printing — never assume plate 1 is the intended job when a project file contains multiple plates or test coupons.

---

## 2. AMS & Filament Mapping Discipline

Query live AMS tray inventory and external spool state before selecting filament:

- **Match material family strictly:** Never assign a PLA tray to a slice compiled for PETG or TPU (nozzle/bed temperatures, cooling, chamber behavior, and volumetric flow profiles differ sharply). For other engineering filaments, verify manufacturer chamber/nozzle/shrinkage specs explicitly.
- **Check filament compatibility with AMS hardware:**
  - **Standard TPU / soft flexibles:** Generally incompatible with standard AMS PTFE paths (only stiffer manufacturer-approved AMS-rated TPU variants run in AMS); feed standard TPU from an external spool / low-friction path with minimal PTFE drag.
  - **Abrasive additives (if using filled/matte variants):** Confirm whether a hardened steel nozzle is required rather than brass/stainless.
- **Check color, remaining spool & moisture:**
  - Confirm enough filament remains on the matched tray relative to the sliced estimate (include margin for purge/flush towers).
  - Flag hygroscopic filaments (**PETG** and **TPU**) if AMS humidity is elevated or stringing/popping was reported — dry first rather than printing damp filament.
- **Watch for non-RFID / manually assigned spools:** An AMS tray reporting a Bambu profile code with missing remaining-spool telemetry (e.g., null/unknown remaining percent or blank sub-brand) may be a **non-RFID / manually assigned third-party spool** whose real volumetric flow or temperature limits are lower than the assigned Bambu preset. Surface this honestly rather than presenting the filament as hardware-verified, and confirm the actual spool identity or keep conservative outer-wall speed and volumetric-flow margins when uncertain.
- **Multi-color / multi-material mapping:** Present the exact tray-to-filament mapping (`Filament 1 → AMS Slot A2`) clearly in the pre-print summary so the user catches swapped spools.

---

## 3. Nozzle & Build Plate Verification

- **Nozzle diameter match:** Confirm the sliced `nozzle_diameter` matches the nozzle installed on the target printer (`0.2`, `0.4`, `0.6`, `0.8 mm`). Note honestly when nozzle diameter is read from software configuration rather than hardware-verified.
- **Nozzle material & flow type match:** Check the installed **nozzle material/type** (e.g., `hardened_steel` vs. `stainless_steel`, and `standard` vs. `high_flow`) from live printer telemetry **before slicing**, and match the slicer's nozzle/machine profile to it. CLI slices often default to a printer's stock nozzle type, which can trigger print-time nozzle mismatch blocks or apply the wrong volumetric flow limits. Note honestly when nozzle type is user-configured rather than hardware-sensed.
- **Build plate match:** Confirm the slicer's selected bed/plate preset (e.g., Textured PEI, Smooth PEI / High Temp, Cool Plate, Engineering Plate) matches the physical plate currently on the printer, and confirm whether a glue release layer is needed (see Section 6). Mismatched plates distort bed temperature, Z-offset assumptions, and adhesion.

---

## 4. Slicer Pre-Flight Checks (CLI or Guided Bambu Studio)

When a slicer CLI (Bambu Studio / OrcaSlicer) is available, or when guiding the user in the UI:

1. **Start from a stock system process preset:** Begin from the stock system process preset matching the printer, nozzle, and target layer height (e.g., `0.20mm Standard @BBL <Model>`) and justify every override from first principles for the current part's geometry and material. Do **not** copy a user's saved preset wholesale — saved presets often silently drag in unrelated brims, blanket speed throttling, or stale overrides — unless the user explicitly asks to use that specific preset.
2. **Orientation & bed contact:** Confirm the flat reference face sits solidly on `Z = 0` with no unintended micro-tilt leaving only one corner touching.
3. **Warping & brim discipline:** Add an outer brim or corner mouse-ears for tall slender parts, sharp 90° corners, small bed footprints, or warp-prone long edges. Conversely, **omit brims** on low-profile parts with wide flat footprints, rounded XY corners, or narrow notches/slots/tabs where brim cleanup is tedious or risks marring or damaging fine tabs. Whenever no brim is intended, set `brim_type` explicitly to `"no_brim"` (leaving `brim_type` on `"auto"` can silently generate a brim) and verify that `; FEATURE: Brim` is absent from `Metadata/plate_*.gcode`.
4. **Structural settings matching CAD intent:** Verify wall loops, non-crossing infill pattern, and seam placement (keep Z-seam off tight mating surfaces or sliding tracks).
5. **Supports & overhangs:** Enable supports only where CAD geometry exceeds safe bridging/overhang limits; keep support interfaces away from precision mating bores when possible.
6. **Thin-wall / Arachne check:** Inspect sliced preview or CLI warnings for dropped thin walls, missing tiny text, or unanchored floating regions.
7. **Verify sliced G-code metadata & actual toolpaths (for `.gcode.3mf` / `.gcode`):** Inspect header/footer comment lines for `printer_model`, `nozzle_diameter`, `filament_type`, `nozzle_temperature`, `bed_temperature` / `hot_plate_temp`, estimated print time, and filament grams/meters before moving to Stage 2 confirmation. Also audit `Metadata/plate_*.gcode` directly — not just `Metadata/project_settings.config` or header comments — by checking `; FEATURE:` markers (e.g., confirming `; FEATURE: Brim` is absent when `brim_type` is `"no_brim"`) and grouping actual `F` extrusion feedrates by `; FEATURE:` and Z-height to verify that speed overrides took effect cleanly without unexpected flow-cap swings across transitions.

### CLI-Generated `.3mf` Settings Persistence for Bambu Studio / OrcaSlicer GUI

When slicing a raw CAD `.3mf` or `.stl` via Bambu Studio / OrcaSlicer CLI (or a slicer-wrapped MCP) using custom process overrides or a temporary process JSON, the generated G-code reflects those overrides and writes them into `Metadata/project_settings.config`, **but the CLI commonly leaves `different_settings_to_system` empty (e.g., `["", "", ""]`) and/or sets `print_settings_id` to a custom or unregistered preset name.** Opening such a file in Bambu Studio / OrcaSlicer GUI's **Prepare** tab causes the GUI to fail preset matching and **silently reset all process settings back to the default system preset**.

Apply these rules whenever delivering CLI-generated `.3mf` files for GUI inspection or printing:

- **Base preset & diff manifest requirement:** Inspect `Metadata/project_settings.config` inside the `.3mf` archive and verify both:
  1. `print_settings_id` points to a real installed base system preset matching the target printer and nozzle (e.g., `0.20mm Standard @BBL <Model>`), **not** an unregistered temporary or custom profile name.
  2. `different_settings_to_system` has exact length `1 + len(filament_settings_id) + 1` (`[process_diffs, filament_1_diffs, ..., machine_diffs]`), where index `0` is a semicolon-separated list of every process key modified relative to that base preset (e.g., `bottom_shell_layers;brim_type;reduce_crossing_wall;sparse_infill_density;sparse_infill_pattern;wall_generator;wall_loops`, plus any modified speed, support, or cooling keys; populate filament or machine slots similarly if those layers also override their base presets, or leave them `""` when unchanged).
- **Match base preset parameter schemas (multi-element speed arrays):** Modern Bambu printer profiles (such as multi-flow-type profiles) store speed parameters as **multi-element string arrays** keyed by nozzle flow type (e.g., `["120", "120", "120"]`) rather than bare scalar strings. Always match the base system preset's schema when writing overrides, and verify that overridden speeds actually appear in `Metadata/plate_*.gcode` and survive the zero-override round-trip slice.
- **Separate raw geometry, Prepare-ready project `.3mf`, and pre-sliced `.gcode.3mf`:**
  - Keep the source CAD `.3mf` untouched.
  - Opening a pre-sliced `.gcode.3mf` (carrying embedded plate G-code and `gcode_file` references) in Bambu Studio can behave differently from opening a clean editable project `.3mf`. When the user wants a `.3mf` with optimal settings to open, inspect, or edit in Bambu Studio / OrcaSlicer GUI, deliver a clean **project `.3mf`** with patched `print_settings_id` and `different_settings_to_system` in `Metadata/project_settings.config`, omitting `Metadata/plate_*.gcode`, `Metadata/plate_*.gcode.md5`, `Metadata/plate_*.json`, `Metadata/_rels/model_settings.config.rels`, and any `<metadata key="gcode_file" .../>` lines in `Metadata/model_settings.config`.
  - If also delivering a ready-to-print `.gcode.3mf`, patch `Metadata/project_settings.config` (`print_settings_id` and `different_settings_to_system`) there too **without modifying `Metadata/plate_*.gcode` (e.g., `plate_1.gcode`) or its `.md5`**.
- **Multi-plate & multi-material `.3mf` packaging:**
  1. **Global vs. per-object settings:** Keep global-only process settings (`layer_height`, `initial_layer_speed`, `initial_layer_infill_speed`, `elefant_foot_compensation`, `curr_bed_type`) at a safe shared baseline in `Metadata/project_settings.config`, and use per-object overrides in `Metadata/model_settings.config` (`<metadata key="..." value="..."/>`) only for object-scoped keys (`wall_loops`, `wall_generator`, `sparse_infill_density`, `outer_wall_speed`, `top_surface_speed`, `brim_type`, `extruder`). Split into separate `.3mf` files only when plates require different nozzle diameters or incompatible global layer heights.
  2. **Multi-slot filament arrays:** Populate multi-slot filament arrays of length `N` (`filament_settings_id`, `filament_type`, `filament_colour`, temps, `additional_cooling_fan_speed`, volumetric flow, etc.) and set `different_settings_to_system` to exact length `1 + N + 1` (`[process_diffs, filament_1_diffs, ..., filament_N_diffs, machine_diffs]`).
  3. **Plate & object mapping:** Define one `<plate>` per job in `Metadata/model_settings.config` (`plater_id` + `plater_name`) and assign each `<object>`/`<part>` its 1-indexed `extruder` slot.
  4. **Verification:** Run `scripts/verify_3mf.py <project>.3mf --expect-plates <N>` so accidental `--arrange 1` plate spills are still caught while intentional multi-plate projects pass.
  5. **Direct-feed TPU dispatch reminder:** When a multi-plate `.3mf` includes a TPU plate alongside AMS PLA/PETG plates, feed soft TPU directly into the toolhead (External Spool path) and explicitly select **External Spool** / uncheck AMS when dispatching that TPU plate.
- **User preset hygiene:** Prefer clean first-principles overrides on top of the stock system preset rather than cloning a user's saved preset wholesale (copy a user-saved preset only when explicitly requested). When an explicitly requested user-saved Bambu Studio / OrcaSlicer process or filament JSON profile contains `"nil"` placeholders in multi-extruder speed/flow arrays, sanitize `"nil"` entries in a temporary working copy before passing it to a CLI slicer — **never mutate the user's saved profile folder**.
- **Zero-override round-trip verification:** Confirming overridden keys inside `Metadata/project_settings.config` alone does **not** prove the GUI will load them. Before delivering a project `.3mf`, run [`scripts/verify_3mf.py`](../scripts/verify_3mf.py) (or perform the equivalent manual audit):
  1. Verify `print_settings_id` and `different_settings_to_system` (array length and every modified key across all slots: `[process, filament_1..N, machine]`) in `Metadata/project_settings.config`, plus `additional_cooling_fan_speed` per material (prevents edits to one `#161616` black spool from leaking onto another material such as PETG or TPU).
  2. When a slicer CLI or slicer-wrapped MCP is available, run a test slice of the delivered project `.3mf` **with zero external profile or override flags** (`--slice 0 --debug 1 --outputdir <temp_dir> --export-3mf rt_sliced.3mf`) and confirm every custom setting (`wall_loops`, `sparse_infill_pattern`, `sparse_infill_density`, `wall_generator`, `wall_sequence`, `elefant_foot_compensation`, `curr_bed_type`, shells, brim, speeds, Aux fan, filament) survives intact in `rt_sliced.3mf`'s `Metadata/project_settings.config` and `Metadata/model_settings.config` (`degenerate_facets == 0`, `backwards_edges == 0`).
  3. Audit **executable (non-comment)** `M104`/`M109`/`M140`/`M190` temperatures and `M1002 set_filament_type:` lines (confirming no generic un-templated `M109 S205;` start G-code fallback), confirm expected `plate_count` (`1` by default, or `--expect-plates <N>` for multi-plate projects, catching spilled `--arrange 1` objects), and inspect `Metadata/plate_*.gcode` `; FEATURE:` blocks and modal `F` extrusion feedrates.
  4. **Bounded 2-pass verification gauntlet:** Run the full check (or `verify_3mf.py`) after final export; if anything fails, fix the root cause and re-run the entire check (up to **2 fix-and-recheck passes**). If it still fails after pass 2, stop and report the exact failure instead of mutating settings blindly.
- **CLI preset inheritance & template resolution (`inherits` and `include`):** Never pass flattened temporary JSON presets with `"from"` stripped to `--load-settings` or `--load-filaments` (triggers `return_code: -5`). Because Bambu Studio CLI also does not recursively walk `"inherits"` chains or machine `"include"` G-code template JSONs (such as P2S `machine_start_gcode`), pass original system JSONs to `--export-3mf`, then resolve `"inherits"` and `"include"` in Python into `Metadata/project_settings.config` (taking element `[0]` for 1-element filament keys derived from multi-flow arrays) so exports never fall back to generic `M109 S205;` start G-code, `PLA` density/type defaults, or `Cool Plate`.
- **CLI `--outputdir` & workspace hygiene:** Always pass `--outputdir <temp_dir>` on every Bambu Studio / OrcaSlicer CLI invocation (even `--export-3mf`-only runs) so `result.json` never lands in the workspace root. Note that with `--outputdir`, `--export-3mf` expects a bare filename relative to `--outputdir` (not an absolute path). Check the workspace root for stray `result.json` files before handoff.

---

## 5. Core Structural & Precision Slicer Levers (Bambu Studio / OrcaSlicer)

- **Walls beat infill for strength:** Increase **Wall loops** (`3` for everyday parts, `4–6` for structural brackets/bosses) before pushing infill past `15–25%`. Keep layer height within `25–75%` of nozzle diameter (`<= 50%`, e.g., `<= 0.20 mm` on a `0.4 mm` nozzle, when strong layer bonding matters).
- **Non-crossing infill:** Prefer **`Gyroid`**, **`Cross Hatch`**, or **`3D Honeycomb`** over `Grid`. `Grid` crosses itself at the same Z height, knocking blobs onto the nozzle and causing scrapes/crashes (especially on PETG and TPU).
- **Wall printing order:** Keep **`Inner/Outer`** when overhangs matter; consider **`Outer/Inner`** on mostly vertical parts when tight dimensional accuracy and outer finish are the top priority. If the incoming CAD model was already calibrated via a physical fit-test coupon (with material shrinkage/clearance baked into CAD parameters), keep `wall_sequence` matched to the coupon's slice so you do not shift validated fits.
- **Precision & surface levers:**
  - **Elephant's Foot Compensation:** Trim bottom-layer flare cleanly instead of over-widening CAD clearances.
  - **X-Y Hole Compensation** & **X-Y Contour Compensation:** Adjust uniform machine offset across an entire print — remember values are **radius-based** (`+0.1 mm` widens hole diameter by `+0.2 mm`). If the incoming CAD model was already calibrated via a physical fit-test coupon (with material shrinkage/clearance baked into CAD parameters), keep `X-Y` hole and contour compensations matched to the coupon's slice so you do not double-compensate or shift validated fits.
  - **Scarf Seam** / seam painting: Hide seam bumps on cylindrical parts and keep seams off mating tracks.
  - **Variable Layer Height:** Smooth curved tops/chamfers without slowing the whole vertical wall stack.
  - **Arachne wall generator:** Use for thin walls, fine ribs, and embossed text so toolpaths scale smoothly without gaps.

---

## 6. Material Slicing Playbook (PLA, PETG, TPU)

Start from the filament manufacturer's calibrated profile and tune these high-impact levers rather than hardcoding fixed temperatures:

### PLA
- **Prevent heat creep on enclosed printers:** PLA softens around `~45 °C`; keep chamber heating off and **open the front door or vent/remove the top glass** during long prints so heat doesn't creep above the melt zone and jam the extruder.
- **Cooling & Aux fan:** Run full part cooling after layer 1 for crisp bridges/overhangs, but **lower or disable the Aux (side) fan** (e.g., `30–40%` or off) if prints warp/lift on the fan-facing side.
- **Plate hygiene & bed temp:** Wash PEI plates with warm dish soap and water (finger oil causes far more PLA adhesion failures than slicer settings). Avoid overheating the bed above manufacturer limits (excess heat softens bottom layers and worsens elephant's foot).

### PETG
- **Dry before printing (even factory-sealed spools):** Wet PETG causes stringing, bubbles, zits, and weak interlayer adhesion. Keep desiccant active during long prints.
- **Build plate safety (critical):** Textured PEI releases PETG cleanly once cool; on **Smooth PEI or Engineering plates**, always apply glue stick or liquid glue as a **release layer** so PETG does not bond permanently and tear the surface.
- **Nozzle cleanliness & non-crossing infill:** Use **`Gyroid`** or **`Cross Hatch`** (never `Grid`) and enable **Avoid crossing wall**. PETG loves sticking to the nozzle tip and dropping burnt blobs after scraping infill or over-extruding — calibrate flow ratio cleanly.
- **Cooling & volumetric flow:** Lower baseline part cooling compared to PLA (ramping cooling mainly on overhangs/bridges) and keep the **Aux fan off or very low** to avoid one-sided lifting. If outer walls look dull/matte or delaminate easily, check actual outer-wall feedrates against the filament's volumetric flow ceiling for stronger, glossier bonding.
- **Targeted speed tuning (avoid blanket throttling):** When `Metadata/plate_*.gcode` inspection shows stock speeds pegging the volumetric flow ceiling or swinging abruptly across Z-height transitions (causing uneven sheen or reduced hole/slot roundness), or running aggressive first-layer infill without a brim, selectively lower only the affected levers: `initial_layer_infill_speed` for brimless first-layer tack around cutouts/corners, `outer_wall_speed` for precision bores/consistent outer finish, and `top_surface_speed` for smooth mating tops. Keep hidden/internal moves (`inner_wall_speed`, non-crossing `sparse_infill_speed`, `internal_solid_infill_speed`) regulated by the filament's volumetric flow cap and keep fast `travel_speed` stock (fast travel helps reduce PETG ooze/stringing) rather than applying global speed caps that add large print-time penalties for no quality gain.
- **AMS dissimilar support interface (`PLA ↔ PETG`):** With an AMS, using PLA as a zero-gap (`0 mm` top Z-distance) **support interface** for PETG — or PETG for PLA — yields near-flat, easy-peel overhangs, **provided flush/purge volumes are raised substantially** at the material swap so trace cross-contamination does not weaken structural layers.

### TPU
- **Dry thoroughly first:** TPU absorbs moisture rapidly; damp TPU bubbles, strings heavily, and frequently jams/under-extrudes.
- **Feed path & AMS limits:** Feed standard soft TPU (`85A–95A`) from an external spool / low-friction path with minimal PTFE bend/drag — do **not** route soft TPU through standard AMS PTFE paths (only stiffer manufacturer-approved AMS-rated TPU works in AMS). When dispatching a TPU plate whose stock machine preset defaults to AMS (`selectsAms: true`), explicitly select **External Spool** / uncheck AMS before starting.
- **Slow, steady flow & minimal retraction:** Print slowly with a conservative max volumetric flow cap and uniform wall/infill speeds to prevent filament buckling in the extruder. Keep retraction short/minimal, enable **Avoid crossing wall**, and avoid crossing gaps.
- **Plate release & cooling:** Always use glue stick / liquid glue as a **release layer** on Smooth PEI (and thoughtfully on grippy Textured PEI to avoid tearing). Keep the chamber vented, avoid heavy Aux fan blasts, and design out supports wherever possible (TPU supports fuse tightly).

