# Bambu Slicing & AMS Matching Reference

Read this reference when preparing `.3mf`, `.stl`, or `.step` files for slicing or verifying AMS filament, nozzle, and build plate compatibility before printing.

---

## 1. Input File Formats & Multi-Plate `.3mf` Handling

- **Prefer `.3mf` over `.stl`:** `.3mf` reliably carries explicit `mm` units, multi-body part separation, plate layouts, and Bambu Studio / OrcaSlicer project or sliced G-code metadata (`.gcode.3mf`).
- **Verify scale & bounds on `.stl`:** Confirm exported bounds match intended `mm` dimensions and fit the target printer's usable build volume (keep small margin for purge lines / calibration strips / brims).
- **Check `.step` imports:** Bambu Studio / OrcaSlicer can import `.step` cleanly (useful for smoother curved resolution), but verify body count and orientation on the build plate before slicing.
- **Multi-plate `.3mf` files:** Always inspect how many plates exist and confirm the exact **plate number** (e.g., `plate 1` vs. `plate 2`) before slicing or printing — never assume plate 1 is the intended job when a project file contains multiple plates or test coupons.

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
- **Multi-color / multi-material mapping:** Present the exact tray-to-filament mapping (`Filament 1 → AMS Slot A2`) clearly in the pre-print summary so the user catches swapped spools.

---

## 3. Nozzle & Build Plate Verification

- **Nozzle diameter match:** Confirm the sliced `nozzle_diameter` matches the nozzle installed on the target printer (`0.2`, `0.4`, `0.6`, `0.8 mm`). Note honestly when nozzle diameter is read from software configuration rather than hardware-verified.
- **Build plate match:** Confirm the slicer's selected bed/plate preset (e.g., Textured PEI, Smooth PEI / High Temp, Cool Plate, Engineering Plate) matches the physical plate currently on the printer, and confirm whether a glue release layer is needed (see Section 6). Mismatched plates distort bed temperature, Z-offset assumptions, and adhesion.

---

## 4. Slicer Pre-Flight Checks (CLI or Guided Bambu Studio)

When a slicer CLI (Bambu Studio / OrcaSlicer) is available, or when guiding the user in the UI:

1. **Orientation & bed contact:** Confirm the flat reference face sits solidly on `Z = 0` with no unintended micro-tilt leaving only one corner touching.
2. **Warping & adhesion protection:** Add outer brim or corner mouse-ears for tall slender parts, sharp corners, or large footprints prone to lift.
3. **Structural settings matching CAD intent:** Verify wall loops, non-crossing infill pattern, and seam placement (keep Z-seam off tight mating surfaces or sliding tracks).
4. **Supports & overhangs:** Enable supports only where CAD geometry exceeds safe bridging/overhang limits; keep support interfaces away from precision mating bores when possible.
5. **Thin-wall / Arachne check:** Inspect sliced preview or CLI warnings for dropped thin walls, missing tiny text, or unanchored floating regions.
6. **Verify sliced G-code metadata (for `.gcode.3mf` / `.gcode`):** Inspect header/footer comment lines for `printer_model`, `nozzle_diameter`, `filament_type`, `nozzle_temperature`, `bed_temperature` / `hot_plate_temp`, estimated print time, and filament grams/meters before moving to Stage 2 confirmation.

---

## 5. Core Structural & Precision Slicer Levers (Bambu Studio / OrcaSlicer)

- **Walls beat infill for strength:** Increase **Wall loops** (`3` for everyday parts, `4–6` for structural brackets/bosses) before pushing infill past `15–25%`. Keep layer height within `25–75%` of nozzle diameter (`<= 50%`, e.g., `<= 0.20 mm` on a `0.4 mm` nozzle, when strong layer bonding matters).
- **Non-crossing infill:** Prefer **`Gyroid`**, **`Cross Hatch`**, or **`3D Honeycomb`** over `Grid`. `Grid` crosses itself at the same Z height, knocking blobs onto the nozzle and causing scrapes/crashes (especially on PETG and TPU).
- **Wall printing order:** Keep **`Inner/Outer`** when overhangs matter; consider **`Outer/Inner`** on mostly vertical parts when tight dimensional accuracy and outer finish are the top priority.
- **Precision & surface levers:**
  - **Elephant's Foot Compensation:** Trim bottom-layer flare cleanly instead of over-widening CAD clearances.
  - **X-Y Hole Compensation** & **X-Y Contour Compensation:** Adjust uniform machine offset across an entire print — remember values are **radius-based** (`+0.1 mm` widens hole diameter by `+0.2 mm`).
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
- **Speed, flow & cooling:** Lower baseline part cooling compared to PLA (ramping cooling mainly on overhangs/bridges) and keep the **Aux fan off or very low** to avoid one-sided lifting. If outer walls look dull/matte or delaminate easily, reduce outer wall speed or cap max volumetric flow for stronger, glossier bonding.
- **AMS dissimilar support interface (`PLA ↔ PETG`):** With an AMS, using PLA as a zero-gap (`0 mm` top Z-distance) **support interface** for PETG — or PETG for PLA — yields near-flat, easy-peel overhangs, **provided flush/purge volumes are raised substantially** at the material swap so trace cross-contamination does not weaken structural layers.

### TPU
- **Dry thoroughly first:** TPU absorbs moisture rapidly; damp TPU bubbles, strings heavily, and frequently jams/under-extrudes.
- **Feed path & AMS limits:** Feed standard soft TPU (`85A–95A`) from an external spool / low-friction path with minimal PTFE bend/drag — do **not** route soft TPU through standard AMS PTFE paths (only stiffer manufacturer-approved AMS-rated TPU works in AMS).
- **Slow, steady flow & minimal retraction:** Print slowly with a conservative max volumetric flow cap and uniform wall/infill speeds to prevent filament buckling in the extruder. Keep retraction short/minimal, enable **Avoid crossing wall**, and avoid crossing gaps.
- **Plate release & cooling:** Always use glue stick / liquid glue as a **release layer** on Smooth PEI (and thoughtfully on grippy Textured PEI to avoid tearing). Keep the chamber vented, avoid heavy Aux fan blasts, and design out supports wherever possible (TPU supports fuse tightly).

