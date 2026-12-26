# FDM Design for Manufacturability (DFM) & Printability

Read this reference before modeling or auditing any part intended for Fused Deposition Modeling (FDM) 3D printing. Values below are engineering starting points — always confirm against the user's actual nozzle diameter, layer height, material family, and printer build volume rather than imposing fixed brand presets.

> **Process Scope Note:** This guide targets **FDM** printing. If a user explicitly requests SLA/resin, SLS, or MJF instead, confirm process-specific constraints (drain/escape holes, minimum pin/wall limits, support/cure surfaces) from their printer or service datasheet before modeling rather than applying FDM rules.

---

## 1. Print Orientation & Layer Anisotropy

- **Put the largest stable flat face on the build plate (XY plane, `+Z` up):** Maximize first-layer contact area to resist warping and reduce support waste.
- **Design for Z-axis weakness:** FDM parts are strongest along continuous XY extruded perimeters and weakest in tension/bending across Z layer boundaries. Orient cantilever clips, hooks, tall thin tabs, and load-bearing brackets so bending stress pulls along XY perimeters rather than trying to peel Z layers apart.
- **Keep critical faces off supports:** Supported undersides have rougher surface finish and looser dimensional accuracy. Rotate parts, add 45° chamfers, or convert holes to self-supporting profiles to avoid support scars on mating surfaces.
- **When to split parts:** Only split a single part into multiple components when overhangs, dual-axis strength, or build-volume limits cannot be solved by orientation alone. Add positive alignment features (chamfered pins, stepped lip joints, or fastener bosses) with parameterized clearances.

---

## 2. Walls, Floors & Nozzle/Layer Multiples

Drive wall and floor thicknesses from named parameters (`nozzle_d`, `layer_h`) so switching nozzles never strands thin features:

- **Standing vertical walls:** Minimum **2× extrusion line width** (typically `>= 0.8–0.9 mm` on a `0.4 mm` nozzle) for small ribs/separators; **>= 3–4× line width** (`>= 1.2–1.6+ mm`) for structural enclosure walls, screw bosses, and unsupported fins. Because outer walls carry far more bending load than infill, pack load-bearing walls and fastener bosses so they print mostly as continuous perimeters (and give bolted flanges solid boss/pad thickness so tightening screws never crushes sparse infill).
- **Internal stress-riser relief:** Add a small fillet (`>= 1–2 mm` where clearances allow) to sharp 90° internal corners on brackets, ribs, and arms so bending loads do not snap cleanly at sharp notches.
- **Horizontal floors and ceilings:** Thickness **>= 3–4× `layer_h`** (typically `>= 0.8–1.2 mm`) so bottom/top shells seal cleanly; thick enough to span infill cleanly without pillowing.
- **Avoid unprintable slivers and knife edges:**
  - Gaps/slots narrower than ~1.5× `nozzle_d` may fuse or drop out of toolpaths.
  - Convex edges meeting at acute angles (`< 45°` included material) thin to feathers that curl or round off; blunt acute tips to at least `2 * nozzle_d`.

---

## 3. Overhangs, Bridges & Bed-Contact Edges

- **45° overhang rule:** Keep unsupported down-facing slopes **>= 45° from horizontal** (measured from the build plate). Replace steep 90° ledges or rounded underside fillets with **45° chamfers** where geometry permits.
- **Bed-contact edge rule:** Avoid placing fillets directly on edges touching the build plate (`Z = 0`). Bottom fillets begin near 0° slope (a ~90° overhang for the first several layers), causing sagging, curled corners, and amplified elephant's foot.
  - Use a sharp footprint when maximum bed grip is needed, or a small **45° bottom chamfer** (`0.4–1.0 mm`) to reduce elephant's-foot edge flare cleanly.
  - If a rounded edge is required aesthetically, start with a 45° chamfer on the first `1–2 mm` and transition into a fillet above it.
  - On long flat footprints prone to corner lift, round sharp 90° exterior XY corners slightly (`1–3 mm`) or plan slicer mouse-ears/brims.
- **Bridging:** Keep flat horizontal bridges short (`<= 10–15 mm` ideal, material-dependent) and anchored at both ends on coplanar supports. Avoid unsupported mid-air turns or circular bridges.
- **Upside-down counterbores (sacrificial bridge trick):** When a bolt counterbore must face downward onto the build plate without supports, insert a **1-layer (`1 * layer_h`) sacrificial membrane** across the bore transition so the narrower through-hole bridges cleanly across straight lines, then punch out the single membrane layer after printing.

---

## 4. Holes, Pins, Threads & Surface Details

- **Vertical vs. horizontal holes:**
  - **Vertical holes (axis along Z):** Slightly undersize in practice due to polygon faceting and perimeter squish — parameterize `hole_clearance` separately from nominal hardware diameter.
  - **Horizontal holes (axis in XY):** Circular crowns flatten/sag above ~6–10 mm diameter. For non-critical horizontal bores, use a **teardrop profile** (45° peaked top) or a flattened top bridge crown so the roof prints cleanly without supports.
