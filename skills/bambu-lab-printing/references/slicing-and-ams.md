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

- **Match material family strictly:** Never assign a PLA tray to a slice compiled for PETG, ABS, ASA, PA, or TPU (temperature, cooling, chamber, and volumetric flow profiles differ sharply).
- **Check filament compatibility with AMS hardware:**
  - **Standard TPU / very soft flexibles:** Generally incompatible with standard AMS PTFE paths (require external spool or manufacturer-approved stiffer TPU variants — confirm before queuing).
  - **Abrasive composites (CF / GF / glow / metal-fill):** Check whether the loaded filament is abrasive and confirm a **hardened steel nozzle** (and compatible extruder/AMS routing guidance) rather than soft brass/stainless.
- **Check color, remaining spool & moisture:**
  - Confirm enough filament remains on the matched tray relative to the sliced estimate (include margin for purge/flush towers).
  - Flag hygroscopic materials (PETG, TPU, PA/Nylon, PC, PVA/BVOH support) if AMS humidity is elevated or stringing/popping was reported — offer drying confirmation rather than silently printing wet filament.
- **Multi-color / multi-material mapping:** Present the exact tray-to-filament mapping (`Filament 1 → AMS Slot A2`) clearly in the pre-print summary so the user catches swapped spools.

---

## 3. Nozzle & Build Plate Verification

- **Nozzle diameter match:** Confirm the sliced `nozzle_diameter` matches the nozzle installed on the target printer (`0.2`, `0.4`, `0.6`, `0.8 mm`). Note honestly when nozzle diameter is read from software configuration rather than hardware-verified.
- **Build plate match:** Confirm the slicer's selected bed/plate preset (e.g., Textured PEI, Smooth PEI / High Temp, Cool Plate, Engineering Plate) matches the physical plate currently on the printer. Mismatched plates distort bed temperature, Z-offset assumptions, and adhesion.

---

## 4. Slicer Pre-Flight Checks (CLI or Guided Bambu Studio)

When a slicer CLI (Bambu Studio / OrcaSlicer) is available, or when guiding the user in the UI:

1. **Orientation & bed contact:** Confirm the flat reference face sits solidly on `Z = 0` with no unintended micro-tilt leaving only one corner touching.
2. **Warping & adhesion protection:** Add brim or corner mouse-ears for tall slender prints, sharp corners, or warping-prone polymers (ABS/ASA/PA/PC).
3. **Structural settings matching CAD intent:** Verify wall loops (typically 3–5+ for load-bearing brackets/bosses), infill pattern/density, and seam placement (keep Z-seam off tight mating surfaces or sliding tracks).
4. **Supports & overhangs:** Enable supports only where CAD geometry exceeds safe bridging/overhang limits; keep support interfaces away from precision mating bores when possible.
5. **Thin-wall / arachne check:** Inspect sliced preview or CLI warnings for dropped thin walls, missing tiny text, or unanchored floating regions.
6. **Verify sliced G-code metadata (for `.gcode.3mf` / `.gcode`):** Inspect header/footer comment lines for `printer_model`, `nozzle_diameter`, `filament_type`, `nozzle_temperature`, `bed_temperature` / `hot_plate_temp`, estimated print time, and filament grams/meters before moving to Stage 2 confirmation.