- **Minimum hole & pin sizes:** Keep functional holes `>= 1.5 mm` and avoid tall slender printed vertical pins (`< 2.5–3 mm` diameter) under shear load — reinforce bases with chamfers/fillets/gussets or replace thin vertical pins with commercial steel dowel pins or screws.
- **Printed threads:** Avoid modeled fine threads smaller than M6–M8; prefer coarse standard profiles, metal fasteners, or heat-set inserts. Truncate sharp thread crests slightly and include a lead-in chamfer.
- **Embossed / debossed text & logos:** Keep minimum stroke width **>= 1.5–2× `nozzle_d`** and relief height/depth **>= 2–3× `layer_h`** (`0.6–1.0 mm` recessed/raised) so slicing preserves crisp legibility.

---

## 5. Parameterized Fits, Fasteners & Snap-Fits

> **Calibration notice:** Every clearance range below is a **starting baseline** for standard `0.4 mm` nozzle tuning, **not** a universal guarantee. Printer tuning, flow calibration, material shrinkage, and print orientation shift actual fits — verify tight fits with a test coupon and adjust Tier 2 allowance parameters.

| Fit Intent (Post-Print Assembly) | Starting Radial Clearance (Per Side) | Starting Total Diametral / Slot Clearance | Notes |
| --- | --- | --- | --- |
| **Press / tight interference** | `0.00 – 0.05 mm` | `0.00 – 0.10 mm` | Depends heavily on wall compliance & lead-in chamfer |
| **Snug / slip alignment** | `0.10 – 0.15 mm` | `0.20 – 0.30 mm` | Typical lid/insert registration on calibrated FDM |
| **Free sliding / loose clearance** | `0.20 – 0.30 mm` | `0.40 – 0.60 mm` | Smooth sliding or multi-wall tolerance stack |
| **Print-in-place moving gap** | `0.30 – 0.45 mm` | `0.60 – 0.90 mm` | Needs clear separation across first-layer squish too |

### Hardware & Snap-Fit Guidelines

- **Metric screw clearance holes (parameterized):** Normal clearance commonly starts around `screw_d + 0.3–0.5 mm` (e.g., M3 → `3.4 mm`, M4 → `4.5 mm`, M5 → `5.5 mm`), adjusted via `hole_clearance` for specific nozzles/materials.
- **Captive hex nut traps:** Parameterize nut across-flats (`nut_af`) + `nut_clearance` (`~0.2–0.3 mm` total starting point) and add lead-in chamfer; orient side insertion slots or pocket roofs so bridges span flat across the flats.
- **Heat-set threaded inserts:** Model cylindrical boss holes matching the insert manufacturer's datasheet bore (commonly straight or slight taper), give generous surrounding radial wall (`>= 2.0–2.5 mm` minimum around the bore, more under pullout load), and add a shallow lead-in counterbore/chamfer to help center the insert straight.
- **Axial fastener stack-up (blind bosses & inserts):** When bolting through a printed flange into a blind boss, enclosure standoff, or heat-set insert, parameterize screw length, washer thickness/count, clamped flange thickness, and receiving blind depth (`thread_engagement = screw_length - washer_stack - clamped_thickness`) to verify both adequate thread engagement and safe bottom-out clearance.
- **Cantilever snap-fits:**
  - Always print the flex arm lying in the **XY plane** (deflecting across XY, never flexing across Z layer lines).
  - Taper beam thickness toward the hook tip (`~50%` taper reduces root stress concentration) and add a generous **root fillet** (`>= 0.5×` beam base thickness) at the fixed junction.
  - Design a `30°–45°` insertion ramp and an unlockable/angled `45°`–`90°` catch depending on permanent vs. serviceable intent.

---

## 6. Material-Family Geometry Considerations (PLA, PETG, TPU)

Keep printer temperatures and speed profiles out of CAD files; reflect material physics only in geometry parameters (if using another filament outside PLA/PETG/TPU, check its shrinkage, nozzle, and enclosure needs from its datasheet):

- **PLA / PLA+:** Crisp overhangs/bridges and stiff dimensional stability, but brittle under sustained snap-fit deflection and softens in warm environments (`~55–60 °C`, such as sunlit cars or hot enclosures). Lengthen/taper snap-fit beams for lower strain, or switch to PETG for flexing clips and warm parts.
- **PETG:** More ductile for snap-fits and higher heat resistance than PLA, but strings across tight clearances — keep print-in-place gaps slightly more generous, avoid paper-thin narrow slots, and include clean lead-in chamfers.
- **TPU (Flexible):** Design flex/grip compliance through wall thickness and internal geometry rather than fragile paper-thin skins; keep overhangs gentler and bridges shorter than PLA/PETG, and avoid enclosed support pockets because TPU supports are very difficult to remove cleanly. For flat TPU mats or grip pads, model shallow recessed geometric grooves (`~0.4 mm` / ~2 layers deep) rather than raised islands and orient them **face-down on Textured PEI** to minimize stringing and travel marks.

---

## 7. Fit-Test Coupons

Before committing to a multi-hour print with tight mating geometry (bearing seats, enclosure snap lids, dovetails, PCB standoffs):
1. Isolate or suppress non-critical body volume (or drive a dedicated `coupon_mode` parameter / configuration) to extract a **small representative cross-section** (`5–15 min` print).
2. Print the coupon in the **exact same orientation** and with the same critical slicer settings affecting fit (`nozzle_d`, `layer_h`, wall printing order, and X-Y hole/contour compensation) intended for the final part.
3. Record those coupon slicer assumptions alongside the caliper measurements and feed deltas back into Tier 2 allowance parameters before exporting the full assembly — so calibration stays reproducible and is not double-applied during final slicing.
